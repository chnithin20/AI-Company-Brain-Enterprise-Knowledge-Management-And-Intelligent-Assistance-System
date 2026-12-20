<div align="center">

# 🧠 AI Company Brain

**Enterprise Knowledge Management & Question-Answering System powered by Hybrid RAG**

Dense + Sparse retrieval · Reciprocal Rank Fusion · Cross-Encoder reranking · Grounded citations · 100% local, zero cloud API keys

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-Beanie%20ODM-47A248?logo=mongodb&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-Dense%20Search-0467DF)
![Local First](https://img.shields.io/badge/Cloud%20API%20Keys-None%20Required-success)

</div>

---

## Overview

**AI Company Brain** lets teams ask natural-language questions over their internal documents and receive accurate, **source-cited** answers. It combines semantic search (**FAISS**), keyword search (**BM25**), **Reciprocal Rank Fusion (RRF)**, and **Cross-Encoder reranking**, with calibrated guardrails that refuse to answer when the knowledge base lacks supporting evidence.

The entire stack runs **locally**. No OpenAI, Anthropic, or other cloud keys are needed. Generation uses a 3-tier local LLM chain that degrades gracefully, from Ollama to a CPU transformer to a purely extractive fallback.

> **Research attribution**
> Inspired by *"Enterprise RAG Architecture for Institutional Knowledge Management: Hybrid Retrieval Strategies with LangChain and Vector Databases for Large-Scale Technical Documentation"*, Praveen Kumar Dora, IJCESEN 2024.

## Table of Contents

- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [How the RAG Pipeline Works](#how-the-rag-pipeline-works)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Demo Accounts](#demo-accounts)
- [Datasets](#datasets)
- [Ingestion & Evaluation](#ingestion--evaluation)
- [API Reference](#api-reference)
- [Frontend Pages](#frontend-pages)
- [Database Schema](#database-schema)
- [Testing & Production Build](#testing--production-build)
- [Project Structure](#project-structure)
- [Security & Data Hygiene](#security--data-hygiene)
- [Documentation](#documentation)
- [License](#license)

---

## Key Features

| Capability | Details |
|---|---|
| **Hybrid retrieval** | `all-MiniLM-L6-v2` embeddings in FAISS plus BM25, fused with RRF (`k = 60`, weights `0.6` dense / `0.4` sparse) |
| **Query router** | Chooses `Sparse`, `Dense`, or `Hybrid` per query (see below) |
| **Cross-Encoder reranking** | `cross-encoder/ms-marco-MiniLM-L-6-v2`; falls back to RRF order if unavailable |
| **Anti-hallucination** | Rejects chunks below `MIN_SIMILARITY_THRESHOLD` and returns a safe fallback message |
| **Grounded citations** | Every answer cites `filename`, `page_number`, `department`, and a snippet |
| **3-tier local LLM** | Ollama → Flan-T5 (CPU) → extractive synthesis; always works offline |
| **Streaming chat** | JSON or Server-Sent Events via `stream: true` on `/api/v1/chat/query` |
| **Multi-format ingestion** | PDF, DOCX, TXT, MD, CSV, JSON with cleaning, overlapping chunking, and metadata generation |
| **Dual-mode persistence** | MongoDB (local or Atlas) via Motor + Beanie, with automatic in-memory `mongomock-motor` failover |
| **Auth & RBAC** | JWT, bcrypt hashing, `Admin` / `Manager` / `Employee` roles, audit logging |
| **Modern UI** | React 18, Tailwind CSS, dark/light themes, Framer Motion, Recharts dashboards |

### Query Router

| Strategy | Used for |
|---|---|
| **Sparse (BM25)** | IDs, document codes (e.g. `HR-102`), filenames, short exact lookups |
| **Dense (FAISS)** | Long conceptual questions (8+ words, or starters such as *explain*, *describe*, *summarize*) |
| **Hybrid (RRF)** | General and mixed enterprise queries |

### LLM Provider Tiers

1. **Ollama:** `llama3.1:8b` or any pulled model (best generative quality)
2. **Flan-T5:** `google/flan-t5-base` on CPU, loaded from local cache when available
3. **Extractive synthesis:** zero-dependency fallback that always works offline

---

## System Architecture

```mermaid
flowchart TD
    UI["React 18 + Vite Frontend\n(Tailwind CSS, Recharts, Framer Motion)"]
    API["FastAPI Backend\n(JWT Auth, RBAC, SSE Streaming, Pydantic v2)"]

    subgraph DataLayer["Database Layer (Beanie ODM)"]
        MDB["MongoDB (Motor Async)\nor In-Memory mongomock Fallback"]
    end

    subgraph RetrievalLayer["Hybrid Retrieval Engine"]
        Router["Query Router\n(Sparse / Dense / Hybrid)"]
        FAISS["FAISS Dense Index\n(all-MiniLM-L6-v2)"]
        BM25["BM25 Sparse Index\n(rank-bm25)"]
        RRF["Reciprocal Rank Fusion\n(k=60, w_d=0.6, w_s=0.4)"]
        Rerank["Cross-Encoder Reranker\n(ms-marco-MiniLM-L-6-v2)"]
    end

    subgraph GenerationLayer["RAG & Local LLM Layer"]
        Guard["Hallucination Guard\n(MIN_SIMILARITY_THRESHOLD)"]
        Ctx["Context Builder &\nGrounded Prompt"]
        LLM["3-Tier Local LLM Provider\n1. Ollama (llama3.1:8b)\n2. Flan-T5-Base (CPU)\n3. Extractive Synthesis"]
    end

    UI <-->|"HTTP / SSE (port 8000)"| API
    API <--> MDB
    API --> Router
    Router --> FAISS
    Router --> BM25
    FAISS --> RRF
    BM25 --> RRF
    RRF --> Rerank
    Rerank --> Guard
    Guard --> Ctx
    Ctx --> LLM
    LLM --> API
```

---

## How the RAG Pipeline Works

1. **Ingestion** (`backend/ingestion/`): documents are parsed (`parser.py`), cleaned (`cleaner.py`), chunked with overlap (`chunker.py`), enriched with metadata (`metadata_gen.py`), stored in MongoDB, and indexed into **FAISS** (`backend/vector_store/`) and **BM25** (`backend/sparse_store/`).
2. **Query routing** (`backend/retrieval/query_router.py`): each question is classified as `Sparse`, `Dense`, or `Hybrid`.
3. **Retrieval & fusion** (`backend/retrieval/hybrid_retriever.py`): for hybrid queries, FAISS and BM25 each return their top 20 hits, fused by RRF:

   $$\text{RRF}(d) = w_{\text{dense}} \cdot \frac{1}{k + \text{rank}_{\text{dense}}(d)} + w_{\text{sparse}} \cdot \frac{1}{k + \text{rank}_{\text{sparse}}(d)}$$

4. **Reranking** (`backend/retrieval/reranker.py`): candidates are rescored by the cross-encoder and narrowed to the top 5 chunks.
5. **Anti-hallucination check** (`backend/rag/hallucination.py`): if no chunk passes the relevance threshold, the system replies *"I couldn't find this information in the enterprise knowledge base."*
6. **Grounded generation** (`backend/rag/pipeline.py`, `backend/llm/provider.py`): builds a citation-grounded prompt and generates the answer through the 3-tier LLM chain.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, React Router 6, Tailwind CSS 3, Axios, Framer Motion, Recharts, Lucide React, `react-markdown` |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, `python-multipart`, `aiofiles` |
| **Database** | MongoDB, Motor, Beanie ODM, `mongomock-motor` (fallback) |
| **Auth & Security** | `python-jose[cryptography]` (JWT HS256), `passlib[bcrypt]`, `bcrypt` |
| **Embeddings & Retrieval** | `sentence-transformers`, `faiss-cpu`, `rank-bm25`, Cross-Encoder |
| **Local LLM** | Ollama, Hugging Face `transformers`, PyTorch, extractive fallback |
| **Document Parsing** | `pdfplumber`, `PyPDF2`, `pypdf`, `python-docx`, `pandas`, `numpy` |
| **Utilities** | `python-dotenv`, `requests`, `tqdm`, `pytest` |

---

## Quick Start

### Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ (3.11 recommended) | Required |
| Node.js & npm | 18+ | Required |
| MongoDB | Any recent | *Optional.* Local install, Docker (`docker run -d -p 27017:27017 mongo:7.0`), or Atlas. Falls back to in-memory mock. |
| Ollama | Latest | *Optional.* From [ollama.com](https://ollama.com). Falls back to Flan-T5 or extractive synthesis. |

### 1. Clone and configure the environment

**Windows (PowerShell)**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r backend/requirements.txt
cp .env.example .env
```

> ⚠️ Replace `JWT_SECRET` in `.env` with a strong random value before any shared or production deployment.

### 2. Seed sample data *(recommended)*

```bash
python -m backend.seed_data
```

### 3. Start the backend

```bash
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

| Endpoint | URL |
|---|---|
| Service status | http://127.0.0.1:8000/ |
| Health check | http://127.0.0.1:8000/health |
| Swagger docs | http://127.0.0.1:8000/docs |

### 4. Start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the web UI at **http://localhost:5173**.

### 5. Enable local Ollama *(optional)*

In a third terminal:

```bash
ollama pull llama3.1:8b
ollama serve
```

---

## Configuration

Variables are defined in [`.env.example`](.env.example) and loaded by [`backend/config.py`](backend/config.py).

| Variable | Default | Description |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | Backend base URL used by the frontend |
| `MONGODB_URI` | `mongodb://localhost:27017` | MongoDB connection string (local or Atlas) |
| `DB_NAME` | `company_brain` | Database name |
| `JWT_SECRET` | `change_me_in_production` | JWT signing secret (**change in production**) |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `JWT_EXPIRE_MINUTES` | `10080` | Token lifetime (7 days) |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence Transformers model for dense embeddings |
| `CHUNK_SIZE` | `512` | Target tokens per chunk |
| `CHUNK_OVERLAP` | `64` | Token overlap between chunks |
| `CHUNK_STRATEGY` | `sentence` | `sentence`, `paragraph`, or `fixed` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server endpoint |
| `OLLAMA_MODEL` | `llama3.1:8b` | Ollama model used for generation |
| `LOCAL_LLM_MODEL` | `google/flan-t5-base` | CPU seq2seq fallback model |
| `EMAIL_CSV_MAX_ROWS` | `5000` | Default row limit when ingesting `emails.csv` |
| `MIN_SIMILARITY_THRESHOLD` | `0.15` | Minimum relevance score for the anti-hallucination guard |

---

## Demo Accounts

`python -m backend.seed_data` creates the following accounts:

| Role | Email | Password |
|---|---|---|
| Admin | `admin@company.com` | `Admin123!` |
| Manager | `manager@company.com` | `Manager123!` |
| Employee | `employee@company.com` | `Employee123!` |

> **Note:** If the API starts against an empty database *without* running the seeder, `backend/database.py` creates default `admin@company.com` and `employee@company.com` accounts with password `password123`.
>
> **Change or remove all demo credentials before deploying.**

---

## Datasets

### 1. IBM MultiDoc2Dial *(primary reference benchmark)*

- **Source:** [huggingface.co/datasets/IBM/multidoc2dial](https://huggingface.co/datasets/IBM/multidoc2dial)
- **About:** A benchmark for goal-oriented, document-grounded dialogue across multiple documents and domains (DMV, SSA, VA, student aid). It suits evaluating multi-document retrieval, chunking, hybrid RAG, and grounded response generation.
- **Status:** Referenced as the project's benchmark. Raw files are **not bundled** in this repository, to keep it lightweight and respect redistribution terms.

```python
from datasets import load_dataset  # pip install datasets

dataset = load_dataset("IBM/multidoc2dial")
print(dataset)
```

See the [dataset card](https://huggingface.co/datasets/IBM/multidoc2dial) for configs, splits, licensing, and citation details.

### 2. Enron Email Dataset *(local corpus)*

- A local working copy of `backend/dataset/emails.csv` (~1.43 GB) is used by `backend/ingestion/ingest_emails.py` and `backend/rag/prompt_builder.py`.
- The file exceeds GitHub's 100 MB limit and is **excluded via `.gitignore`**.
- The latest local ingestion report ([`ingestion_report.json`](backend/dataset/evaluation/ingestion_report.json)) records **4,997 indexed chunks** with **0 errors**.
- [`backend/dataset/README.md`](backend/dataset/README.md) and `backend/dataset/validation_report.json` document an enterprise dataset schema and validation run (16 passed, 0 failed). Those generated subfolders are not included in this checkout.

### 3. Sample Corporate Dataset

Six small files in `backend/sample_dataset/` support quick demos and testing:

| Department | File |
|---|---|
| HR | `HR/Employee_Handbook.txt` |
| Finance | `Finance/Reimbursement_Policy.txt` |
| Engineering | `Engineering/System_Architecture.txt` |
| Policies | `Policies/Data_Security_Policy.txt` |
| Projects | `Projects/Project_Apollo_Overview.txt` |
| Legal | `Legal/NDA_Standard_Terms.txt` |

> When using or redistributing any dataset, follow its license and attribution requirements. Never commit private company documents, credentials, or multi-gigabyte raw CSVs.

---

## Ingestion & Evaluation

### General ingestion

```bash
# Ingest documents from backend/dataset/ with a CSV row cap
python -m backend.ingestion.run_ingestion --dataset-dir backend/dataset --max-csv-rows 500

# Wipe and rebuild FAISS + BM25 indexes
python -m backend.ingestion.run_ingestion --reset
```

### Email corpus ingestion

```bash
# Requires backend/dataset/emails.csv (not committed to Git)
python -m backend.ingestion.ingest_emails --rows 5000

# Append to existing indexes instead of resetting
python -m backend.ingestion.ingest_emails --rows 1000 --no-reset
```

### RAG benchmark evaluation

```bash
python -m backend.rag.evaluate --golden backend/dataset/evaluation/all_questions.jsonl -k 5
```

Reports **Precision@k**, **Recall@k**, **MRR**, **Faithfulness**, and **Answer Relevance**, saved to `backend/dataset/evaluation/evaluation_report.json`.

---

## API Reference

All versioned routes are mounted under `/api/v1`. Full request/response schemas are available interactively at `/docs`.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Service metadata and paper attribution |
| `GET` | `/health` | Health check |
| `POST` | `/api/v1/auth/register` | Register a user and return a JWT |
| `POST` | `/api/v1/auth/login` | Authenticate and return a JWT |
| `GET` | `/api/v1/auth/me` | Current authenticated user |
| `POST` | `/api/v1/documents/upload` | Upload, parse, chunk, and index a document |
| `GET` | `/api/v1/documents/list` | List indexed documents |
| `DELETE` | `/api/v1/documents/delete/{doc_id}` | Delete a document (Admin / authorized) |
| `POST` | `/api/v1/chat/query` | Hybrid RAG Q&A (JSON, or SSE with `stream: true`) |
| `GET` | `/api/v1/chat/history` | Current user's query history |
| `GET` | `/api/v1/search/document` | Search the indexed knowledge base |
| `GET` | `/api/v1/dashboard/stats` | Analytics and usage statistics |
| `GET` | `/api/v1/profile` | Get the logged-in user's profile |
| `PUT` | `/api/v1/profile` | Update the logged-in user's profile |
| `GET` | `/api/v1/admin/users` | List all users (Admin) |
| `PUT` | `/api/v1/admin/users/update` | Update user role/status (Admin) |
| `GET` | `/api/v1/admin/logs` | View audit logs (Admin) |
| `GET` | `/api/v1/admin/system-status` | System and index status (Admin) |

---

## Frontend Pages

Located in `frontend/src/pages/`:

| Page | Purpose |
|---|---|
| `LoginPage.jsx` | JWT login and registration |
| `Dashboard.jsx` | Knowledge base metrics and Recharts analytics |
| `ChatPage.jsx` | Hybrid RAG chat with source citation cards |
| `UploadPage.jsx` | Drag-and-drop multi-format document uploader |
| `DocumentsPage.jsx` | Browse, filter, and manage indexed documents |
| `HistoryPage.jsx` | Past queries and retrieved sources |
| `ProfilePage.jsx` | User profile management |
| `AdminPage.jsx` | User/role management, audit logs, system health |

---

## Database Schema

Beanie ODM models are defined in [`backend/models.py`](backend/models.py).

| Collection | Model | Purpose |
|---|---|---|
| `users` | `User` | Profiles, bcrypt hashes, RBAC role, department |
| `departments` | `Department` | Organizational departments |
| `documents` | `DocumentItem` | Document metadata, SHA-256 hash, file type, chunk count, owner |
| `chunks` | `DocumentChunk` | Text chunks, token counts, page numbers, parent document ID, metadata |
| `queries` | `QueryLog` | Query history, strategy, confidence score, answer preview, citations |
| `audit_logs` | `AuditLog` | Security and operational audit trail |
| `chat_sessions` | `ChatSession` | Persistent chat session metadata |
| `messages` | `ChatMessage` | Per-session messages and source citations |

**Dual-mode connectivity:** the backend connects to `MONGODB_URI`; if MongoDB is unreachable, it initializes in-memory `mongomock-motor`, so the app runs offline with zero setup.

---

## Testing & Production Build

```bash
# Backend smoke tests
python -m pytest backend/tests/test_smoke.py -v

# Frontend production build
cd frontend && npm run build

# Frontend lint
npm run lint
```

---

## Project Structure

```text
ai-company-brain/
├── backend/
│   ├── app.py                   # FastAPI entrypoint, CORS, routers, /health
│   ├── auth.py                  # JWT auth, bcrypt hashing, RBAC guards
│   ├── config.py                # Pydantic v2 settings and paths
│   ├── database.py              # Motor + Beanie init, mongomock fallback
│   ├── models.py                # Beanie document models
│   ├── seed_data.py             # Sample data, demo users, index seeder
│   ├── requirements.txt         # Python dependencies
│   ├── ingestion/               # Parsers, cleaners, chunkers, loaders, CLIs
│   ├── retrieval/               # FAISS, BM25, RRF retriever, router, reranker
│   ├── rag/                     # Pipeline, prompt/context builders, guard, evaluator
│   ├── llm/                     # 3-tier local LLM provider
│   ├── routers/                 # Auth, documents, chat, search, dashboard, profile, admin
│   ├── sample_dataset/          # 6 built-in sample documents
│   ├── dataset/                 # Dataset docs and reports (raw CSVs gitignored)
│   ├── utils/                   # Logger and helpers
│   └── tests/                   # Pytest smoke tests
├── frontend/
│   ├── src/
│   │   ├── pages/               # Application views
│   │   ├── components/          # Reusable UI components
│   │   ├── context/             # Auth, Theme, Toast contexts
│   │   └── services/            # Axios API client
│   ├── index.html
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.js
├── .env.example                 # Safe environment template
├── .gitignore
├── MIGRATION.md                 # MongoDB migration and evaluation guide
├── PROJECT_MANUAL.md            # Extended architecture manual
└── README.md
```

---

## Security & Data Hygiene

### Pre-deployment checklist

- [ ] Replace `JWT_SECRET` with a strong random value
- [ ] Remove or rotate all demo credentials
- [ ] Restrict `allow_origins` in [`backend/app.py`](backend/app.py) (currently `["*"]`)
- [ ] Confirm uploaded documents and indexes meet your organization's retention and access policies

### What `.gitignore` excludes

| Category | Patterns |
|---|---|
| Secrets & local config | `.env`, `.env.*` (keeps `.env.example`), `*.pem`, `*.key`, `*.cert` |
| Dependencies & builds | `.venv/`, `venv/`, `node_modules/`, `frontend/dist/`, `__pycache__/` |
| Local databases | `*.db`, `*.sqlite`, `*.sqlite3`, `mongo_data/` |
| Large raw datasets | `backend/dataset/emails.csv`, `backend/dataset/*.csv`, archives, Parquet, `multidoc2dial/` |
| Generated artifacts | `backend/vector_store/*`, `backend/sparse_store/*`, `backend/uploads/*`, `backend/metadata/*`, `*.index`, `*.faiss`, `*.pkl`, `*.log` |
| Caches & editor noise | `.cache/`, `.huggingface/`, `hf_cache/`, `.vscode/`, `.idea/`, `.DS_Store`, `Thumbs.db` |

---

## Documentation

- [`PROJECT_MANUAL.md`](PROJECT_MANUAL.md): detailed enterprise architecture and setup manual
- [`MIGRATION.md`](MIGRATION.md): MongoDB migration, ingestion, and evaluation walkthrough
- [`backend/dataset/README.md`](backend/dataset/README.md): enterprise dataset schema notes

---

## License

Add a `LICENSE` file and state the license here. Third-party datasets and models are subject to their own licenses.