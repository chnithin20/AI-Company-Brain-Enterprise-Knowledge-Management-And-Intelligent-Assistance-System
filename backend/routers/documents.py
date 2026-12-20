import os
import shutil
from typing import Optional, List, Union
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from beanie import PydanticObjectId

from backend.config import settings
from backend.database import get_database
from backend.models import User, DocumentItem, DocumentChunk, AuditLog
from backend.auth import get_current_user, allow_manager_or_admin, allow_any
from backend.utils.helpers import compute_file_hash
from backend.utils.logger import logger

from backend.ingestion.parser import parse_document
from backend.ingestion.cleaner import clean_extracted_text
from backend.ingestion.chunker import chunk_pages
from backend.ingestion.metadata_gen import generate_chunk_metadata

from backend.retrieval.faiss_manager import faiss_manager
from backend.retrieval.bm25_retriever import bm25_retriever

router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    department: str = Form("General"),
    db=Depends(get_database),
    current_user: User = Depends(allow_manager_or_admin)
):
    """
    Ingests document into FAISS vector database, BM25 index, and MongoDB.
    Admin can upload to any dept. Manager can upload only to their department.
    """
    if current_user.role == "Manager" and current_user.department != "General":
        department = current_user.department

    filename = file.filename
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".pdf", ".docx", ".txt", ".csv"]:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: .pdf, .docx, .txt, .csv"
        )

    content_bytes = await file.read()
    file_hash = compute_file_hash(content_bytes)

    # Check for duplicate
    existing_doc = await DocumentItem.find_one(
        DocumentItem.file_hash == file_hash,
        DocumentItem.is_active == True
    )
    if existing_doc:
        raise HTTPException(
            status_code=400,
            detail=f"Document '{filename}' with matching contents has already been uploaded."
        )

    # Save physical file to uploads directory
    file_save_path = settings.UPLOADS_DIR / f"{file_hash[:16]}_{filename}"
    with open(file_save_path, "wb") as f:
        f.write(content_bytes)

    try:
        # Pipeline 1: Parse Text
        raw_pages = parse_document(content_bytes, filename)
        if not raw_pages:
            raise HTTPException(status_code=400, detail="Could not extract readable text from document.")

        # Pipeline 2: Clean Text
        for page in raw_pages:
            page["text"] = clean_extracted_text(page["text"])

        # Pipeline 3: Chunk Text
        chunk_data = chunk_pages(
            raw_pages,
            chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
            overlap_tokens=settings.CHUNK_OVERLAP_TOKENS
        )

        if not chunk_data:
            raise HTTPException(status_code=400, detail="Document text resulted in empty chunks.")

        # Save DB Document Record to MongoDB
        doc_record = DocumentItem(
            filename=filename,
            file_path=str(file_save_path),
            file_hash=file_hash,
            file_type=ext.replace(".", "").upper(),
            department=department,
            uploaded_by_id=str(current_user.id),
            owner_id=str(current_user.id),
            total_chunks=len(chunk_data)
        )
        await doc_record.insert()

        # Prepare Chunks & Metadata
        prepared_chunks = []
        db_chunk_objects = []

        for item in chunk_data:
            meta = generate_chunk_metadata(
                filename=filename,
                department=department,
                uploaded_by=current_user.full_name,
                chunk_id=item["chunk_id"],
                page_number=item["page_number"],
                chunk_index=item["chunk_index"],
                total_chunks=len(chunk_data),
                word_count=item["token_count"],
                doc_type=ext.replace(".", "").upper()
            )
            meta["document_id"] = str(doc_record.id)
            meta["content"] = item["content"]

            prepared_chunks.append(meta)

            db_chunk = DocumentChunk(
                chunk_id=item["chunk_id"],
                document_id=str(doc_record.id),
                content=item["content"],
                page_number=item["page_number"],
                chunk_index=item["chunk_index"],
                token_count=item["token_count"],
                source_file=filename,
                metadata_json=meta
            )
            db_chunk_objects.append(db_chunk)

        # Batch insert chunks into MongoDB chunks collection
        if db_chunk_objects:
            await DocumentChunk.insert_many(db_chunk_objects)

        # Pipeline 4: Embed & Index into FAISS + BM25
        faiss_manager.add_documents(prepared_chunks)
        bm25_retriever.add_documents(prepared_chunks)

        # Audit Log
        log = AuditLog(
            user_id=str(current_user.id),
            action="DOCUMENT_UPLOAD",
            details=f"Uploaded {filename} ({len(prepared_chunks)} chunks) into {department} department."
        )
        await log.insert()

        return {
            "message": f"Document '{filename}' successfully ingested!",
            "document_id": str(doc_record.id),
            "filename": filename,
            "department": department,
            "total_chunks": len(prepared_chunks)
        }

    except Exception as e:
        logger.error(f"Error during document processing: {str(e)}", exc_info=True)
        if file_save_path.exists():
            os.remove(file_save_path)
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")

