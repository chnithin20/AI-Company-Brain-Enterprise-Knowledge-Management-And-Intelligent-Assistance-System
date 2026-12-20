import os
import json
import datetime
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.config import settings
from backend.utils.logger import logger
from backend.retrieval.faiss_manager import faiss_manager
from backend.retrieval.bm25_retriever import bm25_retriever

class IndexBuilder:
    """
    Builds and persists FAISS dense vector store and BM25 sparse keyword store
    from loaded dataset chunks. Persists chunk records to MongoDB chunks collection.
    Generates ingestion_report.json into evaluation/.
    """
    def __init__(self, report_dir: Optional[Path] = None):
        self.report_dir = report_dir or (settings.DATASET_DIR / "evaluation")
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def build_indexes(self, chunks: List[Dict[str, Any]], reset: bool = False) -> Dict[str, Any]:
        logger.info(f"Building indexes for {len(chunks)} chunks (reset={reset})...")
        errors: List[str] = []
        indexed_chunks = 0
        skipped_chunks = 0

        if reset:
            logger.info("Reset flag enabled. Rebuilding empty FAISS and BM25 indexes.")
            faiss_manager.create_index()
            bm25_retriever.build_bm25([])

        if not chunks:
            logger.warning("No chunks provided to index_builder.")
            report = {
                "total_chunks": 0,
                "indexed_chunks": 0,
                "skipped_chunks": 0,
                "errors": ["No chunks provided."],
                "timestamp": datetime.datetime.utcnow().isoformat()
            }
            self.save_report(report)
            return report

        prepared_chunks: List[Dict[str, Any]] = []
        for c in chunks:
            text = c.get("text") or c.get("content") or ""
            if not text.strip():
                skipped_chunks += 1
                continue

            metadata = c.get("metadata", {})
            prepared_chunk = {
                "chunk_id": c.get("chunk_id") or metadata.get("chunk_id", ""),
                "content": text,
                "filename": c.get("filename") or metadata.get("filename") or c.get("source", "Document"),
                "department": c.get("department") or metadata.get("department", "General"),
                "page_number": c.get("page_number") or metadata.get("page_number", 1),
                "document_type": c.get("doc_type") or metadata.get("document_type", "DOC"),
                "metadata": metadata
            }
            prepared_chunks.append(prepared_chunk)

        # Batch indexing in chunks
        batch_size = 256
        for i in range(0, len(prepared_chunks), batch_size):
            batch = prepared_chunks[i : i + batch_size]
            try:
                faiss_manager.add_documents(batch)
                bm25_retriever.add_documents(batch)
                indexed_chunks += len(batch)
                logger.info(f"Indexed batch {i // batch_size + 1}/{(len(prepared_chunks) + batch_size - 1) // batch_size} ({len(batch)} chunks)")
            except Exception as e:
                err_msg = f"Failed to index batch at index {i}: {e}"
                logger.error(err_msg, exc_info=True)
                errors.append(err_msg)
                skipped_chunks += len(batch)

        # Persist chunk records to MongoDB chunks collection if DB is available
        self._persist_chunks_to_mongodb(prepared_chunks)

        report = {
            "total_chunks": len(chunks),
            "indexed_chunks": indexed_chunks,
            "skipped_chunks": skipped_chunks,
            "errors": errors,
            "timestamp": datetime.datetime.utcnow().isoformat()
        }

        self.save_report(report)
        logger.info(f"Index build complete! Indexed: {indexed_chunks}, Skipped: {skipped_chunks}, Errors: {len(errors)}")
        return report

    def _persist_chunks_to_mongodb(self, prepared_chunks: List[Dict[str, Any]]):
        """Asynchronously writes chunk documents into MongoDB chunks collection."""
        try:
            from backend.models import DocumentChunk
            from backend.database import get_database, init_db

            async def _async_insert():
                db = get_database()
                if db is None:
                    try:
                        await init_db()
                    except Exception:
                        return

                db_chunks = []
                for p in prepared_chunks:
                    c = DocumentChunk(
                        chunk_id=p["chunk_id"],
                        content=p["content"],
                        page_number=p.get("page_number", 1),
                        source_file=p.get("filename"),
                        metadata_json=p.get("metadata", {})
                    )
                    db_chunks.append(c)

                # Insert in slices
                for k in range(0, len(db_chunks), 200):
                    slice_chunks = db_chunks[k : k + 200]
                    try:
                        await DocumentChunk.insert_many(slice_chunks)
                    except Exception:
                        pass

            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(_async_insert())
                else:
                    loop.run_until_complete(_async_insert())
            except Exception:
                asyncio.run(_async_insert())

        except Exception as e:
            logger.debug(f"MongoDB chunk persistence bypassed or skipped: {e}")

    def save_report(self, report: Dict[str, Any]) -> str:
        report_path = self.report_dir / "ingestion_report.json"
        try:
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            logger.info(f"Saved ingestion report to: {report_path}")
        except Exception as e:
            logger.error(f"Failed to save ingestion report: {e}")
        return str(report_path)

index_builder = IndexBuilder()
