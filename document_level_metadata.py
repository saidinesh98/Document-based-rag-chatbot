import os
import io
import fitz  # PyMuPDF
from docx import Document
import pytesseract
from PIL import Image
import pandas as pd
from pathlib import Path

# Output table rows
rows = []

# ----------------- PDF Processing -----------------
def process_pdf(file_path):
    doc = fitz.open(file_path)
    total_paragraphs = 0
    total_tables = 0  # optional
    unique_images = set()
    images_context = []

    for page in doc:
        text_blocks = page.get_text("blocks")
        total_paragraphs += sum(1 for b in text_blocks if b[4].strip() != "")

        for img_index, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            if xref in unique_images:
                continue
            unique_images.add(xref)

            # Safely get image rectangles
            rects = page.get_image_rects(img)
            context_found = False
            if rects:
                x0, y0, x1, y1 = rects[0]

                # Find nearest text block
                closest_text = ""
                min_distance = float("inf")
                for b in text_blocks:
                    block_text = b[4].strip()
                    if not block_text:
                        continue
                    by_center = (b[1] + b[3]) / 2
                    img_center = (y0 + y1) / 2
                    distance = abs(by_center - img_center)
                    if distance < min_distance:
                        min_distance = distance
                        closest_text = block_text

                if closest_text.strip():
                    clean_text = " ".join(closest_text.split())
                    words = clean_text.split()
                    truncated_text = " ".join(words[:40])
                    images_context.append(truncated_text)
                    context_found = True

            # Fallback to OCR if no text context found
            if not context_found:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                img_pil = Image.open(io.BytesIO(image_bytes))
                ocr_text = pytesseract.image_to_string(img_pil)
                clean_ocr = " ".join(ocr_text.split())
                truncated_text = " ".join(clean_ocr.split()[:40])
                images_context.append(truncated_text)

    rows.append({
        "filename": Path(file_path).name,
        "type": "pdf",
        "total_pages": len(doc),
        "total_paragraphs": total_paragraphs,
        "total_tables": total_tables,
        "total_images": len(unique_images),
        "images_context": images_context
    })
    print(f"✅ Processed PDF: {file_path}, unique images: {len(unique_images)}")


# ----------------- DOCX Processing -----------------
def process_docx(file_path):
    doc = Document(file_path)
    total_paragraphs = len([p for p in doc.paragraphs if p.text.strip() != ""])
    total_tables = len(doc.tables)
    total_images = 0
    images_context = []

    # Extract inline images for OCR
    for rel in doc.part._rels:
        rel_target = doc.part._rels[rel].target_part
        if "image" in rel_target.content_type:
            total_images += 1
            image_bytes = rel_target.blob
            img_pil = Image.open(io.BytesIO(image_bytes))
            ocr_text = pytesseract.image_to_string(img_pil)
            clean_ocr = " ".join(ocr_text.split())
            truncated_text = " ".join(clean_ocr.split()[:40])
            images_context.append(truncated_text)

    rows.append({
        "filename": Path(file_path).name,
        "type": "docx",
        "total_pages": None,
        "total_paragraphs": total_paragraphs,
        "total_tables": total_tables,
        "total_images": total_images,
        "images_context": images_context
    })
    print(f"✅ Processed DOCX: {file_path}, images: {total_images}")


# ----------------- Batch Folder Processing -----------------
def process_folder(input_folder):
    for file in Path(input_folder).glob("*"):
        if file.suffix.lower() == ".pdf":
            process_pdf(str(file))
        elif file.suffix.lower() == ".docx":
            process_docx(str(file))
        else:
            print(f"⚠️ Skipping unsupported file: {file}")


# ----------------- Main -----------------
if __name__ == "__main__":
    input_folder = "documents"  # folder with PDF/DOCX files
    process_folder(input_folder)

    # Save CSV
    df = pd.DataFrame(rows)
    df.to_csv("documents_summary.csv", index=False)
    print("✅ Document summary saved as documents_summary1.csv")