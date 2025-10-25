import os
import time
import json
import logging
from pathlib import Path
from datetime import datetime
from PIL import Image
import pytesseract
import fitz  # PyMuPDF for PDF image extraction
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.chunking import HybridChunker
from docling.datamodel.document import DoclingDocument
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OllamaEmbeddings
from langchain.schema import Document as LCDocument
from transformers import AutoProcessor, AutoModel
import torch
from docx import Document as DocxDocument
from PIL import Image
from pptx import Presentation
# ========================
# CONFIGURATION
# ========================
DOCUMENTS_FOLDER = "documents"
IMAGES_FOLDER = "images1"
DB_FOLDER = "chroma_db2"
LOG_FILE = "preprocess_log1.txt"
METADATA_FILE = "metadata1.json"
# Keep your model config — change as needed
TEXT_EMBED_MODEL = "nomic-embed-text:v1.5"  # or "nomic-ai/nomic-embed-text-v1.5"

os.makedirs(IMAGES_FOLDER, exist_ok=True)
os.makedirs(DB_FOLDER, exist_ok=True)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ========================
# LOGGING
# ========================
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s",
                    filename=LOG_FILE)
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
logging.getLogger("").addHandler(console_handler)

# ========================
# EMBEDDINGS & VECTORSTORE
# ========================
# Text embedding (your existing OllamaEmbeddings)
text_embeddings = OllamaEmbeddings(model=TEXT_EMBED_MODEL)

# Create Chroma collection using the text embedding function.
# All entries we add here should be text embeddings coming from the same embedder (important).
vectorstore = Chroma(persist_directory=DB_FOLDER, embedding_function=text_embeddings)

# NOTE: To keep things simple and reliable for text queries we will:
#  - embed text chunks (doc text) with text_embeddings
#  - for images: embed their OCR text (so images are retrievable by text queries)
# If you later want *visual* embeddings (image pixels), put those in a separate collection.

# ========================
# UTIL: save markdown (robust fallback)
# ========================
def save_docling_as_markdown(dl_doc: DoclingDocument, output_folder, filename):
    os.makedirs(output_folder, exist_ok=True)
    md_path = os.path.join(output_folder, f"{Path(filename).stem}.md")

    try:
        # Preferred: use the built-in export_to_markdown if available
        if hasattr(dl_doc, "export_to_markdown"):
            md_text = dl_doc.export_to_markdown()
        else:
            # Fallback: manually construct markdown from pages
            parts = []
            for i, page in enumerate(dl_doc.pages, start=1):
                parts.append(f"## Page {i}\n")
                # each page has elements; try to get page.text or element.text
                page_text = getattr(page, "text", None)
                if page_text:
                    parts.append(page_text.strip())
                else:
                    # if page has elements with text
                    texts = []
                    for el in getattr(page, "elements", []):
                        txt = getattr(el, "text", None)
                        if txt:
                            texts.append(txt.strip())
                    parts.append("\n\n".join(texts))
                parts.append("\n")
            md_text = "\n".join(parts)

        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_text)

        logging.info(f"✅ Saved markdown to: {md_path}")

    except Exception as e:
        logging.error(f"❌ Failed to save markdown for {filename}: {e}")

# ========================
# PDF IMAGE EXTRACTION
# ========================
def extract_pdf_images(pdf_path, output_folder):
    pdf = fitz.open(pdf_path)
    os.makedirs(output_folder, exist_ok=True)
    saved_images = []
    seen_xrefs = set()

    for page_idx, page in enumerate(pdf, start=1):
        image_list = page.get_images(full=True)
        logging.info(f"Page {page_idx} has {len(image_list)} images")
        for img_idx, img in enumerate(image_list, start=1):
            xref = img[0]
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)

            base_image = pdf.extract_image(xref)
            image_bytes = base_image["image"]
            img_ext = base_image["ext"]
            img_name = f"{Path(pdf_path).stem}_p{page_idx}_img{img_idx}.{img_ext}"
            img_path = os.path.join(output_folder, img_name)

            with open(img_path, "wb") as f:
                f.write(image_bytes)
            saved_images.append(img_path)
            logging.info(f"Saved image {img_name}")

    return saved_images

