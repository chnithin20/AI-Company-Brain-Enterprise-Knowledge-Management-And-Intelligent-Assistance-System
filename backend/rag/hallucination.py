import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from backend.config import settings
from backend.utils.logger import logger

class HallucinationMitigator:
    """
    Evaluates similarity threshold, confidence score, and enforces
    anti-hallucination rules prior to LLM response generation.
    """
    def evaluate_retrieval(
        self,
        chunks: List[Dict[str, Any]],
        threshold: Optional[float] = None
    ) -> Tuple[bool, float]:
        """
        # FIX: Make threshold configurable per query or evaluate call, defaulting to settings.MIN_SIMILARITY_THRESHOLD
        """
        active_threshold = threshold if threshold is not None else settings.MIN_SIMILARITY_THRESHOLD

        if not chunks:
            return False, 0.0

        # Extract top chunk score
        top_score = chunks[0].get("score", 0.0)

        # Calculate mean score of top chunks for overall confidence score
        scores = [c.get("score", 0.0) for c in chunks]
        mean_score = float(np.mean(scores)) if scores else 0.0

        # Normalization logic:
        # If top_score comes from cross-encoder logits (can be negative or > 1), pass through sigmoid
        if top_score > 1.0 or top_score < 0.0:
            confidence = float(1.0 / (1.0 + np.exp(-top_score)))  # sigmoid
        else:
            confidence = min(max(top_score, 0.0), 1.0)

        confidence_pct = round(confidence * 100, 1)
        is_relevant = confidence >= active_threshold

        logger.info(
            f"Hallucination Filter: Top Score={top_score:.4f}, Confidence={confidence_pct}%, "
            f"Threshold={active_threshold}, Relevant={is_relevant}"
        )

        return is_relevant, confidence_pct

hallucination_mitigator = HallucinationMitigator()
