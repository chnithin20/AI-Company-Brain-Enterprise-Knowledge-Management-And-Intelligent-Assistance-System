import datetime
import os
from typing import Dict, Any, Optional

def generate_chunk_metadata(
    filename: str,
    department: str = "General",
    uploaded_by: str = "System",
    chunk_id: str = "",
    page_number: int = 1,
    chunk_index: int = 0,
    total_chunks: int = 1,
    word_count: int = 0,
    doc_type: Optional[str] = None,
    extra_meta: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Generates standardized chunk metadata according to Phase 0.6 specification.
    Captures: source_file, doc_type, chunk_index, total_chunks, ingestion_timestamp, word_count.
    """
    ext = os.path.splitext(filename)[1].replace(".", "").upper() or "DOC"
    resolved_doc_type = doc_type or ext
    now_iso = datetime.datetime.utcnow().isoformat()
    
    meta = {
        # Core 0.6 spec fields
        "source_file": filename,
        "doc_type": resolved_doc_type,
        "chunk_index": chunk_index,
        "total_chunks": total_chunks,
        "ingestion_timestamp": now_iso,
        "word_count": word_count,
        
        # Existing pipeline compatibility fields
        "filename": filename,
        "department": department,
        "uploaded_by": uploaded_by,
        "upload_time": now_iso,
        "chunk_id": chunk_id,
        "page_number": page_number,
        "document_type": resolved_doc_type,
    }
    
    if extra_meta:
        meta.update(extra_meta)
        
    return meta