# ========================
# DOCX IMAGE EXTRACTION
# ========================
def extract_docx_images(docx_path, output_folder):
    doc = DocxDocument(docx_path)
    os.makedirs(output_folder, exist_ok=True)
    saved_images = []

    # each image is stored in the document part’s related parts
    rels = doc.part._rels
    for rel in rels.values():
        if "image" in rel.target_ref:
            img_part = rel.target_part
            img_bytes = img_part.blob

            try:
                image = Image.open(io.BytesIO(img_bytes))
                img_ext = image.format.lower()
            except Exception:
                img_ext = "png"  # fallback

            img_name = f"{Path(docx_path).stem}_{len(saved_images)+1}.{img_ext}"
            img_path = os.path.join(output_folder, img_name)

            with open(img_path, "wb") as f:
                f.write(img_bytes)
            saved_images.append(img_path)
            logging.info(f"Saved image {img_name}")

    return saved_images

# ========================
# PPTX IMAGE EXTRACTION
# ========================

def extract_pptx_images(pptx_path, output_folder):
    prs = Presentation(pptx_path)
    os.makedirs(output_folder, exist_ok=True)
    saved_images = []

    img_counter = 1
    for slide_idx, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            if not shape.shape_type == 13:  # 13 = PICTURE
                continue
            image = shape.image
            img_ext = image.ext
            img_bytes = image.blob

            img_name = f"{Path(pptx_path).stem}_s{slide_idx}_img{img_counter}.{img_ext}"
            img_path = os.path.join(output_folder, img_name)

            with open(img_path, "wb") as f:
                f.write(img_bytes)

            saved_images.append(img_path)
            logging.info(f"Saved image {img_name}")
            img_counter += 1

    return saved_images

