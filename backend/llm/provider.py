"""
Local-only LLM Provider — No API keys required.

Priority chain:
  1. Local Ollama   (if running: ollama pull llama3.1:8b or mistral:7b)
  2. Local Flan-T5  (via HuggingFace Transformers, runs on CPU, ~250MB download once)
  3. Extractive synthesis fallback (always works, no model needed)
"""

import json
import requests
import re
from typing import Generator, Optional
from backend.config import settings
from backend.utils.logger import logger

# ── Lazy-loaded local transformer model ───────────────────────────────────────
_local_pipeline = None


def _get_local_pipeline():
    """
    Lazy-loads local seq2seq generation model (e.g. google/flan-t5-base).
    Runs on CPU, zero API keys required. Checks local cache first to prevent blocking.
    """
    global _local_pipeline
    if _local_pipeline is not None:
        return _local_pipeline

    try:
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        model_name = settings.LOCAL_LLM_MODEL
        if not model_name:
            return None

        # Only load if cached locally on disk — never block active API requests on a 1GB download
        try:
            tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
            model = AutoModelForSeq2SeqLM.from_pretrained(model_name, local_files_only=True)
            _local_pipeline = (tokenizer, model)
            logger.info(f"[OK] Local model '{model_name}' loaded from cache (running on CPU).")
            return _local_pipeline
        except Exception:
            logger.info(f"Local transformer '{model_name}' not cached locally. Falling back to extractive synthesis.")
            return None
    except Exception as e:
        logger.warning(f"Could not load local transformer model: {e}")
        return None


# ── Main provider ──────────────────────────────────────────────────────────────

