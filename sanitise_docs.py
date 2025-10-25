# import os
# from pathlib import Path
# import fitz
# from docx import Document
# from presidio_analyzer import AnalyzerEngine
# from presidio_anonymizer import AnonymizerEngine
# from presidio_anonymizer.entities import OperatorConfig

# # Initialize Presidio
# analyzer = AnalyzerEngine()
# anonymizer = AnonymizerEngine()

# def mask_text(text):
#     """Simple masking with Presidio"""
#     if not text.strip():
#         return text
    
#     results = analyzer.analyze(text=text, language="en", score_threshold=0.7)
    
#     if not results:
#         return text
    
#     return anonymizer.anonymize(
#         text=text,
#         analyzer_results=results,
#         operators={"DEFAULT": OperatorConfig("mask", {"masking_char": "*", "chars_to_mask": 10,"from_end":True })}
#     ).text

# def process_docx(input_path, output_path):
#     """Process DOCX file"""
#     doc = Document(input_path)
    
#     for paragraph in doc.paragraphs:
#         if paragraph.text.strip():
#             paragraph.text = mask_text(paragraph.text)
    
#     for table in doc.tables:
#         for row in table.rows:
#             for cell in row.cells:
#                 if cell.text.strip():
#                     cell.text = mask_text(cell.text)
    
#     Path(output_path).parent.mkdir(parents=True, exist_ok=True)
#     doc.save(output_path)
#     print(f"✅ Done: {output_path}")

# def process_pdf(input_path, output_path):
#     """Process PDF file"""
#     doc = fitz.open(input_path)
    
#     for page in doc:
#         text_instances = page.get_text("words")
        
#         for inst in text_instances:
#             original_text = inst[4]
#             if original_text.strip():
#                 masked_text = mask_text(original_text)
#                 if masked_text != original_text:
#                     bbox = fitz.Rect(inst[0], inst[1], inst[2], inst[3])
#                     page.add_redact_annot(bbox, text=masked_text, fill=(1, 1, 1))
        
#         page.apply_redactions()
    
#     Path(output_path).parent.mkdir(parents=True, exist_ok=True)
#     doc.save(output_path)
#     print(f"✅ Done: {output_path}")

# # Main execution
# if __name__ == "__main__":
#     INPUT_FOLDER = "documents"
#     OUTPUT_FOLDER = "sanitized_docs"
    
#     Path(OUTPUT_FOLDER).mkdir(exist_ok=True)
    
#     for file in Path(INPUT_FOLDER).glob("*"):
#         output_file = Path(OUTPUT_FOLDER) / file.name
        
#         if file.suffix.lower() == ".docx":
#             process_docx(file, output_file)
#         elif file.suffix.lower() == ".pdf":
#             process_pdf(file, output_file)
#         else:
#             print(f"⚠️ Skipping: {file}")
    
#     print("✅ All files processed with Presidio!")


import os
from pathlib import Path
import fitz  # PyMuPDF
from docx import Document
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

# ------------------ Configuration ------------------
MASK_CHAR = "*"
INPUT_FOLDER = "documents"
OUTPUT_FOLDER = "sanitized_docs"
LANGUAGE = "en"

# ------------------ Initialize Presidio ------------------
analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

# ------------------ Position-Preserving Masking ------------------
def mask_text_preserve_position(text: str) -> str:
    """Mask sensitive data while preserving exact character positions"""
    if not text.strip():
        return text

    # Analyze for sensitive entities
    results = analyzer.analyze(
        text=text, 
        language=LANGUAGE, 
        score_threshold=0.7
    )

    if not results:
        return text

    # Create masked text while preserving positions
    masked_chars = list(text)
    
    for result in results:
        start = result.start
        end = result.end
        
        # Mask only the sensitive parts, keep everything else
        for i in range(start, end):
            if i < len(masked_chars) and masked_chars[i].isalnum():
                masked_chars[i] = MASK_CHAR
    
    return ''.join(masked_chars)

