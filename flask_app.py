import os, re
import time, json
import logging
import warnings
import urllib.parse
from flask import Flask, request, jsonify, render_template, send_from_directory, send_file
from flask_cors import CORS
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder, PromptTemplate
from langchain.chains import LLMChain
from langchain_community.llms import Ollama
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OllamaEmbeddings
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
import ollama

warnings.filterwarnings("ignore", message=".*")

# ---------------- Logging ----------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
log = logging.getLogger(__name__)

# ---------------- Flask ----------------
app = Flask(__name__)
CORS(app)  # Enable CORS

# ---------------- Chat Storage (In-memory for demo, use DB in production) ----------------
chat_storage = {}
user_sessions = {}

# ---------------- Vector Store ----------------
CHROMA_DB_DIR = "chroma_db2"
EMBED_MODEL = "nomic-embed-text:v1.5"

embedding = OllamaEmbeddings(model=EMBED_MODEL)

vectorstore = Chroma(
    persist_directory=CHROMA_DB_DIR,
    embedding_function=embedding,
    collection_metadata={"hnsw:space": "cosine"}
)

# ---------------- Semantic Cache ----------------
SEMANTIC_CACHE_DIR = "semantic_cache_db3"
SEMANTIC_CACHE_THRESHOLD = 0.6

semantic_cache = Chroma(
    persist_directory=SEMANTIC_CACHE_DIR,
    embedding_function=embedding,
    collection_metadata={"hnsw:space": "cosine"}
)

def get_cached_answer(query: str):
    results = semantic_cache.similarity_search_with_score(query, k=2)
    if results:
        doc, distance = results[0]
        similarity = 1 - distance
        if similarity >= SEMANTIC_CACHE_THRESHOLD:
            chunks = json.loads(doc.metadata.get("chunks", "[]"))
            sources = json.loads(doc.metadata.get("sources", "[]"))
            
            # Reconstruct citations from cached sources
            citations = []
            seen = set()
            
            for source in sources:
                # Get source and image path
                source_name = source.get("title", "Unknown Source")
                image_path = source.get("image_path")
                
                # Create unique key based on source and image path
                key = f"{source_name}_{image_path}"
                
                if key in seen:
                    continue
                seen.add(key)

                cite_entry = {
                    "source": source_name,
                    "document_path": source_name
                }
                
                # Add image URL if available
                if source.get("chunk_type") == "image_ocr" and image_path:
                    filename = os.path.basename(image_path)
                    cite_entry["image_url"] = f"/images/{urllib.parse.quote(filename)}"
                    cite_entry["filepath"] = image_path
                
                citations.append(cite_entry)
            
            return {
                "answer": doc.page_content.split("\nA:")[-1].strip(),
                "chunks": chunks,
                "citations": citations,
                "similarity": similarity,
                "from_cache": True
            }
    return None

def add_to_cache(query: str, answer: str, chunks: list, sources: list, similarity: float = None):
    text = f"Q: {query}\nA: {answer}"
    metadata = {
        "chunks": json.dumps(chunks),
        "sources": json.dumps(sources)
    }
    if similarity is not None:
        metadata["similarity_at_insert"] = similarity
    semantic_cache.add_texts([text], metadatas=[metadata])
    semantic_cache.persist()

# ---------------- Chat History ----------------
history_store = {}
def get_session_history(session_id: str):
    if session_id not in history_store:
        history_store[session_id] = InMemoryChatMessageHistory()
    return history_store[session_id]

# ---------------- Wrap Ollama ----------------
llm = Ollama(model="llama3:8b")

def is_greeting(text: str) -> bool:
    greetings = ["hi", "hello", "hey", "good morning", "good evening", "good afternoon"]
    return any(text.lower().startswith(g) for g in greetings)

def is_general_knowledge(text: str) -> bool:
    """Check if the query is general knowledge that wouldn't be in our documents"""
    general_knowledge_patterns = [
        r"what is the capital of",
        r"who is the president of",
        r"what is the population of",
        r"how old is",
        r"when was.*born",
        r"what is.*famous for",
        r"where is.*located",
        r"what language.*speak",
        r"what currency.*use",
        r"what time.*in",
    ]
    text_lower = text.lower()
    return any(re.search(pattern, text_lower) for pattern in general_knowledge_patterns)

