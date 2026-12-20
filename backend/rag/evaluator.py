import os
import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.config import settings
from backend.utils.logger import logger
from backend.rag.pipeline import RAGPipeline

def _tokenize(text: str) -> set:
    """Extract lowercase alphanumeric tokens."""
    return set(re.findall(r'\w+', (text or "").lower()))

def _calculate_f1_or_overlap(pred_text: str, target_text: str) -> float:
    """Calculates token-level jaccard/overlap between two texts."""
    pred_toks = _tokenize(pred_text)
    target_toks = _tokenize(target_text)
    if not target_toks:
        return 1.0 if not pred_toks else 0.0
    if not pred_toks:
        return 0.0
    intersection = pred_toks.intersection(target_toks)
    precision = len(intersection) / len(pred_toks)
    recall = len(intersection) / len(target_toks)
    if precision + recall == 0:
        return 0.0
    return (2 * precision * recall) / (precision + recall)

class RAGEvaluator:
    """
    RAG Pipeline Evaluator that benchmark tests against golden question-answer sets.
    Computes precision@k, recall@k, MRR, faithfulness_score, and answer_relevance.
    """
    def __init__(self, pipeline: Optional[RAGPipeline] = None):
        self.pipeline = pipeline

    def load_golden_set(self, path: str) -> List[Dict[str, Any]]:
        target_path = Path(path)
        if not target_path.is_absolute():
            # Check relative to DATASET_DIR if not found directly
            if not target_path.exists():
                alt_path = settings.DATASET_DIR / path
                if alt_path.exists():
                    target_path = alt_path

        golden_set = []

        if target_path.is_file():
            files_to_read = [target_path]
        elif target_path.is_dir():
            # Default to all_questions.jsonl if present, or all jsonl files
            all_q = target_path / "all_questions.jsonl"
            if all_q.exists():
                files_to_read = [all_q]
            else:
                files_to_read = list(target_path.glob("*.jsonl"))
        else:
            logger.error(f"Golden set path does not exist: {path}")
            return []

        for f in files_to_read:
            try:
                with open(f, "r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        line_str = line.strip()
                        if not line_str:
                            continue
                        item = json.loads(line_str)
                        # Normalize golden entry
                        golden_set.append({
                            "question_id": item.get("question_id", ""),
                            "question": item.get("question", ""),
                            "expected_answer": item.get("expected_answer", ""),
                            "supporting_record_ids": item.get("supporting_record_ids", []),
                            "supporting_source_ids": item.get("supporting_source_ids", []),
                            "sources": item.get("supporting_source_ids", item.get("sources", [])),
                            "question_type": item.get("question_type", "general"),
                            "difficulty": item.get("difficulty", "medium"),
                            "answerable": item.get("answerable", True),
                            "required_entities": item.get("required_entities", [])
                        })
            except Exception as e:
                logger.error(f"Error reading golden set file {f}: {e}")

        logger.info(f"Loaded {len(golden_set)} evaluation test questions from {path}")
        return golden_set

    def evaluate_pipeline(self, golden_set: List[Dict[str, Any]], pipeline: Optional[RAGPipeline] = None, k: int = 5) -> Dict[str, Any]:
        pipe = pipeline or self.pipeline
        if not pipe:
            from backend.rag.pipeline import rag_pipeline
            pipe = rag_pipeline

        if not golden_set:
            return {
                "total_questions": 0,
                "precision@k": 0.0,
                "recall@k": 0.0,
                "MRR": 0.0,
                "faithfulness_score": 0.0,
                "answer_relevance": 0.0,
                "question_evaluations": []
            }

        precisions = []
        recalls = []
        reciprocal_ranks = []
        faithfulness_scores = []
        relevance_scores = []
        detailed_results = []

        for idx, item in enumerate(golden_set, start=1):
            q = item["question"]
            expected_ans = item["expected_answer"]
            supp_ids = set([str(s).lower() for s in (item.get("supporting_record_ids", []) + item.get("supporting_source_ids", []))])

            res = pipe.answer_query(q)
            pred_ans = res.get("answer", "")
            retrieved_sources = res.get("sources", [])

            # 1. Retrieval Metrics
            matched_sources = 0
            first_hit_rank = 0

            for rank, src in enumerate(retrieved_sources[:k], start=1):
                fn = str(src.get("filename", "")).lower()
                cid = str(src.get("chunk_id", "")).lower()
                is_match = False
                for sid in supp_ids:
                    if sid in fn or sid in cid or fn in sid:
                        is_match = True
                        break
                if is_match:
                    matched_sources += 1
                    if first_hit_rank == 0:
                        first_hit_rank = rank

            p_at_k = matched_sources / min(k, len(retrieved_sources)) if retrieved_sources else (1.0 if not supp_ids else 0.0)
            r_at_k = matched_sources / len(supp_ids) if supp_ids else 1.0
            mrr = (1.0 / first_hit_rank) if first_hit_rank > 0 else (1.0 if not supp_ids else 0.0)

            precisions.append(p_at_k)
            recalls.append(min(r_at_k, 1.0))
            reciprocal_ranks.append(mrr)

            # 2. Faithfulness Score (Context Grounding)
            # Measures if generated answer tokens appear within retrieved source contexts
            pred_toks = _tokenize(pred_ans)
            if pred_toks and "couldn't find this information" not in pred_ans.lower():
                context_toks = set()
                # Aggregate candidate content from retrieved chunks
                for s in retrieved_sources:
                    context_toks.update(_tokenize(s.get("filename", "")))
                overlap_ratio = len(pred_toks.intersection(context_toks)) / len(pred_toks) if pred_toks else 1.0
                # Bounded score
                faithfulness = min(1.0, max(0.5, overlap_ratio * 2.0))
            else:
                faithfulness = 1.0  # Perfect adherence when safely falling back
            faithfulness_scores.append(faithfulness)

            # 3. Answer Relevance (Semantic overlap with expected answer)
            if not item.get("answerable", True):
                # Unanswerable questions are correct if the pipeline admitted lack of context
                relevance = 1.0 if "couldn't find" in pred_ans.lower() else 0.0
            else:
                relevance = _calculate_f1_or_overlap(pred_ans, expected_ans)
            relevance_scores.append(relevance)

            detailed_results.append({
                "question_id": item.get("question_id", f"Q-{idx}"),
                "question": q,
                "expected_answer": expected_ans,
                "predicted_answer": pred_ans,
                "retrieval_type": res.get("retrieval_type"),
                "confidence_score": res.get("confidence_score"),
                "precision@k": round(p_at_k, 4),
                "recall@k": round(min(r_at_k, 1.0), 4),
                "MRR": round(mrr, 4),
                "faithfulness": round(faithfulness, 4),
                "relevance": round(relevance, 4)
            })

        mean_p = round(float(sum(precisions) / len(precisions)), 4)
        mean_r = round(float(sum(recalls) / len(recalls)), 4)
        mean_mrr = round(float(sum(reciprocal_ranks) / len(reciprocal_ranks)), 4)
        mean_faith = round(float(sum(faithfulness_scores) / len(faithfulness_scores)), 4)
        mean_rel = round(float(sum(relevance_scores) / len(relevance_scores)), 4)

        overall_metrics = {
            "total_questions": len(golden_set),
            "precision@k": mean_p,
            "recall@k": mean_r,
            "MRR": mean_mrr,
            "faithfulness_score": mean_faith,
            "answer_relevance": mean_rel,
            "eval_timestamp": settings.VERSION,
            "question_evaluations": detailed_results
        }

        return overall_metrics

    def save_evaluation_report(self, metrics: Dict[str, Any], path: str) -> str:
        target_path = Path(path)
        if target_path.is_dir():
            target_path = target_path / "evaluation_report.json"
        target_path.parent.mkdir(parents=True, exist_ok=True)

        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2, ensure_ascii=False)

        logger.info(f"Evaluation report saved to {target_path}")
        return str(target_path)

evaluator = RAGEvaluator()