@router.get("/list")
async def list_documents(
    department: Optional[str] = None,
    file_type: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db=Depends(get_database),
    current_user: User = Depends(allow_any)
):
    query_filters = {"is_active": True}

    # Department RBAC filtering
    if current_user.role in ["Manager", "Employee"]:
        allowed_depts = [current_user.department, "General"]
        if department and department != "All":
            if department in allowed_depts:
                query_filters["department"] = department
            else:
                query_filters["department"] = {"$in": allowed_depts}
        else:
            query_filters["department"] = {"$in": allowed_depts}
    else:
        if department and department != "All":
            query_filters["department"] = department

    if file_type and file_type != "All":
        query_filters["file_type"] = file_type.upper()

    if search:
        query_filters["filename"] = {"$regex": search, "$options": "i"}

    find_query = DocumentItem.find(query_filters)
    total = await find_query.count()
    docs = await find_query.sort("-upload_time").skip((page - 1) * limit).limit(limit).to_list()

    result_docs = []
    for doc in docs:
        uploader_name = "Unknown"
        if doc.uploaded_by_id:
            try:
                uploader = await User.get(PydanticObjectId(doc.uploaded_by_id))
                if uploader:
                    uploader_name = uploader.full_name
            except Exception:
                pass

        result_docs.append({
            "id": str(doc.id),
            "filename": doc.filename,
            "file_type": doc.file_type,
            "department": doc.department,
            "uploaded_by": uploader_name,
            "upload_time": doc.upload_time.isoformat(),
            "total_chunks": doc.total_chunks
        })

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "documents": result_docs
    }

@router.delete("/delete/{doc_id}")
async def delete_document(
    doc_id: str,
    db=Depends(get_database),
    current_user: User = Depends(allow_manager_or_admin)
):
    doc = None
    try:
        doc = await DocumentItem.get(PydanticObjectId(doc_id))
    except Exception:
        pass

    if not doc or not doc.is_active:
        raise HTTPException(status_code=404, detail="Document not found.")

    if current_user.role == "Manager" and doc.department != current_user.department:
        raise HTTPException(status_code=403, detail="Managers can only delete documents belonging to their department.")

    # Remove from FAISS & BM25
    faiss_manager.delete_document(doc_id)
    bm25_retriever.delete_document(doc_id)

    # Remove physical file if exists
    if os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except Exception:
            pass

    # Soft delete in database
    doc.is_active = False
    await doc.save()

    # Cascade soft-delete or remove chunks
    await DocumentChunk.find(DocumentChunk.document_id == str(doc.id)).delete()

    log = AuditLog(
        user_id=str(current_user.id),
        action="DOCUMENT_DELETE",
        details=f"Deleted document '{doc.filename}' (ID: {doc_id})"
    )
    await log.insert()

    return {"message": f"Document '{doc.filename}' deleted successfully."}