# ------------------ DOCX Sanitization (Preserves Exact Positions) ------------------
def sanitize_docx_preserve_positions(input_path, output_path):
    """Sanitize DOCX while keeping text in exact same positions"""
    doc = Document(input_path)
    
    # Process paragraphs
    for paragraph in doc.paragraphs:
        original_text = paragraph.text
        if original_text.strip():
            masked_text = mask_text_preserve_position(original_text)
            paragraph.text = masked_text
    
    # Process tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                original_text = cell.text
                if original_text.strip():
                    masked_text = mask_text_preserve_position(original_text)
                    cell.text = masked_text
    
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    print(f"✅ DOCX with preserved positions: {output_path}")

# ------------------ PDF Sanitization (Preserves Exact Positions) ------------------
def sanitize_pdf_preserve_positions(input_path, output_path):
    """Sanitize PDF while keeping text in exact same positions"""
    doc = fitz.open(input_path)
    
    for page in doc:
        # Get text with exact positions
        text_instances = page.get_text("words")
        
        # Process each text instance
        for inst in text_instances:
            original_text = inst[4]
            if original_text.strip():
                masked_text = mask_text_preserve_position(original_text)
                
                if masked_text != original_text:
                    # Create redaction area for exact position
                    bbox = fitz.Rect(inst[0], inst[1], inst[2], inst[3])
                    
                    # Redact original and add masked text in same position
                    page.add_redact_annot(bbox, text=masked_text, fill=(1, 1, 1))
        
        # Apply all redactions
        page.apply_redactions()
    
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    print(f"✅ PDF with preserved positions: {output_path}")

# ------------------ Alternative: Character-by-Character PDF Processing ------------------
def sanitize_pdf_character_level(input_path, output_path):
    """Even more precise PDF sanitization at character level"""
    doc = fitz.open(input_path)
    
    for page in doc:
        # Get character-level information
        chars = page.get_text("rawdict")["blocks"]
        
        for block in chars:
            if "lines" in block:
                for line in block["lines"]:
                    for span in line["spans"]:
                        original_text = span["text"]
                        if original_text.strip():
                            masked_text = mask_text_preserve_position(original_text)
                            
                            if masked_text != original_text:
                                # Redact at character level
                                bbox = fitz.Rect(span["bbox"])
                                page.add_redact_annot(bbox, text=masked_text, fill=(1, 1, 1))
        
        page.apply_redactions()
    
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    print(f"✅ PDF with character-level precision: {output_path}")

# ------------------ Main Processing ------------------
def sanitize_folder_preserve_positions(input_folder, output_folder):
    """Process all files while preserving text positions"""
    Path(output_folder).mkdir(exist_ok=True)

    for file in Path(input_folder).glob("*"):
        output_file = Path(output_folder) / file.name

        if file.suffix.lower() == ".docx":
            sanitize_docx_preserve_positions(file, output_file)
        elif file.suffix.lower() == ".pdf":
            sanitize_pdf_preserve_positions(file, output_file)
        else:
            print(f"⚠️ Skipping: {file}")

# ------------------ Test Function ------------------
def test_position_preservation():
    """Test that positions are preserved"""
    test_cases = [
        "Mr. John Smith",
        "Contact: john@example.com",
        "Phone: 123-456-7890",
        "Members\nMr. P. D. B*******\nRepresenting"
    ]
    
    print("Testing position preservation:")
    for test in test_cases:
        masked = mask_text_preserve_position(test)
        print(f"Original: '{test}'")
        print(f"Masked:   '{masked}'")
        print(f"Length preserved: {len(test) == len(masked)}")
        print("-" * 40)

# ------------------ Main Entry ------------------
if __name__ == "__main__":
    print("🚀 Starting sanitization with position preservation...")
    
    # Test position preservation
    test_position_preservation()
    
    # Process documents
    sanitize_folder_preserve_positions(INPUT_FOLDER, OUTPUT_FOLDER)
    print("✅ All documents processed with position preservation!")