# ---------------- Query Analysis ----------------
ANALYSIS_THRESHOLD = 10
analysis_prompt = PromptTemplate(
    input_variables=["query"],
    template="""
You are a question decomposition assistant.
Given the user query, return only the actual sub-queries.
Return each sub-query on a separate line.

User Query:
{query}
"""
)

def analyze_query(query: str) -> list[str]:
    words = query.split()
    if len(words) <= ANALYSIS_THRESHOLD:
        return [query]
    response = ollama.chat(
        model="llama3:8b",
        messages=[{"role": "user", "content": analysis_prompt.format(query=query)}]
    )
    processed = response["message"]["content"].strip()
    sub_queries=[]
    for line in processed.splitlines():
        line = line.strip(" -*•`>:\t")
        if not line:
            continue
        if line.lower().startswith(("here is", "query:", "rewritten query")):
            continue
        if (
            line.endswith("?")
            or re.match(r"^(what|how|when|why|which|list|define|tell|give|explain)\b", line.lower())
            or (len(line.split()) <= 12 and not any(tok in line.upper() for tok in ["AND", "OR"]))
        ):
            sub_queries.append(line)
    return sub_queries

# ---------------- Main Answer Generation ----------------
def generate_answer(query: str, session_id: str):
    start_time = time.time()
    processed_query = analyze_query(query)
    
    # Check cache first
    cached = get_cached_answer(query)
    if cached:
        log.info(f"Retrieved answer from cache with similarity: {cached.get('similarity', 0):.2f}")
        cached["response_time"] = round(time.time() - start_time, 2)
        return cached
    
    if is_greeting(query):
        return {
            "answer": "Hello! 👋 How can I help you today?",
            "citations": [],
            "response_time": round(time.time() - start_time, 2),
            "chunks": []
        }

    # Check if this is general knowledge that wouldn't be in our documents
    if is_general_knowledge(query):
        return {
            "answer": "I'm sorry, but I can only answer questions based on the documents I have access to. This appears to be a general knowledge question that isn't covered in my available documents.",
            "citations": [],
            "response_time": round(time.time() - start_time, 2),
            "chunks": []
        }

    docs_and_scores = vectorstore.similarity_search_with_score(query, k=5)
    if not docs_and_scores:
        return {
            "answer": "I'm sorry, I could not find anything relevant in the documents.",
            "citations": [],
            "response_time": round(time.time() - start_time, 2),
            "chunks": []
        }

    ranked_chunks = []
    raw_scores = [s for _, s in docs_and_scores]
    max_score, min_score = max(raw_scores), min(raw_scores)
    for rank, (doc, score) in enumerate(docs_and_scores, start=1):
        similarity = 1.0 if max_score == min_score else 1 - (score - min_score) / (max_score - min_score)
        ranked_chunks.append({
            "rank": rank,
            "similarity": similarity,
            "content": doc.page_content,
            "source": doc.metadata.get("source"),
            "chunk_type": doc.metadata.get("chunk_type"),
            "image_path": doc.metadata.get("image_path")
        })

    # Check if any chunks are actually relevant (similarity threshold)
    relevant_chunks = [chunk for chunk in ranked_chunks if chunk["similarity"] > 0.3]
    if not relevant_chunks:
        return {
            "answer": "I'm sorry, I could not find any relevant information in the documents to answer your question.",
            "citations": [],
            "response_time": round(time.time() - start_time, 2),
            "chunks": []
        }

    context = "\n\n".join([chunk["content"] for chunk in ranked_chunks])
    prompt_template = ChatPromptTemplate.from_messages([
        ("system", """You are a helpful assistant. Use ONLY the provided context to answer.

Context:
{context}

Rules:
- If the answer is not found in the context, reply politely that you don't know.
- Do NOT make up answers.
- Only cite sources if they come directly from the provided context.
- If images were referenced in the context, mention the image source.
- If the context doesn't contain the answer, say "I'm sorry, I could not find anything relevant in the documents."
"""),
        MessagesPlaceholder(variable_name="history"),
        ("human", "{query}")
    ])

    rag_chain = RunnableWithMessageHistory(
        LLMChain(llm=llm, prompt=prompt_template),
        get_session_history,
        input_messages_key="query",
        history_messages_key="history",
    )

    config = {"configurable": {"session_id": session_id}}
    all_contexts, all_sources = [], []
    for sub_q in processed_query:
        docs_and_scores = vectorstore.similarity_search_with_score(sub_q, k=5)
        sub_context = "\n\n".join([doc.page_content for doc, score in docs_and_scores])
        all_contexts.append(sub_context)
        sub_sources = [
            {
                "title": doc.metadata.get("source", ""),
                "score": score,
                "chunk_type": doc.metadata.get("chunk_type", "text"),
                "image_path": doc.metadata.get("image_path"),
            }
            for doc, score in docs_and_scores
        ]
        all_sources.extend(sub_sources)

    merged_context = "\n\n".join(all_contexts)
    response = rag_chain.invoke(
        {"context": merged_context, "query": query},
        config=config
    )
    answer = response.get("text", "").strip() if isinstance(response, dict) else str(response).strip()
    response_time = round(time.time() - start_time, 2)

    # Check if the answer indicates no relevant information was found
    no_info_phrases = [
        "i'm sorry",
        "i could not find",
        "no information",
        "not found in",
        "don't know",
        "unable to find"
    ]
    
    answer_has_info = not any(phrase in answer.lower() for phrase in no_info_phrases)
    
    # Only include citations if the answer actually used the documents
    citations = []
    if answer_has_info:
        seen = set()
        for chunk in ranked_chunks:
            # Get source and image path
            source = chunk["source"] or "Unknown Source"
            image_path = chunk.get("image_path")
            
            # Create unique key based on source and image path
            key = f"{source}_{image_path}"
            
            if key in seen:
                continue
            seen.add(key)

            cite_entry = {
                "source": source,
                "document_path": source
            }
            
            # Add image URL if available
            if chunk["chunk_type"] == "image_ocr" and image_path:
                filename = os.path.basename(image_path)
                cite_entry["image_url"] = f"/images/{urllib.parse.quote(filename)}"
                cite_entry["filepath"] = image_path
            
            citations.append(cite_entry)

    result = {
        "answer": answer,
        "citations": citations,
        "response_time": response_time,
        "chunks": ranked_chunks,
        "answer_has_info": answer_has_info  # Flag to indicate if answer used documents
    }

    # Only add to cache if the answer actually used the documents
    if answer_has_info:
        add_to_cache(query, answer, ranked_chunks, all_sources)
        log.info(f"Generated fresh answer and cached it")
    else:
        log.info(f"Answer didn't use documents, not caching")
    
    return result

