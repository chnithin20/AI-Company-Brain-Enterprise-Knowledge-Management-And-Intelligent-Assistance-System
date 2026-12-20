import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd

from backend.config import settings
from backend.utils.logger import logger
from backend.ingestion.cleaner import clean_extracted_text
from backend.ingestion.chunker import chunk_pages
from backend.ingestion.metadata_gen import generate_chunk_metadata

class DatasetLoader:
    """
    One-shot dataset loader that reads all files in dataset/ recursively.
    Routes by extension:
      .csv   -> pandas read_csv (row-per-chunk or field concatenation strategy)
      .json  -> flatten nested keys into descriptive text chunks
      .jsonl -> load individual record lines into formatted text chunks
      .txt / .md -> section/paragraph splitting
      .pdf   -> pdfplumber or pypdf text extraction
    Produces standardized items: { 'text': str, 'source': str, 'doc_type': str, 'metadata': dict }
    """

    def __init__(self, dataset_dir: Optional[str] = None):
        self.dataset_dir = Path(dataset_dir) if dataset_dir else Path(settings.DATASET_DIR)

    def load_all(self, max_csv_rows: int = 500) -> List[Dict[str, Any]]:
        """
        Recursively scans and processes dataset directory.
        max_csv_rows: guard against gigabyte-scale CSVs (like emails.csv 1.4GB)
        """
        logger.info(f"Starting dataset load from: {self.dataset_dir}")
        if not self.dataset_dir.exists():
            logger.error(f"Dataset directory does not exist: {self.dataset_dir}")
            return []

        all_loaded_chunks: List[Dict[str, Any]] = []
        files_scanned = 0

        for root, dirs, files in os.walk(self.dataset_dir):
            for file_name in files:
                file_path = Path(root) / file_name
                rel_path = file_path.relative_to(self.dataset_dir).as_posix()
                
                # Skip temporary or hidden files
                if file_name.startswith(".") or file_name.endswith(".tmp"):
                    continue

                try:
                    chunks = self.process_file(file_path, rel_path, max_csv_rows=max_csv_rows)
                    if chunks:
                        all_loaded_chunks.extend(chunks)
                        files_scanned += 1
                        logger.info(f"Loaded {len(chunks)} chunks from {rel_path}")
                except Exception as e:
                    logger.error(f"Error loading file {rel_path}: {e}", exc_info=True)

        logger.info(f"Dataset load complete: Scanned {files_scanned} files, produced {len(all_loaded_chunks)} total chunks.")
        return all_loaded_chunks

    def process_file(self, file_path: Path, rel_source: str, max_csv_rows: int = 500) -> List[Dict[str, Any]]:
        ext = file_path.suffix.lower()

        if ext == ".csv":
            return self._process_csv(file_path, rel_source, max_rows=max_csv_rows)
        elif ext == ".json":
            return self._process_json(file_path, rel_source)
        elif ext == ".jsonl":
            return self._process_jsonl(file_path, rel_source)
        elif ext in [".txt", ".md"]:
            return self._process_text_md(file_path, rel_source)
        elif ext == ".pdf":
            return self._process_pdf(file_path, rel_source)
        else:
            logger.debug(f"Skipping unsupported file extension {ext} for {rel_source}")
            return []

    def _process_csv(self, file_path: Path, rel_source: str, max_rows: int = 500) -> List[Dict[str, Any]]:
        """
        Processes CSV files row by row.
        Special handling for Enron email dataset (emails.csv) which has 'file' and 'message' columns:
        - Parses email headers (From, To, Subject, Date) and body from the raw message string.
        - Produces one richly structured chunk per email for high-quality RAG retrieval.
        Falls back to generic field-concatenation for other CSV formats.
        """
        chunks: List[Dict[str, Any]] = []
        try:
            is_huge = file_path.stat().st_size > 10 * 1024 * 1024  # >10MB
            if is_huge:
                logger.info(f"Large CSV detected ({file_path.name}). Loading first {max_rows} rows.")
                df = pd.read_csv(file_path, nrows=max_rows, low_memory=False, encoding="utf-8", on_bad_lines="skip")
            else:
                df = pd.read_csv(file_path, low_memory=False, encoding="utf-8", on_bad_lines="skip")

            columns = df.columns.tolist()
            doc_type = "EMAIL" if "message" in columns else "CSV"

            is_email_dataset = "message" in columns and "file" in columns

            for idx, row in df.iterrows():
                if is_email_dataset:
                    content_text = self._parse_email_message(
                        raw_message=str(row.get("message", "")),
                        file_id=str(row.get("file", f"email_{idx}"))
                    )
                else:
                    # Generic: field concatenation
                    row_parts = []
                    for col in columns:
                        val = str(row[col]) if pd.notna(row[col]) else ""
                        if val.strip():
                            row_parts.append(f"{col}: {val.strip()}")
                    content_text = clean_extracted_text("\n".join(row_parts))

                if not content_text or len(content_text.strip()) < 20:
                    continue

                chunk_id = f"email_{file_path.stem}_{idx}" if is_email_dataset else f"csv_{file_path.stem}_{idx}"
                department = self._infer_email_department(content_text) if is_email_dataset else self._infer_department(rel_source)

                meta = generate_chunk_metadata(
                    filename=rel_source,
                    department=department,
                    uploaded_by="DatasetLoader",
                    chunk_id=chunk_id,
                    page_number=1,
                    chunk_index=int(idx),
                    total_chunks=len(df),
                    word_count=len(content_text.split()),
                    doc_type=doc_type,
                    extra_meta={
                        "row_index": int(idx),
                        "source_dataset_file": rel_source,
                        "email_file": str(row.get("file", "")) if is_email_dataset else ""
                    }
                )

                chunks.append({
                    "text": content_text,
                    "content": content_text,
                    "source": rel_source,
                    "doc_type": doc_type,
                    "metadata": meta,
                    "chunk_id": chunk_id,
                    "filename": rel_source,
                    "department": department,
                    "page_number": 1
                })

        except Exception as e:
            logger.error(f"Failed to parse CSV {rel_source}: {e}")

        return chunks

    def _parse_email_message(self, raw_message: str, file_id: str) -> str:
        """
        Parses a raw Enron email message string into structured text for RAG.
        Extracts: From, To, Cc, Subject, Date, Body.
        Returns a clean structured text representation.
        """
        import re

        if not raw_message or raw_message == "nan":
            return ""

        # Replace literal \\n with real newlines (CSV encoding artifact)
        msg = raw_message.replace("\\n", "\n").replace("\\t", "\t")

        lines = msg.split("\n")
        headers = {}
        body_lines = []
        in_body = False
        header_keys = {"from", "to", "cc", "bcc", "subject", "date", "x-from", "x-to"}

        for line in lines:
            if in_body:
                body_lines.append(line)
                continue

            if line.strip() == "":
                if headers:  # blank line separates headers from body
                    in_body = True
                continue

            # Try to match header line
            match = re.match(r'^([A-Za-z\-]+):\s*(.*)', line)
            if match:
                key = match.group(1).lower()
                value = match.group(2).strip()
                if key in header_keys:
                    headers[key] = value
            else:
                # Non-header line before body starts — still treat as body
                if headers:
                    in_body = True
                    body_lines.append(line)

        body = clean_extracted_text("\n".join(body_lines))

        # Skip near-empty emails (no meaningful body)
        if len(body.strip()) < 10 and not headers.get("subject"):
            return ""

        # Build structured text for embedding
        parts = [f"Email File: {file_id}"]
        if headers.get("from"):
            parts.append(f"From: {headers['from']}")
        if headers.get("to"):
            parts.append(f"To: {headers['to']}")
        if headers.get("cc"):
            parts.append(f"Cc: {headers['cc']}")
        if headers.get("subject"):
            parts.append(f"Subject: {headers['subject']}")
        if headers.get("date"):
            parts.append(f"Date: {headers['date']}")
        if body:
            # Truncate very long bodies to ~1000 chars to avoid extremely large chunks
            body_snippet = body[:1000].strip()
            if len(body) > 1000:
                body_snippet += " ..."
            parts.append(f"Body:\n{body_snippet}")

        return "\n".join(parts)

    def _infer_email_department(self, content_text: str) -> str:
        """
        Infers department from email content keywords.
        Maps common Enron email topics to enterprise departments.
        """
        lower = content_text.lower()
        if any(k in lower for k in ["trading", "power", "gas", "energy", "market", "price", "mwh", "engas"]):
            return "Trading"
        elif any(k in lower for k in ["legal", "lawsuit", "attorney", "contract", "nda", "compliance"]):
            return "Legal"
        elif any(k in lower for k in ["finance", "accounting", "invoice", "payment", "budget", "revenue"]):
            return "Finance"
        elif any(k in lower for k in ["hr", "hire", "vacation", "leave", "employee", "salary", "benefit"]):
            return "HR"
        elif any(k in lower for k in ["engineering", "pipeline", "technical", "system", "server", "software"]):
            return "Engineering"
        elif any(k in lower for k in ["project", "schedule", "milestone", "roadmap", "plan", "deadline"]):
            return "Projects"
        return "General"

    def _process_json(self, file_path: Path, rel_source: str) -> List[Dict[str, Any]]:
        """Flatten nested JSON records and chunk."""
        chunks: List[Dict[str, Any]] = []
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                data = json.load(f)

            text_repr = ""
            if isinstance(data, list):
                # List of objects
                for idx, item in enumerate(data):
                    flat_text = json.dumps(item, indent=2, ensure_ascii=False)
                    cleaned = clean_extracted_text(flat_text)
                    chunk_id = f"json_{file_path.stem}_{idx}"
                    meta = generate_chunk_metadata(
                        filename=rel_source,
                        department=self._infer_department(rel_source),
                        uploaded_by="DatasetLoader",
                        chunk_id=chunk_id,
                        page_number=1,
                        chunk_index=idx,
                        total_chunks=len(data),
                        word_count=len(cleaned.split()),
                        doc_type="JSON"
                    )
                    chunks.append({
                        "text": cleaned,
                        "content": cleaned,
                        "source": rel_source,
                        "doc_type": "JSON",
                        "metadata": meta,
                        "chunk_id": chunk_id,
                        "filename": rel_source,
                        "department": meta["department"],
                        "page_number": 1
                    })
                return chunks
            else:
                # Nested dict
                text_repr = json.dumps(data, indent=2, ensure_ascii=False)

            cleaned = clean_extracted_text(text_repr)
            pages = [{"page_number": 1, "text": cleaned}]
            chunk_data = chunk_pages(pages, chunk_size_tokens=settings.CHUNK_SIZE, overlap_tokens=settings.CHUNK_OVERLAP)

            for item in chunk_data:
                meta = generate_chunk_metadata(
                    filename=rel_source,
                    department=self._infer_department(rel_source),
                    uploaded_by="DatasetLoader",
                    chunk_id=item["chunk_id"],
                    page_number=item["page_number"],
                    chunk_index=item["chunk_index"],
                    total_chunks=len(chunk_data),
                    word_count=item["token_count"],
                    doc_type="JSON"
                )
                chunks.append({
                    "text": item["content"],
                    "content": item["content"],
                    "source": rel_source,
                    "doc_type": "JSON",
                    "metadata": meta,
                    "chunk_id": item["chunk_id"],
                    "filename": rel_source,
                    "department": meta["department"],
                    "page_number": item["page_number"]
                })

        except Exception as e:
            logger.error(f"Failed to process JSON {rel_source}: {e}")

        return chunks

    def _process_jsonl(self, file_path: Path, rel_source: str) -> List[Dict[str, Any]]:
        """Handles JSONL files (such as chunks.jsonl, rag_records.jsonl, all_questions.jsonl)."""
        chunks: List[Dict[str, Any]] = []
        try:
            records = []
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line_str = line.strip()
                    if line_str:
                        records.append(json.loads(line_str))

            for idx, rec in enumerate(records):
                # Determine text content based on record structure
                if "chunk_text" in rec:
                    content = rec["chunk_text"]
                elif "content" in rec:
                    content = rec["content"]
                elif "question" in rec and "expected_answer" in rec:
                    content = f"Question: {rec['question']}\nExpected Answer: {rec.get('expected_answer', '')}"
                else:
                    content = json.dumps(rec, ensure_ascii=False)

                cleaned = clean_extracted_text(content)
                if not cleaned:
                    continue

                chunk_id = rec.get("chunk_id") or f"jsonl_{file_path.stem}_{idx}"
                meta = generate_chunk_metadata(
                    filename=rel_source,
                    department=self._infer_department(rel_source),
                    uploaded_by="DatasetLoader",
                    chunk_id=chunk_id,
                    page_number=1,
                    chunk_index=idx,
                    total_chunks=len(records),
                    word_count=len(cleaned.split()),
                    doc_type="JSONL",
                    extra_meta=rec if isinstance(rec, dict) else None
                )

                chunks.append({
                    "text": cleaned,
                    "content": cleaned,
                    "source": rel_source,
                    "doc_type": "JSONL",
                    "metadata": meta,
                    "chunk_id": chunk_id,
                    "filename": rel_source,
                    "department": meta["department"],
                    "page_number": 1
                })

        except Exception as e:
            logger.error(f"Failed to process JSONL {rel_source}: {e}")

        return chunks

    def _process_text_md(self, file_path: Path, rel_source: str) -> List[Dict[str, Any]]:
        """Reads TXT or Markdown file, cleans and chunks using configured strategy."""
        chunks: List[Dict[str, Any]] = []
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                raw_text = f.read()

            cleaned = clean_extracted_text(raw_text)
            pages = [{"page_number": 1, "text": cleaned}]
            chunk_data = chunk_pages(
                pages,
                chunk_size_tokens=settings.CHUNK_SIZE,
                overlap_tokens=settings.CHUNK_OVERLAP,
                strategy=settings.CHUNK_STRATEGY
            )

            doc_type = "MD" if file_path.suffix.lower() == ".md" else "TXT"

            for item in chunk_data:
                meta = generate_chunk_metadata(
                    filename=rel_source,
                    department=self._infer_department(rel_source),
                    uploaded_by="DatasetLoader",
                    chunk_id=item["chunk_id"],
                    page_number=item["page_number"],
                    chunk_index=item["chunk_index"],
                    total_chunks=len(chunk_data),
                    word_count=item["token_count"],
                    doc_type=doc_type
                )
                chunks.append({
                    "text": item["content"],
                    "content": item["content"],
                    "source": rel_source,
                    "doc_type": doc_type,
                    "metadata": meta,
                    "chunk_id": item["chunk_id"],
                    "filename": rel_source,
                    "department": meta["department"],
                    "page_number": item["page_number"]
                })

        except Exception as e:
            logger.error(f"Failed to process markdown/text {rel_source}: {e}")

        return chunks

    def _process_pdf(self, file_path: Path, rel_source: str) -> List[Dict[str, Any]]:
        """Extracts text from PDF and chunks."""
        chunks: List[Dict[str, Any]] = []
        try:
            with open(file_path, "rb") as f:
                content_bytes = f.read()

            from backend.ingestion.parser import parse_document
            raw_pages = parse_document(content_bytes, file_path.name)
            for page in raw_pages:
                page["text"] = clean_extracted_text(page["text"])

            chunk_data = chunk_pages(
                raw_pages,
                chunk_size_tokens=settings.CHUNK_SIZE,
                overlap_tokens=settings.CHUNK_OVERLAP,
                strategy=settings.CHUNK_STRATEGY
            )

            for item in chunk_data:
                meta = generate_chunk_metadata(
                    filename=rel_source,
                    department=self._infer_department(rel_source),
                    uploaded_by="DatasetLoader",
                    chunk_id=item["chunk_id"],
                    page_number=item["page_number"],
                    chunk_index=item["chunk_index"],
                    total_chunks=len(chunk_data),
                    word_count=item["token_count"],
                    doc_type="PDF"
                )
                chunks.append({
                    "text": item["content"],
                    "content": item["content"],
                    "source": rel_source,
                    "doc_type": "PDF",
                    "metadata": meta,
                    "chunk_id": item["chunk_id"],
                    "filename": rel_source,
                    "department": meta["department"],
                    "page_number": item["page_number"]
                })

        except Exception as e:
            logger.error(f"Failed to process PDF {rel_source}: {e}")

        return chunks

    def _infer_department(self, rel_source: str) -> str:
        """Infers department or project category based on file path."""
        p = rel_source.lower()
        if "project" in p:
            return "Projects"
        elif "hr" in p or "employee" in p:
            return "HR"
        elif "finance" in p or "reimbursement" in p:
            return "Finance"
        elif "engineering" in p or "soc" in p or "architecture" in p:
            return "Engineering"
        elif "policy" in p or "gdpr" in p or "security" in p:
            return "Policies"
        elif "legal" in p or "nda" in p:
            return "Legal"
        return "General"

dataset_loader = DatasetLoader()
