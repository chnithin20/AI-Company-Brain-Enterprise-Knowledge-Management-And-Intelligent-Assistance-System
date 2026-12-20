from backend.utils.helpers import clean_text_content

def clean_extracted_text(text: str) -> str:
    """Cleans whitespace, normalizes Unicode, removes non-printable characters."""
    if not text:
        return ""
    return clean_text_content(str(text))