class LLMProvider:
    """
    Fully local LLM provider — zero API keys needed.

    1. Ollama  : best quality, needs `ollama` running locally
    2. Flan-T5 : good extractive QA, runs on CPU via transformers
    3. Extractive synthesis : always-available intelligent fallback
    """

    def __init__(self):
        self.ollama_url = f"{settings.OLLAMA_BASE_URL}/api/generate"
        self.ollama_model = settings.OLLAMA_MODEL

    # ── Public API ─────────────────────────────────────────────────────────────

    def generate_response(self, prompt: str) -> str:
        # 1. Try local Ollama first (best quality)
        response = self._try_ollama(prompt)
        if response:
            logger.info("Answer generated via local Ollama.")
            return response

        # 2. Try local Flan-T5 transformer (CPU, no API key)
        response = self._try_local_transformer(prompt)
        if response:
            logger.info("Answer generated via local Flan-T5-Base.")
            return response

        # 3. Intelligent extractive synthesis (always available)
        logger.info("Using extractive synthesis fallback.")
        return self._extractive_synthesis(prompt)

    def generate_stream(self, prompt: str) -> Generator[str, None, None]:
        """Stream tokens; simulates streaming for non-streaming backends."""
        # Try Ollama streaming
        try:
            payload = {
                "model": self.ollama_model,
                "prompt": prompt,
                "stream": True,
                "options": {"temperature": 0.1, "num_predict": 350}
            }
            res = requests.post(self.ollama_url, json=payload, stream=True, timeout=(5.0, 120))
            if res.status_code == 200:
                for line in res.iter_lines():
                    if line:
                        chunk = json.loads(line.decode("utf-8"))
                        token = chunk.get("response", "")
                        if token:
                            yield token
                return
        except Exception:
            pass

        # Simulate streaming word-by-word from full response
        full_text = self.generate_response(prompt)
        for i, word in enumerate(full_text.split(" ")):
            yield word + (" " if i < len(full_text.split(" ")) - 1 else "")

    # ── Provider implementations ───────────────────────────────────────────────

    def _try_ollama(self, prompt: str) -> str:
        """Calls locally running Ollama — no internet needed after model pull."""
        try:
            payload = {
                "model": self.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 350,
                    "stop": ["</s>", "Human:", "User:"]
                }
            }
            res = requests.post(self.ollama_url, json=payload, timeout=(5.0, 180))
            if res.status_code == 200:
                answer = res.json().get("response", "").strip()
                if answer:
                    return answer
            elif res.status_code == 404:
                logger.info(f"Ollama running but model '{self.ollama_model}' not found. Run 'ollama pull {self.ollama_model}'. Falling back to local model/synthesis.")
        except Exception as e:
            logger.warning(f"Ollama query failed or timed out: {e}")
        return ""

    def _try_local_transformer(self, prompt: str) -> str:
        """
        Runs local seq2seq model (e.g. google/flan-t5-base) locally on CPU.
        Converts the full RAG prompt into a shorter instruction for seq2seq architecture.
        """
        pipe = _get_local_pipeline()
        if pipe is None:
            return ""

        try:
            tokenizer, model = pipe
            # Extract context and question from the structured prompt
            context, question = _split_prompt(prompt)

            if not context or not question:
                return ""

            # Flan-T5 instruction format
            t5_prompt = (
                f"Answer the following question based only on the provided context. "
                f"If the answer is not in the context, say 'I could not find this information'.\n\n"
                f"Context:\n{context[:2000]}\n\n"
                f"Question: {question}\n\n"
                f"Answer:"
            )

            inputs = tokenizer(t5_prompt, return_tensors="pt", truncation=True, max_length=1024)
            outputs = model.generate(**inputs, max_new_tokens=512)
            answer = tokenizer.decode(outputs[0], skip_special_tokens=True).strip()

            if answer and len(answer) > 10:
                return answer
        except Exception as e:
            logger.warning(f"Local transformer inference failed: {e}")

        return ""

    def _extractive_synthesis(self, prompt: str) -> str:
        """
        Intelligent extractive synthesis — works without any model.
        Parses retrieved email chunks and constructs a structured answer
        directly from the context. Never hallucinates.
        """
        if not prompt:
            return "I couldn't find this information in the enterprise knowledge base."

        # Check for empty context signals
        empty_signals = [
            "No relevant documents found",
            "CONTEXT:\n\n\n",
            "CONTEXT:\n\n---",
        ]
        if any(s in prompt for s in empty_signals):
            return "I couldn't find this information in the enterprise knowledge base."

        context, question = _split_prompt(prompt)

        if not context or not context.strip():
            return "I couldn't find this information in the enterprise knowledge base."

        # Parse individual email chunks from context blocks
        email_blocks = _parse_context_blocks(context)

        if not email_blocks:
            return "I couldn't find this information in the enterprise knowledge base."

        # Build a structured answer from the extracted email data
        answer_lines = [
            f"Based on the retrieved emails from the knowledge base, here is what was found:\n"
        ]

        q_lower = question.lower() if question else ""

        for i, block in enumerate(email_blocks[:5], start=1):
            sender = block.get("from", "")
            subject = block.get("subject", "")
            date = block.get("date", "")
            body = block.get("body", "")
            email_file = block.get("email_file", "")

            # Build email summary line
            entry = []
            if sender or subject:
                header = f"**Email {i}**"
                if subject:
                    header += f': Subject — "{subject}"'
                if sender:
                    header += f" (from {_clean_email(sender)})"
                if date:
                    header += f" on {_parse_date(date)}"
                entry.append(header)
            else:
                entry.append(f"**Document {i}**")

            # Include most relevant body sentences
            if body:
                relevant = _extract_relevant_sentences(body, question, max_sentences=3)
                if relevant:
                    entry.append(f"  > {relevant}")

            answer_lines.append("\n".join(entry))

        # Add a note if we have keyword-relevant content
        answer = "\n\n".join(answer_lines)

        if not any(block.get("body") or block.get("subject") for block in email_blocks):
            return "I couldn't find specific information about that in the enterprise email database."

        return answer


# ── Utility helpers ────────────────────────────────────────────────────────────

