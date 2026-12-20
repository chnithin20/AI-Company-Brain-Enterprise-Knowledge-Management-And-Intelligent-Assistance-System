import os
import sys
import asyncio
from pathlib import Path

# Ensure root backend module is resolvable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import settings
from backend.database import init_db
from backend.models import User, Department, DocumentItem, DocumentChunk, AuditLog
from backend.auth import get_password_hash
from backend.utils.logger import logger
from backend.ingestion.cleaner import clean_extracted_text
from backend.ingestion.chunker import chunk_pages
from backend.ingestion.metadata_gen import generate_chunk_metadata
from backend.retrieval.faiss_manager import faiss_manager
from backend.retrieval.bm25_retriever import bm25_retriever
from backend.utils.helpers import compute_file_hash

SAMPLE_DATASET = {
    "HR/Employee_Handbook.txt": (
        "HR",
        """AI COMPANY ENTERPRISE EMPLOYEE HANDBOOK 2024
Section 1: Work Schedule and Remote Work Policy
Standard operating hours are 9:00 AM to 5:00 PM local time. Employees are eligible for hybrid remote work up to 3 days per week with manager approval. Core collaboration hours are 10:00 AM to 3:00 PM.

Section 2: Annual Leave and Paid Time Off (PTO)
Full-time employees accrue 20 paid vacation days annually. Vacation requests exceeding 3 consecutive days must be submitted at least 2 weeks in advance via the HR Portal (HR-102 document). Sick leave is granted at 10 days per calendar year.

Section 3: Health Insurance and Employee Wellness
The company provides 100% employer-covered health, dental, and vision insurance premiums for employees, and 75% for dependents. Wellness stipend of $500 per annum is available for fitness and mental health programs."""
    ),
    "Finance/Reimbursement_Policy.txt": (
        "Finance",
        """ENTERPRISE TRAVEL & EXPENSE REIMBURSEMENT POLICY (FIN-201)
Section 1: General Business Expenses
All business-related expenses must be pre-approved by the department manager. Itemized receipts are mandatory for any expense exceeding $25. Corporate cardholders must submit expense reports within 15 calendar days of transaction date.

Section 2: Travel Allowances
- Meal Stipend: Maximum per-diem of $75 per day ($15 Breakfast, $25 Lunch, $35 Dinner).
- Lodging: Preferred hotel rate cap is $250 per night in major metro areas, $180 elsewhere.
- Flights: Economy class for domestic flights under 6 hours. Business class allowed for long-haul international flights over 8 hours."""
    ),
    "Engineering/System_Architecture.txt": (
        "Engineering",
        """ENGINEERING ARCHITECTURE STANDARDS & BEST PRACTICES (ENG-305)
Section 1: Microservices Architecture
All core engineering services must expose OpenAPI v3 compliant HTTP APIs. Services must use Docker containers and deploy via Kubernetes pipelines. System logging must adhere to JSON formatted stdout.

Section 2: Code Review and Security Scanning
Every Pull Request requires at least two approval reviews before merging into the main branch. Static application security testing (SAST) and dependency vulnerability checks run automatically in the CI/CD pipeline."""
    ),
    "Policies/Data_Security_Policy.txt": (
        "Policies",
        """CORPORATE DATA SECURITY & ACCESS CONTROL POLICY (SEC-101)
Section 1: Password & Authentication Governance
Multi-Factor Authentication (MFA) is strictly enforced for all institutional systems. Passwords must be a minimum of 14 characters incorporating uppercase, lowercase, numbers, and symbols. Passwords expire every 90 days.

Section 2: Data Classification
Data is categorized into: Public, Internal, Confidential, and Restricted. Customer PII and proprietary source code are classified as Restricted and require encrypted storage at rest (AES-256)."""
    ),
    "Projects/Project_Apollo_Overview.txt": (
        "Projects",
        """PROJECT APOLLO: NEXT-GEN CLOUD KNOWLEDGE PLATFORM INITIATIVE
Section 1: Project Goals & Scope
Project Apollo aims to unify company knowledge management across global offices using hybrid retrieval vector architecture. Target completion date is Q4 2024.

Section 2: Core Deliverables & Milestones
- Phase 1 (Q1 2024): Document parsing and FAISS vector indexing pipeline.
- Phase 2 (Q2 2024): BM25 sparse keyword search integration with Reciprocal Rank Fusion (RRF).
- Phase 3 (Q3 2024): Grounded LLM answer generation with strict anti-hallucination controls.
- Phase 4 (Q4 2024): Enterprise security accreditation and global deployment."""
    ),
    "Legal/NDA_Standard_Terms.txt": (
        "Legal",
        """STANDARD NON-DISCLOSURE AGREEMENT (NDA-LEGAL-400)
Section 1: Definition of Confidential Information
Confidential Information includes all non-public technical, operational, financial, and product strategy documentation shared between AI Company and external contractors or clients.

Section 2: Duration of Obligations
Receiving party agrees to maintain strict confidentiality of disclosed proprietary materials for a period of five (5) years following the termination of engagement."""
    )
}

