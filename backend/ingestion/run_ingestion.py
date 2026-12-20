import sys
import argparse
from pathlib import Path
from collections import defaultdict

# Ensure root backend module is resolvable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.config import settings
from backend.utils.logger import logger
from backend.ingestion.dataset_loader import DatasetLoader
from backend.ingestion.index_builder import IndexBuilder

def run_ingestion(dataset_dir: str = None, reset: bool = False, max_csv_rows: int = 500):
    resolved_dir = dataset_dir or str(settings.DATASET_DIR)
    print("=" * 80)
    print(f"🚀 AI Company Brain — Dataset Ingestion Pipeline")
    print(f"📁 Dataset Directory: {resolved_dir}")
    print(f"🔄 Reset Indexes: {reset}")
    print("=" * 80)

    loader = DatasetLoader(resolved_dir)
    chunks = loader.load_all(max_csv_rows=max_csv_rows)

    # Summarize chunks per source file
    source_chunk_counts = defaultdict(int)
    for c in chunks:
        src = c.get("source", "Unknown")
        source_chunk_counts[src] += 1

    print("\n--- Summary of Discovered Dataset Files ---")
    print(f"{'Source File':<60} | {'Chunks':<8} | {'Status'}")
    print("-" * 80)
    for src, count in sorted(source_chunk_counts.items()):
        status_str = "Loaded" if count > 0 else "Empty"
        src_display = (src[:57] + "...") if len(src) > 60 else src
        print(f"{src_display:<60} | {count:<8} | {status_str}")
    print("-" * 80)
    print(f"Total Discovered Chunks: {len(chunks)}\n")

    builder = IndexBuilder()
    report = builder.build_indexes(chunks, reset=reset)

    print("\n" + "=" * 80)
    print("📊 Ingestion Completion Summary")
    print(f"Total Chunks:   {report['total_chunks']}")
    print(f"Indexed Chunks: {report['indexed_chunks']}")
    print(f"Skipped Chunks: {report['skipped_chunks']}")
    print(f"Errors:         {len(report['errors'])}")
    print(f"Timestamp:      {report['timestamp']}")
    print(f"Report Path:    {builder.report_dir / 'ingestion_report.json'}")
    print("=" * 80)

def main():
    parser = argparse.ArgumentParser(description="AI Company Brain — Dataset Ingestion CLI")
    parser.add_argument("--dataset-dir", type=str, default=None, help="Path to raw dataset folder")
    parser.add_argument("--reset", action="store_true", help="Wipe and rebuild indexes from scratch")
    parser.add_argument("--max-csv-rows", type=int, default=500, help="Row sample limit for large CSVs")
    args = parser.parse_args()

    run_ingestion(dataset_dir=args.dataset_dir, reset=args.reset, max_csv_rows=args.max_csv_rows)

if __name__ == "__main__":
    main()
