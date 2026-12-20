from typing import List, Dict, Any, Tuple
import re


def _extract_email_header(content: str, header: str) -> str:
    """Extract a specific email header value from chunk content."""
    match = re.search(rf"^{header}:\s*(.+)$", content, re.MULTILINE | re.IGNORECASE)
    return match.group(1).strip() if match else ""


def build_rag_context(chunks: List[Dict[str, Any]]) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Formats reranked document chunks into context for the LLM prompt.
    Handles both email chunks (doc_type=EMAIL) and document chunks (PDF, TXT, etc.)
    Extracts standardized source citations with email-specific fields.
    """
    context_blocks = []
    sources = []
    seen_sources = set()

    for idx, chunk in enumerate(chunks, start=1):
        filename = chunk.get("filename", "Document")
        page = chunk.get("page_number", 1)
        department = chunk.get("department", "General")
        content = chunk.get("content", chunk.get("text", ""))
        doc_type = chunk.get("document_type", chunk.get("doc_type", "DOC"))

        # Email-specific formatting
        if doc_type == "EMAIL" or "From:" in content or "Subject:" in content:
            sender = _extract_email_header(content, "From")
            recipient = _extract_email_header(content, "To")
            subject = _extract_email_header(content, "Subject")
            date = _extract_email_header(content, "Date")
            email_file = _extract_email_header(content, "Email File")

            header_line = (
                f"--- Email [{idx}] ---\n"
                f"File: {email_file or filename} | Department: {department}\n"
            )
            if sender:
                header_line += f"From: {sender}\n"
            if recipient:
                header_line += f"To: {recipient}\n"
            if subject:
                header_line += f"Subject: {subject}\n"
            if date:
                header_line += f"Date: {date}\n"

            context_blocks.append(header_line + f"Content:\n{content}\n")

            source_key = email_file or f"{filename}_{idx}"
            if source_key not in seen_sources:
                seen_sources.add(source_key)
                sources.append({
                    "filename": email_file or filename,
                    "page_number": page,
                    "department": department,
                    "document_type": "EMAIL",
                    "chunk_id": chunk.get("chunk_id", ""),
                    "score": round(chunk.get("score", 0.0), 4),
                    "from": sender,
                    "subject": subject,
                    "date": date
                })
        else:
            # Standard document chunk
            context_blocks.append(
                f"--- Document [{idx}] ---\n"
                f"File: {filename} | Page {page} | Department: {department}\n"
                f"Content:\n{content}\n"
            )

            source_key = f"{filename}_page_{page}"
            if source_key not in seen_sources:
                seen_sources.add(source_key)
                sources.append({
                    "filename": filename,
                    "page_number": page,
                    "department": department,
                    "document_type": doc_type,
                    "chunk_id": chunk.get("chunk_id", ""),
                    "score": round(chunk.get("score", 0.0), 4)
                })

    full_context = "\n".join(context_blocks)
    return full_context, sources
