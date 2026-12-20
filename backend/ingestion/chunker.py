import re
import uuid
from typing import List, Dict, Any, Optional
from backend.config import settings

def _split_into_sentences(text: str) -> List[str]:
    """Split text into sentences using regex boundary pattern."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sentences if s.strip()]

def _split_into_paragraphs(text: str) -> List[str]:
    """Split text into paragraphs by double newlines."""
    paragraphs = re.split(r'\n\s*\n', text)
    return [p.strip() for p in paragraphs if p.strip()]

def chunk_text_by_strategy(
    text: str,
    chunk_size_tokens: int = 512,
    overlap_tokens: int = 64,
    strategy: str = "sentence"
) -> List[str]:
    """
    Splits text according to strategy: 'sentence', 'paragraph', or 'fixed'.
    Approx 1 token = 4 characters / 1 word ~ 1.3 tokens.
    """
    if not text or not text.strip():
        return []

    strategy = (strategy or "sentence").lower()

    if strategy == "sentence":
        units = _split_into_sentences(text)
    elif strategy == "paragraph":
        units = _split_into_paragraphs(text)
    else:  # fixed strategy
        char_chunk_size = chunk_size_tokens * 4
        char_overlap = overlap_tokens * 4
        chunks = []
        start = 0
        text_length = len(text)
        step = max(1, char_chunk_size - char_overlap)
        while start < text_length:
            chunk_str = text[start:start + char_chunk_size].strip()
            if chunk_str:
                chunks.append(chunk_str)
            start += step
        return chunks

    if not units:
        return [text.strip()]

    chunks = []
    current_chunk: List[str] = []
    current_tokens = 0

    for unit in units:
        unit_tokens = max(1, len(unit.split()))
        if current_tokens + unit_tokens > chunk_size_tokens and current_chunk:
            combined = "\n\n".join(current_chunk) if strategy == "paragraph" else " ".join(current_chunk)
            chunks.append(combined.strip())
            
            # Compute overlap units from the tail
            overlap_count = 0
            overlap_units: List[str] = []
            for prev_u in reversed(current_chunk):
                p_toks = max(1, len(prev_u.split()))
                if overlap_count + p_toks <= overlap_tokens:
                    overlap_units.insert(0, prev_u)
                    overlap_count += p_toks
                else:
                    break
            current_chunk = overlap_units + [unit]
            current_tokens = sum(max(1, len(u.split())) for u in current_chunk)
        else:
            current_chunk.append(unit)
            current_tokens += unit_tokens

    if current_chunk:
        combined = "\n\n".join(current_chunk) if strategy == "paragraph" else " ".join(current_chunk)
        if combined.strip():
            chunks.append(combined.strip())

    return chunks

def chunk_pages(
    pages: List[Dict[str, Any]],
    chunk_size_tokens: Optional[int] = None,
    overlap_tokens: Optional[int] = None,
    strategy: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Chunks document pages into structured segment dictionaries.
    Configurable via backend.config.settings defaults.
    """
    size = chunk_size_tokens or settings.CHUNK_SIZE
    overlap = overlap_tokens if overlap_tokens is not None else settings.CHUNK_OVERLAP
    strat = strategy or settings.CHUNK_STRATEGY

    chunks = []
    chunk_index = 0

    for page in pages:
        page_number = page.get("page_number", 1)
        text = page.get("text", "")

        if not text or not text.strip():
            continue

        raw_chunks = chunk_text_by_strategy(
            text,
            chunk_size_tokens=size,
            overlap_tokens=overlap,
            strategy=strat
        )

        for chunk_text in raw_chunks:
            if not chunk_text.strip():
                continue
            token_count = len(chunk_text.split())
            chunks.append({
                "chunk_id": f"chunk_{uuid.uuid4().hex[:12]}",
                "content": chunk_text,
                "page_number": page_number,
                "chunk_index": chunk_index,
                "token_count": token_count
            })
            chunk_index += 1

    return chunks
