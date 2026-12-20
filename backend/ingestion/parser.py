import io
import os
import json
from typing import List, Dict, Any
import pandas as pd
from backend.utils.logger import logger

def parse_document(file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
    """
    Parses PDF, DOCX, TXT, MD, CSV, or JSON file bytes and returns structured pages/sections.
    Output format: list of dicts [{'page_number': 1, 'text': '...'}]
    """
    ext = os.path.splitext(filename)[1].lower()
    pages: List[Dict[str, Any]] = []

    try:
        if ext == ".pdf":
            # Attempt with pdfplumber first, fallback to PyPDF2/pypdf
            try:
                import pdfplumber
                with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                    for idx, page in enumerate(pdf.pages):
                        text = page.extract_text() or ""
                        if text.strip():
                            pages.append({"page_number": idx + 1, "text": text})
            except Exception as e_pdf:
                logger.warning(f"pdfplumber extraction failed for {filename}: {e_pdf}. Falling back to PyPDF2/pypdf.")
                try:
                    import PyPDF2
                    reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
                    for idx, page in enumerate(reader.pages):
                        text = page.extract_text() or ""
                        if text.strip():
                            pages.append({"page_number": idx + 1, "text": text})
                except Exception as e_pypdf:
                    import pypdf
                    reader = pypdf.PdfReader(io.BytesIO(file_bytes))
                    for idx, page in enumerate(reader.pages):
                        text = page.extract_text() or ""
                        if text.strip():
                            pages.append({"page_number": idx + 1, "text": text})

        elif ext == ".docx":
            import docx
            doc = docx.Document(io.BytesIO(file_bytes))
            full_text = [p.text for p in doc.paragraphs if p.text.strip()]
            pages.append({"page_number": 1, "text": "\n".join(full_text)})

        elif ext == ".csv":
            df = pd.read_csv(io.BytesIO(file_bytes))
            csv_text = df.to_string(index=False)
            pages.append({"page_number": 1, "text": csv_text})

        elif ext in [".txt", ".md"]:
            text = file_bytes.decode("utf-8", errors="replace")
            pages.append({"page_number": 1, "text": text})

        elif ext == ".json":
            raw_data = json.loads(file_bytes.decode("utf-8", errors="replace"))
            if isinstance(raw_data, list):
                text_repr = "\n".join([json.dumps(item, ensure_ascii=False) for item in raw_data])
            else:
                text_repr = json.dumps(raw_data, indent=2, ensure_ascii=False)
            pages.append({"page_number": 1, "text": text_repr})

        else:
            raise ValueError(f"Unsupported file format: {ext}")

    except Exception as e:
        logger.error(f"Error parsing document {filename}: {str(e)}")
        raise e

    return pages