# ---------------- Flask Routes ----------------

@app.route("/")
def index():
    return render_template("docimage.html")

# Chat endpoint for your RAG system
@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    query = data.get("query", "").strip()
    session_id = data.get("session_id", "default_session")
    if not query:
        return jsonify({"error": "Empty query"}), 400
    try:
        result = generate_answer(query, session_id=session_id)
        return jsonify(result)
    except Exception as e:
        log.exception("Error generating answer")
        return jsonify({"error": str(e)}), 500

# Serve images from the images folder
@app.route('/images/<path:filename>')
def serve_images_folder(filename):
    """Serve images from the images folder"""
    try:
        return send_from_directory('images', filename)
    except Exception as e:
        log.error(f"Error serving image {filename}: {e}")
        return jsonify({"error": "Image not found"}), 404

# Serve PDF documents from the documents folder
@app.route('/documents/<path:filename>')
def serve_document(filename):
    """Serve PDF documents from the documents folder"""
    try:
        # Decode the filename
        decoded_filename = urllib.parse.unquote(filename)
        
        # Define your documents folder path
        documents_folder = "documents"
        
        # Construct the full file path
        file_path = os.path.join(documents_folder, decoded_filename)
        
        # Check if file exists
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=False)
        else:
            log.error(f"Document not found: {file_path}")
            return jsonify({"error": "Document not found"}), 404
            
    except Exception as e:
        log.exception(f"Error serving document {filename}")
        return jsonify({"error": str(e)}), 500

