import sys
import argparse
from pathlib import Path

# Ensure root backend module is resolvable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.config import settings
from backend.rag.evaluator import evaluator
from backend.rag.pipeline import rag_pipeline

def main():
    parser = argparse.ArgumentParser(description="AI Company Brain — RAG Pipeline Evaluator CLI")
    parser.add_argument(
        "--golden",
        type=str,
        default="backend/dataset/evaluation/all_questions.jsonl",
        help="Path to golden set jsonl or evaluation folder"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="backend/dataset/evaluation/evaluation_report.json",
        help="Path where evaluation report json should be saved"
    )
    parser.add_argument(
        "-k",
        type=int,
        default=5,
        help="Top-k retrieval depth for Precision@k and Recall@k"
    )

    args = parser.parse_args()

    print("=" * 80)
    print("🎯 AI Company Brain — RAG Benchmark Evaluation")
    print(f"📖 Golden Dataset: {args.golden}")
    print(f"🎯 Retrieval Depth k: {args.k}")
    print("=" * 80)

    golden_questions = evaluator.load_golden_set(args.golden)
    if not golden_questions:
        print(f"❌ Error: No golden questions found at {args.golden}")
        sys.exit(1)

    print(f"Running pipeline evaluation across {len(golden_questions)} golden questions...\n")
    metrics = evaluator.evaluate_pipeline(golden_questions, pipeline=rag_pipeline, k=args.k)

    saved_path = evaluator.save_evaluation_report(metrics, args.output)

    print("\n" + "=" * 80)
    print("📈 EVALUATION METRICS REPORT")
    print("=" * 80)
    print(f"Total Questions Evaluated: {metrics['total_questions']}")
    print(f"Precision@{args.k}:              {metrics['precision@k']:.4f}")
    print(f"Recall@{args.k}:                 {metrics['recall@k']:.4f}")
    print(f"Mean Reciprocal Rank (MRR):  {metrics['MRR']:.4f}")
    print(f"Faithfulness Score:          {metrics['faithfulness_score']:.4f}")
    print(f"Answer Relevance Score:      {metrics['answer_relevance']:.4f}")
    print("-" * 80)
    print(f"Full Report Saved To: {saved_path}")
    print("=" * 80)

if __name__ == "__main__":
    main()
