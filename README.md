# Document-Based RAG Chatbot

An AI-powered document question-answering application built with Retrieval-Augmented Generation (RAG). The chatbot retrieves relevant information from indexed documents and generates context-aware answers using a locally hosted large language model.

## Overview

The application enables users to interact with document collections through a conversational interface. It combines document retrieval, vector embeddings, and LLM-based response generation to provide answers grounded in available document content.

## Features

- **Document-Based Question Answering:** Answers questions using information retrieved from indexed documents.
- **Retrieval-Augmented Generation (RAG):** Combines semantic document retrieval with LLM-generated responses.
- **Local LLM Inference:** Uses Ollama with the Llama 3 8B model for response generation.
- **Semantic Vector Search:** Uses ChromaDB and Nomic embeddings to retrieve relevant document chunks.
- **Semantic Response Caching:** Stores previous question-answer pairs and reuses sufficiently similar cached responses.
- **Conversational Memory:** Maintains in-memory conversation history for contextual follow-up questions.
- **Query Decomposition:** Breaks down longer queries into smaller sub-queries to improve retrieval coverage.
- **Source Citations:** Returns document references associated with generated answers.
- **Image-Aware Document References:** Supports image-related source metadata and OCR-related document content.
- **REST API:** Provides Flask endpoints for chat interactions and chat-session management.

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend Framework | Flask |
| LLM | Llama 3 8B |
| LLM Runtime | Ollama |
| AI Orchestration | LangChain |
| Embeddings | Nomic Embed Text v1.5 |
| Vector Database | ChromaDB |
| Retrieval | Semantic Similarity Search |
| Document Processing | Docling, PyMuPDF |
| OCR | Tesseract OCR, pytesseract |
| Data Privacy / Text Sanitization Dependencies | Microsoft Presidio |
| API Communication | REST APIs, Flask-CORS |

## Architecture

```mermaid
flowchart TD
    A[User Query] --> B[Flask API]
    B --> C[Query Analysis]
    C --> D[Semantic Cache]
    D -->|Cache Miss| E[ChromaDB Vector Search]
    E --> F[Relevant Document Chunks]
    F --> G[LangChain RAG Pipeline]
    H[Conversation History] --> G
    G --> I[Ollama - Llama 3 8B]
    I --> J[Generated Answer]
    J --> K[Source Citations]
    J --> L[Semantic Cache Update]
    K --> M[Frontend Response]
    L --> M
```

## How It Works

1. **Query Submission:** The user submits a question through the chatbot interface.
2. **Query Analysis:** Longer questions can be decomposed into smaller sub-queries using the LLM.
3. **Semantic Cache Lookup:** The system checks whether a sufficiently similar question has already been answered.
4. **Document Retrieval:** ChromaDB retrieves relevant document chunks using Nomic embeddings.
5. **Context Construction:** Retrieved content is assembled into context for the language model.
6. **Answer Generation:** LangChain passes the question, retrieved context, and conversation history to Llama 3 through Ollama.
7. **Citation Generation:** The response includes references to relevant source documents where applicable.
8. **Cache Update:** Answers grounded in document content can be stored for future semantic-cache lookups.

## Prerequisites

- Python installed in your development environment.
- Git.
- Ollama installed and running.
- Sufficient memory and disk space for the selected LLM.
- Required document-processing dependencies and OCR components installed where applicable.

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/saidinesh98/Document-based-rag-chatbot.git
cd Document-based-rag-chatbot
```

### 2. Create a virtual environment

**Windows**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

The repository currently provides a dependency file named `requirementsd.txt`.

```bash
python -m pip install --upgrade pip
pip install -r requirementsd.txt
```

Some dependencies, particularly OCR and document-processing libraries, may require additional operating-system packages.

### 4. Install and start Ollama

Install Ollama using the instructions for your operating system from the official website:

https://ollama.com/

Pull the configured language model and embedding model:

```bash
ollama pull llama3:8b
ollama pull nomic-embed-text:v1.5
```

Ensure Ollama is running and accessible to the Python application.

### 5. Run the application

Start the Flask application from the repository root:

```bash
python flask_app.py
```

The application is configured to listen on port `5000`.

Open the following URL in your browser:

http://localhost:5000

## API Endpoints

The Flask application exposes endpoints for conversational interaction and chat management.

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | GET | Serves the chatbot interface |
| `/chat` | POST | Submits a query to the RAG pipeline |
| `/api/chat` | POST | Chat endpoint for frontend integration |
| `/api/chats` | GET | Retrieves chat sessions for a user |
| `/api/chats/<chat_id>` | GET | Retrieves a specific chat |
| `/api/chats/<chat_id>` | DELETE | Deletes a chat session |
| `/api/chats/<chat_id>/save` | POST | Marks a chat as saved |
| `/api/chats/<chat_id>/unsave` | POST | Removes a chat from saved items |
| `/api/clear-all` | DELETE | Clears chat sessions for a user |

### Example API Request

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the main topics covered in the documents?",
    "session_id": "demo-session"
  }'
```

The response contains the generated answer and may include document citations, retrieved chunks, and response-time metadata.

## Storage

The application uses local directories for persistent vector data:

- `chroma_db2` — document embeddings and vector search.
- `semantic_cache_db3` — semantic response cache.

Chat history and chat-session data are maintained in application memory, so they are not guaranteed to persist after the server restarts.

## Configuration

The current implementation defines the following model settings in `flask_app.py`:

```python
EMBED_MODEL = "nomic-embed-text:v1.5"
llm = Ollama(model="llama3:8b")
CHROMA_DB_DIR = "chroma_db2"
SEMANTIC_CACHE_DIR = "semantic_cache_db3"
```

Ensure that the Ollama models are available before starting the application.

## Security Considerations

- Restrict Flask debug mode to local development.
- Configure CORS to allow only trusted frontend origins in production.
- Avoid exposing the development server directly to the public internet.
- Validate uploaded documents and user inputs before processing.
- Protect sensitive information and review document-access permissions.
- Use persistent, access-controlled storage if the application is deployed for multiple users.

## Future Enhancements

- Add persistent chat history and user-specific conversation storage.
- Improve retrieval using hybrid semantic and keyword search.
- Add automated evaluation of retrieval relevance and answer grounding.
- Improve deployment configuration and production-grade API security.
- Add document-ingestion monitoring and clearer processing status.

## License

Add a license file to specify the terms under which this project can be used and distributed.