# Document information endpoint
@app.route('/api/documents/<path:document_name>')
def get_document_info(document_name):
    """Get document information and URL"""
    try:
        decoded_name = urllib.parse.unquote(document_name)
        documents_folder = "documents"
        
        # Construct potential file path
        file_path = os.path.join(documents_folder, decoded_name)
        
        if os.path.exists(file_path):
            return jsonify({
                "name": decoded_name,
                "url": f"/documents/{urllib.parse.quote(decoded_name)}",
                "found": True
            })
        else:
            return jsonify({
                "name": decoded_name,
                "found": False,
                "message": "Document file not found on server"
            }), 404
            
    except Exception as e:
        log.exception(f"Error getting document info for {document_name}")
        return jsonify({"error": str(e)}), 500

# ============ NEW ENDPOINTS FOR REACT INTEGRATION ============

@app.route('/api/chat', methods=['POST'])
def api_chat():
    """Enhanced chat endpoint for React frontend"""
    try:
        data = request.json
        user_message = data.get('message', '')
        chat_id = data.get('chat_id')
        user_id = data.get('user_id', 'default_user')
        
        if not user_message:
            return jsonify({"error": "Empty message"}), 400

        # Generate response using your RAG system
        rag_result = generate_answer(user_message, session_id=user_id)
        
        # Create or update chat session
        if not chat_id or chat_id not in chat_storage:
            chat_id = f"chat_{int(time.time())}_{user_id}"
            chat_storage[chat_id] = {
                'id': chat_id,
                'title': user_message[:30] + "..." if len(user_message) > 30 else user_message,
                'messages': [],
                'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
                'user_id': user_id
            }
        
        # Create properly formatted bot message with citations
        bot_message = {
            'text': rag_result['answer'], 
            'sender': 'bot', 
            'citations': rag_result.get('citations', []),
            'responseTime': rag_result.get('response_time', 0)
        }
        
        # Add messages to session
        chat_storage[chat_id]['messages'].extend([
            {'text': user_message, 'sender': 'user'},
            bot_message
        ])
        
        # Update timestamp
        chat_storage[chat_id]['timestamp'] = time.strftime("%Y-%m-%d %H:%M:%S")
        chat_storage[chat_id]['title'] = user_message[:30] + "..." if len(user_message) > 30 else user_message
        
        return jsonify({
            'success': True,
            'response': rag_result['answer'],
            'chat_id': chat_id,
            'messages': chat_storage[chat_id]['messages'],
            'citations': rag_result.get('citations', []),
            'response_time': rag_result.get('response_time', 0)
        })
        
    except Exception as e:
        log.exception("Error in API chat")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/chats', methods=['GET'])
def get_chats():
    """Get all chats for a user"""
    user_id = request.args.get('user_id', 'default_user')
    user_chats = [chat for chat in chat_storage.values() if chat.get('user_id') == user_id]
    # Sort by timestamp descending (newest first)
    user_chats.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
    return jsonify({'chats': user_chats})

@app.route('/api/chats/<chat_id>', methods=['GET'])
def get_chat(chat_id):
    """Get specific chat"""
    chat = chat_storage.get(chat_id)
    if chat:
        return jsonify({'chat': chat})
    return jsonify({'error': 'Chat not found'}), 404

@app.route('/api/chats/<chat_id>', methods=['DELETE'])
def delete_chat(chat_id):
    """Delete a chat"""
    if chat_id in chat_storage:
        del chat_storage[chat_id]
        return jsonify({'success': True})
    return jsonify({'error': 'Chat not found'}), 404

@app.route('/api/chats/<chat_id>/save', methods=['POST'])
def save_to_library(chat_id):
    """Mark chat as saved in library"""
    if chat_id in chat_storage:
        chat_storage[chat_id]['saved'] = True
        return jsonify({'success': True})
    return jsonify({'error': 'Chat not found'}), 404

@app.route('/api/chats/<chat_id>/unsave', methods=['POST'])
def unsave_from_library(chat_id):
    """Remove chat from library"""
    if chat_id in chat_storage:
        chat_storage[chat_id]['saved'] = False
        return jsonify({'success': True})
    return jsonify({'error': 'Chat not found'}), 404

@app.route('/api/clear-all', methods=['DELETE'])
def clear_all_chats():
    """Clear all chats for a user"""
    user_id = request.args.get('user_id', 'default_user')
    global chat_storage
    chat_storage = {k: v for k, v in chat_storage.items() if v.get('user_id') != user_id}
    return jsonify({'success': True})

# Serve React static files
@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('.', path)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)