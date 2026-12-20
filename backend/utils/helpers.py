import re
import hashlib
from typing import List

def clean_text_content(text: str) -> str:
    """Clean and normalize text extracted from documents."""
    if not text:
        return ""
    # Normalize line breaks and multiple spaces
    text = re.sub(r'\r\n|\r', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]{2,}', ' ', text)
    # Strip invalid unicode controls
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text.strip()

def compute_file_hash(file_bytes: bytes) -> str:
    """Compute SHA256 checksum of a file to avoid duplicates."""
    return hashlib.sha256(file_bytes).hexdigest()

def simple_tokenize(text: str) -> List[str]:
    """Tokenize text into lowercase alphanumeric words for BM25."""
    return re.findall(r'\w+', text.lower())