def _split_prompt(prompt: str):
    """Extracts context block and question from the structured RAG prompt."""
    context = ""
    question = ""

    if "CONTEXT (Retrieved Email Excerpts):" in prompt:
        parts = prompt.split("CONTEXT (Retrieved Email Excerpts):")
        if len(parts) > 1:
            rest = parts[1]
            if "QUESTION:" in rest:
                context = rest.split("QUESTION:")[0].strip()
                question = rest.split("QUESTION:")[1].split("INSTRUCTIONS:")[0].strip()
            else:
                context = rest.strip()
    elif "CONTEXT:" in prompt:
        parts = prompt.split("CONTEXT:")
        if len(parts) > 1:
            rest = parts[1]
            if "QUESTION:" in rest:
                context = rest.split("QUESTION:")[0].strip()
                question = rest.split("QUESTION:")[1].split("INSTRUCTIONS:")[0].strip()
            else:
                context = rest.strip()

    return context, question


def _parse_context_blocks(context: str) -> list:
    """Parses email blocks from formatted context string."""
    blocks = []
    # Split by chunk/email separators
    raw_blocks = re.split(r"--- (?:Email|Document|Chunk) \[\d+\] ---", context)

    for raw in raw_blocks:
        if not raw.strip():
            continue

        block = {}
        lines = raw.strip().split("\n")

        body_lines = []
        in_body = False

        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                if in_body:
                    body_lines.append("")
                continue

            low = line_stripped.lower()

            if low.startswith("from:"):
                block["from"] = line_stripped[5:].strip()
            elif low.startswith("to:"):
                block["to"] = line_stripped[3:].strip()
            elif low.startswith("subject:"):
                block["subject"] = line_stripped[8:].strip()
            elif low.startswith("date:"):
                block["date"] = line_stripped[5:].strip()
            elif low.startswith("email file:"):
                block["email_file"] = line_stripped[11:].strip()
            elif low.startswith("body:") or low.startswith("content:"):
                in_body = True
            elif in_body:
                body_lines.append(line_stripped)
            elif low.startswith("file:") or low.startswith("document:") or low.startswith("dept"):
                pass  # skip metadata header lines

        block["body"] = " ".join(body_lines).strip()
        if block:
            blocks.append(block)

    return blocks


def _extract_relevant_sentences(text: str, question: str, max_sentences: int = 3) -> str:
    """
    Extracts the most relevant sentences from body text given the question.
    Uses simple keyword overlap scoring — no model needed.
    """
    if not text or not question:
        return text[:300] if text else ""

    # Tokenize question into keywords (ignore stopwords)
    stopwords = {
        "the", "a", "an", "is", "it", "in", "on", "at", "to", "for",
        "of", "and", "or", "are", "was", "were", "be", "been", "being",
        "have", "has", "had", "do", "does", "did", "will", "would", "can",
        "could", "should", "may", "might", "what", "how", "why", "when",
        "where", "who", "which", "that", "this", "these", "those", "about",
        "from", "with", "by", "find", "show", "tell", "me", "i", "my",
        "emails", "email"
    }
    q_words = set(w.lower() for w in re.split(r'\W+', question) if w.lower() not in stopwords and len(w) > 2)

    sentences = re.split(r'(?<=[.!?])\s+', text)
    if not sentences:
        return text[:300]

    scored = []
    for sent in sentences:
        if len(sent.strip()) < 10:
            continue
        s_words = set(w.lower() for w in re.split(r'\W+', sent))
        score = len(q_words & s_words)
        scored.append((score, sent.strip()))

    scored.sort(key=lambda x: -x[0])
    top_sentences = [s for _, s in scored[:max_sentences]]

    return " ".join(top_sentences)[:400] if top_sentences else text[:300]


def _clean_email(addr: str) -> str:
    """Extracts clean email or name from email address string."""
    addr = addr.strip()
    # Handle "Name <email@domain>" format
    match = re.match(r'^([^<]+)<', addr)
    if match:
        return match.group(1).strip()
    # Just return trimmed address
    return addr.split(",")[0].strip()[:50]


def _parse_date(date_str: str) -> str:
    """Formats date string for readability."""
    if not date_str:
        return ""
    # Try to extract just the date part (Mon, 14 May 2001)
    match = re.search(r'\d{1,2}\s+\w+\s+\d{4}', date_str)
    if match:
        return match.group(0)
    return date_str[:30]


llm_provider = LLMProvider()
