"""
Email Ingestion Script — AI Company Brain
==========================================
Ingests emails.csv from backend/dataset/ into FAISS + BM25 indexes.
Resets old seed data and builds indexes fresh from the real email dataset.

Usage:
    python -m backend.ingestion.ingest_emails [--rows 5000] [--reset]
"""

import sys
import argparse
import time
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.config import settings
from backend.utils.logger import logger
from backend.ingestion.dataset_loader import DatasetLoader
from backend.ingestion.index_builder import IndexBuilder


def ingest_emails(max_rows: int = 5000, reset: bool = True):
    start_time = time.time()
    dataset_dir = settings.DATASET_DIR
    email_csv = dataset_dir / "emails.csv"

    print("=" * 70)
    print("  AI Company Brain — Email Dataset Ingestion Pipeline")
    print("=" * 70)
    print(f"  Dataset:    {email_csv}")
    print(f"  Max Rows:   {max_rows:,}")
    print(f"  Reset:      {reset}")
    print("=" * 70)

    if not email_csv.exists():
        print(f"[ERROR] emails.csv not found at: {email_csv}")
        sys.exit(1)

    file_size_mb = email_csv.stat().st_size / (1024 * 1024)
    print(f"\n  File size: {file_size_mb:.1f} MB")
    print(f"  Loading first {max_rows:,} rows (of ~500K total)...")

    loader = DatasetLoader(str(dataset_dir))
    chunks = loader.load_all(max_csv_rows=max_rows)

    # Summarize by doc_type and department
    source_counts = defaultdict(int)
    dept_counts = defaultdict(int)
    doc_type_counts = defaultdict(int)
    for c in chunks:
        source_counts[c.get("source", "Unknown")] += 1
        dept_counts[c.get("department", "General")] += 1
        doc_type_counts[c.get("doc_type", "DOC")] += 1

    print(f"\n  Loaded {len(chunks):,} chunks total")
    print("\n  Doc Types:")
    for dt, cnt in sorted(doc_type_counts.items()):
        print(f"    {dt:<10} : {cnt:>6,} chunks")

    print("\n  Departments:")
    for dept, cnt in sorted(dept_counts.items()):
        print(f"    {dept:<15} : {cnt:>6,} chunks")

    # Build indexes (reset first to clear old seed data)
    print(f"\n  Building FAISS + BM25 indexes (reset={reset})...")
    builder = IndexBuilder()
    report = builder.build_indexes(chunks, reset=reset)

    elapsed = round(time.time() - start_time, 1)

    print("\n" + "=" * 70)
    print("  Ingestion Complete!")
    print("=" * 70)
    print(f"  Total Chunks:   {report['total_chunks']:,}")
    print(f"  Indexed Chunks: {report['indexed_chunks']:,}")
    print(f"  Skipped Chunks: {report['skipped_chunks']:,}")
    print(f"  Errors:         {len(report['errors'])}")
    print(f"  Time Elapsed:   {elapsed}s")
    print("=" * 70)

    if report['errors']:
        print("\n  Errors encountered:")
        for e in report['errors'][:5]:
            print(f"    - {e}")

    print(f"\n  [OK] FAISS index now has {report['indexed_chunks']:,} email chunks indexed!")
    print("  [OK] BM25 sparse index updated.")
    print("  [OK] Ready for RAG queries via the chat interface.\n")


def main():
    parser = argparse.ArgumentParser(description="AI Company Brain — Email Dataset Ingestion")
    parser.add_argument("--rows", type=int, default=5000, help="Number of email rows to ingest (default: 5000)")
    parser.add_argument("--no-reset", action="store_true", help="Append to existing index instead of resetting")
    args = parser.parse_args()

    ingest_emails(max_rows=args.rows, reset=not args.no_reset)


if __name__ == "__main__":
    main()