async def seed():
    logger.info("Initializing MongoDB and Beanie ODM for seeding...")
    await init_db()

    # 1. Seed Departments
    dept_names = ["General", "HR", "Finance", "Engineering", "Policies", "Projects", "Legal"]
    for dname in dept_names:
        existing = await Department.find_one(Department.name == dname)
        if not existing:
            dept_obj = Department(name=dname, description=f"{dname} Department Knowledge")
            await dept_obj.insert()
            logger.info(f"Seeded Department: {dname}")

    # 2. Seed Users
    users_to_seed = [
        {
            "email": "admin@company.com",
            "password": "Admin123!",
            "full_name": "Alex Rivera (Admin)",
            "role": "Admin",
            "department": "Engineering"
        },
        {
            "email": "manager@company.com",
            "password": "Manager123!",
            "full_name": "Sarah Chen (HR Manager)",
            "role": "Manager",
            "department": "HR"
        },
        {
            "email": "employee@company.com",
            "password": "Employee123!",
            "full_name": "Jordan Smith (Employee)",
            "role": "Employee",
            "department": "General"
        }
    ]

    admin_user = None
    for udata in users_to_seed:
        user = await User.find_one(User.email == udata["email"])
        if not user:
            user = User(
                email=udata["email"],
                hashed_password=get_password_hash(udata["password"]),
                full_name=udata["full_name"],
                role=udata["role"],
                department=udata["department"]
            )
            await user.insert()
            logger.info(f"Seeded User: {user.email} (Role: {user.role})")
        if udata["role"] == "Admin":
            admin_user = user

    admin_user_id = str(admin_user.id) if admin_user else "admin_system"

    # Reset FAISS & BM25 indexes
    faiss_manager.create_index()
    bm25_retriever.build_bm25([])

    # 3. Seed Sample Documents & Ingest
    for rel_path, (dept, content) in SAMPLE_DATASET.items():
        full_file_path = settings.SAMPLE_DOCS_DIR / rel_path
        full_file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(full_file_path, "w", encoding="utf-8") as f:
            f.write(content)

        filename = os.path.basename(rel_path)
        content_bytes = content.encode("utf-8")
        file_hash = compute_file_hash(content_bytes)

        existing_doc = await DocumentItem.find_one(DocumentItem.file_hash == file_hash)
        if existing_doc:
            continue

        raw_pages = [{"page_number": 1, "text": clean_extracted_text(content)}]
        chunk_data = chunk_pages(raw_pages, chunk_size_tokens=settings.CHUNK_SIZE, overlap_tokens=settings.CHUNK_OVERLAP)

        doc_record = DocumentItem(
            filename=filename,
            file_path=str(full_file_path),
            file_hash=file_hash,
            file_type="TXT",
            department=dept,
            uploaded_by_id=admin_user_id,
            owner_id=admin_user_id,
            total_chunks=len(chunk_data)
        )
        await doc_record.insert()

        prepared_chunks = []
        db_chunks = []
        for item in chunk_data:
            meta = generate_chunk_metadata(
                filename=filename,
                department=dept,
                uploaded_by="System Seeder",
                chunk_id=item["chunk_id"],
                page_number=item["page_number"],
                chunk_index=item["chunk_index"],
                total_chunks=len(chunk_data),
                word_count=item["token_count"],
                doc_type="TXT"
            )
            meta["document_id"] = str(doc_record.id)
            meta["content"] = item["content"]
            prepared_chunks.append(meta)

            db_chunks.append(DocumentChunk(
                chunk_id=item["chunk_id"],
                document_id=str(doc_record.id),
                content=item["content"],
                page_number=item["page_number"],
                chunk_index=item["chunk_index"],
                token_count=item["token_count"],
                source_file=filename,
                metadata_json=meta
            ))

        if db_chunks:
            await DocumentChunk.insert_many(db_chunks)

        faiss_manager.add_documents(prepared_chunks)
        bm25_retriever.add_documents(prepared_chunks)
        logger.info(f"Seeded document: {filename} ({len(prepared_chunks)} chunks) into MongoDB, FAISS, & BM25.")

    logger.info("Database and Vector Stores successfully seeded!")

def main():
    asyncio.run(seed())

if __name__ == "__main__":
    main()