# ========================
# PREPROCESS DOCUMENT
# ========================
def preprocess_document(file_path, vectorstore, metadata_store):
    start_time = time.time()
    filename = os.path.basename(file_path)
    print(f"\nProcessing document: {filename}")

    ext = Path(file_path).suffix.lower()
    dl_doc: DoclingDocument = None
    total_pages = 0

    # ----------------- LOAD DOCUMENT -----------------
    try:
        if ext == ".pdf":
            pdf_options = PdfPipelineOptions(do_ocr=True)
            converter = DocumentConverter(
                format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options)}
            )
        else:
            converter = DocumentConverter()

        dl_doc: DoclingDocument = converter.convert(file_path).document
        total_pages = len(dl_doc.pages) if hasattr(dl_doc, "pages") else 0

    except Exception as e:
        print(f"❌ Failed to parse {filename}: {e}")
        logging.exception(e)
        return

    save_docling_as_markdown(dl_doc, output_folder="markdown_docs", filename=filename)

    # ----------------- CHUNK TEXT -----------------
    chunker = HybridChunker()
    chunks = chunker.chunk(dl_doc)
    # logging.info(f"Extracted {len(chunks)} text chunks from doc {filename}")

    # Prepare lists to add to vectorstore.
    text_texts = []
    text_metadatas = []

    for idx, chunk in enumerate(chunks):
        # robustly get chunk text
        chunk_text = getattr(chunk, "text", None) or getattr(chunk, "page_content", None) or str(chunk)
        meta = {
            "source": filename,
            "chunk_index": idx,
            "chunk_type": "text",
            "total_pages": total_pages,
            "timestamp": datetime.now().isoformat(),
        }
        text_texts.append(chunk_text)
        text_metadatas.append(meta)
        metadata_store.append(meta)

    # ----------------- EXTRACT IMAGES & OCR (store OCR text as searchable text chunk) -----------------
    if file_path.lower().endswith(".pdf"):
        pdf_images = extract_pdf_images(file_path, IMAGES_FOLDER)
        logging.info(f"Found {len(pdf_images)} images in {filename}")
        for idx, img_path in enumerate(pdf_images):
            try:
                ocr_text = pytesseract.image_to_string(Image.open(img_path))
                content_for_search = ocr_text.strip() if ocr_text and ocr_text.strip() else f"[IMAGE] {Path(img_path).name}"
            except Exception as e:
                content_for_search = f"[IMAGE] {Path(img_path).name}"
                logging.warning(f"OCR failed for {img_path}: {e}")

            # metadata: store only filename for portability
            meta = {
                "source": filename,
                "chunk_index": f"img_{idx}",
                "chunk_type": "image_ocr",   # indicates this is OCR derived from an image
                "image_path": Path(img_path).name,
                "image_caption": content_for_search if content_for_search else "",
                "total_pages": total_pages,
                "timestamp": datetime.now().isoformat(),
            }

            # IMPORTANT: we append OCR text as a searchable text chunk
            text_texts.append(content_for_search)
            text_metadatas.append(meta)
            metadata_store.append(meta)
    
    if file_path.lower().endswith(".docx"):
        docx_images = extract_docx_images(file_path, IMAGES_FOLDER)
        logging.info(f"Found {len(docx_images)} images in {filename}")

        for idx, img_path in enumerate(docx_images):
            try:
                ocr_text = pytesseract.image_to_string(Image.open(img_path))
                content_for_search = (
                    ocr_text.strip()
                    if ocr_text and ocr_text.strip()
                    else f"[DOCX_IMAGE] {Path(img_path).name}"
                )
            except Exception as e:
                content_for_search = f"[DOCX_IMAGE] {Path(img_path).name}"
                logging.warning(f"OCR failed for {img_path}: {e}")

            meta = {
                "source": filename,
                "chunk_index": f"img_{idx}",
                "chunk_type": "docx_image_ocr",
                "image_path": Path(img_path).name,
                "image_caption": content_for_search if content_for_search else "",
                "timestamp": datetime.now().isoformat(),
            }

            text_texts.append(content_for_search)
            text_metadatas.append(meta)
            metadata_store.append(meta)
    
    if file_path.lower().endswith(".pptx"):
        pptx_images = extract_pptx_images(file_path, IMAGES_FOLDER)
        logging.info(f"Found {len(pptx_images)} images in {filename}")

        for idx, img_path in enumerate(pptx_images):
            try:
                ocr_text = pytesseract.image_to_string(Image.open(img_path))
                content_for_search = (
                    ocr_text.strip()
                    if ocr_text and ocr_text.strip()
                    else f"[PPTX_IMAGE] {Path(img_path).name}"
                )
            except Exception as e:
                content_for_search = f"[PPTX_IMAGE] {Path(img_path).name}"
                logging.warning(f"OCR failed for {img_path}: {e}")

            meta = {
                "source": filename,
                "chunk_index": f"img_{idx}",
                "chunk_type": "pptx_image_ocr",
                "image_path": Path(img_path).name,
                "image_caption": content_for_search if content_for_search else "",
                "timestamp": datetime.now().isoformat(),
            }

            text_texts.append(content_for_search)
            text_metadatas.append(meta)
            metadata_store.append(meta)
    

    # ----------------- STORE IN VECTOR DB -----------------
    logging.info(f"Total text-like chunks to add (including OCR): {len(text_texts)}")
    print(f"✅ Total text-like chunks to add (including OCR): {len(text_texts)}")

    if text_texts:
        # This will use vectorstore.embedding_function (text_embeddings) to compute vectors
        try:
            vectorstore.add_texts(texts=text_texts, metadatas=text_metadatas)
            logging.info(f"Added {len(text_texts)} text chunks to Chroma.")
        except Exception as e:
            logging.exception("Failed to add text chunks to Chroma: %s", e)
            print(f"❌ Failed to add text chunks to Chroma: {e}")

    # Persist DB
    try:
        vectorstore.persist()
    except Exception as e:
        logging.exception("Failed to persist vectorstore: %s", e)
        print(f"❌ Failed to persist vectorstore: {e}")

    elapsed = time.time() - start_time
    logging.info(f"Finished processing {filename} in {elapsed:.2f} sec ({total_pages} pages)")
    print(f"✅ Finished processing {filename} in {elapsed:.2f} sec ({total_pages} pages)")

# ========================
# MAIN SCRIPT
# ========================
if __name__ == "__main__":
    files = [os.path.join(DOCUMENTS_FOLDER, f) for f in os.listdir(DOCUMENTS_FOLDER)
             if os.path.isfile(os.path.join(DOCUMENTS_FOLDER, f))]

    if not files:
        print("No documents found in the folder.")
    else:
        # clear metadata_store each run, then save at the end
        metadata_store = []
        # NOTE: if you want a fresh DB, delete DB_FOLDER contents before running
        for fp in files:
            preprocess_document(fp, vectorstore, metadata_store)

        with open(METADATA_FILE, "w", encoding="utf-8") as f:
            json.dump(metadata_store, f, indent=2)

        print(f"✅ Metadata saved to {METADATA_FILE}")
        print("\n📌 Sample Metadata Preview:")
        for entry in metadata_store[:5]:
            print(json.dumps(entry, indent=2))