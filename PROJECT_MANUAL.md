# 🧠 AI Company Brain — Enterprise System Documentation & Setup Manual

> **Research Paper Implementation:**  
> *"Enterprise RAG Architecture for Institutional Knowledge Management: Hybrid Retrieval Strategies with LangChain and Vector Databases for Large-Scale Technical Documentation"* — Praveen Kumar Dora, IJCESEN 2024.

---

## 📋 Executive Overview

**AI Company Brain** is a production-grade, enterprise Knowledge Management and Q&A system designed for secure, air-gapped corporate environments. It features **100% local, self-hosted infrastructure**:
- **Database Layer**: **MongoDB** (Motor asynchronous driver + Beanie ODM) with seamless auto-failover to in-memory **mongomock** for zero-dependency local setups.
- **Inference Engine**: **Local LLMs** (Ollama Llama 3.1 8B / Qwen / Mistral + CPU Transformers + Extractive Synthesis) requiring **zero cloud API keys** and zero recurring billing costs.
- **Hybrid Retrieval**: Combines dense vector semantic search (**FAISS**) with sparse token keyword search (**BM25**) unified via **Reciprocal Rank Fusion (RRF)** and refined by a **Cross-Encoder Reranker** (`ms-marco-MiniLM-L-6-v2`).
- **Strict Anti-Hallucination**: Calibrated confidence thresholding and grounded source citation with exact document, page, and chunk provenance.

---

## 🏛️ System Architecture & Connectivity Map

All components in the stack communicate asynchronously with resilient timeout handling and automatic fallbacks:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 Vite + React 18 UI                                     │
│            (IDEA Design System, Dark/Light Mode, Recharts, Framer Motion)              │
└──────────────────────────────────────────┬─────────────────────────────────────────────┘
                                           │ HTTP / SSE Stream (port 8000)
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                FastAPI Backend Engine                                  │
│                   (Lifespan Manager, JWT Auth, RBAC, Pydantic v2)                      │
└───────┬──────────────────────────────────┬──────────────────────────────────────┬──────┘
        │                                  │                                      │
        ▼                                  ▼                                      ▼
┌─────────────────────────┐  ┌─────────────────────────┐   ┌──────────────────────────────────┐
│     Database Layer      │  │    Retrieval Engine     │   │      Local LLM Provider          │
│ ─────────────────────── │  │ ─────────────────────── │   │ ──────────────────────────────── │
│ • Primary: Live MongoDB │  │ • Query Router          │   │ Priority Chain:                  │
│   (port 27017, Beanie)  │  │ • FAISS Dense (MiniLM)  │   │ 1. Local Ollama (llama3.1:8b)    │
│ • Standalone Fallback:  │  │ • BM25 Token Search     │   │ 2. Local CPU Seq2Seq (Flan-T5)   │
│   In-Memory mongomock   │  │ • RRF Fusion (k=60)     │   │ 3. Grounded Extractive Synthesis │
│   (Zero external setup) │  │ • Cross-Encoder Rerank  │   │    (Zero hallucination fallback) │
└─────────────────────────┘  └─────────────────────────┘   └──────────────────────────────────┘
```

---

## 🗄️ Database Architecture (MongoDB + Beanie ODM)

The database persistence layer is implemented in [`backend/database.py`](file:///e:/aicompany%20brain%20major/project/backend/database.py) and [`backend/models.py`](file:///e:/aicompany%20brain%20major/project/backend/models.py).

### 1. Dual-Mode Connectivity
- **Production Mode (Live MongoDB)**: Connects via `AsyncIOMotorClient` using `settings.MONGODB_URI`. Supports local instances (`mongodb://localhost:27017`) and cloud clusters (MongoDB Atlas).
- **Standalone Development Mode (Automatic In-Memory Mock)**: If a live MongoDB server is not running or unreachable, the system automatically initializes `AsyncMongoMockClient` (`mongomock_motor`). The application functions with 100% capability out-of-the-box without failing or requiring MongoDB installation.

### 2. Document Collections (Beanie ODM)

| Collection | Model Class | Description |
|---|---|---|
| `users` | `User` | User profiles, hashed passwords (bcrypt), RBAC roles (`Admin`, `Manager`, `Employee`), departments. |
| `documents` | `Document` | Document metadata, filenames, file types, page counts, upload timestamps, and processing status. |
| `chunks` | `Chunk` | Semantic text chunks, token offsets, chunk index, parent document linkage, and metadata tags. |
| `query_logs` | `QueryLog` | Audit log of employee search queries, strategy used, confidence score, and returned sources. |
| `audit_logs` | `AuditLog` | Security events, upload events, document deletions, and access tracking. |

### 3. Default Seeded Accounts

The database seeder automatically initializes demo accounts:

| Role | Email | Password | Permissions |
|---|---|---|---|
| **Admin** | `admin@company.com` | `password123` *(or `Admin123!`)* | Full Upload, Delete, User Management, System Analytics |
| **Manager** | `manager@company.com` | `password123` *(or `Manager123!`)* | Department Document Uploads, Search & Query History |
| **Employee** | `employee@company.com` | `password123` *(or `Employee123!`)* | Q&A Chat, Search Documents, View Grounded Sources |

---

## 🤖 Local LLM Architecture (Zero API Keys)

The LLM abstraction is defined in [`backend/llm/provider.py`](file:///e:/aicompany%20brain%20major/project/backend/llm/provider.py) and provides a **three-tier fallback chain**:

### Tier 1: Local Ollama (Recommended)
- **Endpoint**: `http://localhost:11434/api/generate` (Configurable via `OLLAMA_BASE_URL`).
- **Default Model**: `llama3.1:8b` (Supports `mistral:7b`, `qwen2.5:7b`, `phi3`, etc.).
- **Resilience**: Configured with explicit connection timeouts `(3.0s, 60.0s)` to ensure fast failover if Ollama is not running or the model is not yet pulled.

### Tier 2: Local CPU Seq2Seq Transformers
- **Model**: `google/flan-t5-base` (Seq2Seq architecture).
- **Execution**: Runs directly on CPU via HuggingFace `AutoTokenizer` and `AutoModelForSeq2SeqLM`.
- **Cache Optimization**: Checks local cache first (`local_files_only=True`) to prevent blocking API requests on network downloads.

### Tier 3: Grounded Extractive Synthesis (Always Available)
- **Zero-Dependency Fallback**: Always functional even if no LLM runtime or external models are present.
- **Safety**: Parses retrieved candidate chunks and assembles structured, grounded answers citing exact subject lines, authors, dates, and excerpt quotes.
- **Zero Hallucination**: Guaranteed never to invent facts not present in retrieved company documents.

---

## ⚡ Installation & Execution Guide

### 1. Prerequisites
- **Python**: 3.11+
- **Node.js**: 18+ & `npm`
- **MongoDB** *(Optional)*: Community Edition or Docker (`docker run -d -p 27017:27017 mongo:7.0`)
- **Ollama** *(Optional for local generative model)*: [ollama.com](https://ollama.com)

---

### 2. Environment Configuration

The root contains a pre-configured [`.env`](file:///e:/aicompany%20brain%20major/project/.env) file:

```env
# Frontend
VITE_API_URL=http://localhost:8000

# MongoDB Database Configuration
MONGODB_URI=mongodb://localhost:27017
DB_NAME=company_brain

# JWT Authentication
JWT_SECRET=e839a1d47f9b8c2e5a1b3d4c7e9f0a2b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=10080

# Embedding & Retrieval
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=512
CHUNK_OVERLAP=64
CHUNK_STRATEGY=sentence
MIN_SIMILARITY_THRESHOLD=0.15

# Local LLM (Ollama)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b

# Local CPU Fallback Model
LOCAL_LLM_MODEL=google/flan-t5-base
```

---

### 3. Step-by-Step Running Commands

#### Step A: Backend Setup & Seed
Open a terminal in the project root:

```bash
# 1. Activate Python virtual environment
.venv\Scripts\activate   # Windows
# source .venv/bin/activate # Linux/Mac

# 2. Run Database Seeder (Seeds users, FAISS index & BM25 sparse store)
python backend/seed_data.py

# 3. Start the FastAPI server
uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

- Swagger UI Interactive Docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health Check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

#### Step B: Frontend Setup
In a second terminal:

```bash
# 1. Navigate to frontend directory
cd frontend

# 2. Install dependencies (if not already installed)
npm install

# 3. Start Vite development server
npm run dev
```

- Web Application Interface: [http://localhost:5173](http://localhost:5173)

#### Step C: Local Ollama Setup (Optional)
In a third terminal:

```bash
# Pull recommended model
ollama pull llama3.1:8b

# Ensure Ollama daemon is running
ollama serve
```

---

## 🧪 Verification & Test Results

The system was verified through end-to-end testing across both backend and frontend layers:

### 1. Pytest Smoke Test Suite
```bash
.venv\Scripts\python.exe -m pytest backend/tests/test_smoke.py -v
```
**Results:**
- `backend/tests/test_smoke.py::test_health_check` **PASSED** (200 OK & healthy JSON response)
- `backend/tests/test_smoke.py::test_auth_login` **PASSED** (JWT Bearer token issuance & role parsing)
- `backend/tests/test_smoke.py::test_rag_chat_query` **PASSED** (Hybrid router, FAISS dense, BM25 sparse, Reranking, synthesis & MongoDB query logging)
- `backend/tests/test_smoke.py::test_dataset_loader_mock_csv` **PASSED** (CSV parsing, chunking, and metadata tagging)

**Summary:** `4 passed in 26.85s` (100% Pass Rate).

### 2. Frontend Production Build
```bash
cd frontend && npm run build
```
**Results:**
- `✓ 2867 modules transformed`
- `✓ built in 57.35s`
- Zero TypeScript/syntax compilation errors.

### 3. Live Server Endpoint Health
- `GET /health` ➔ `200 OK` `{"status": "healthy", "app": "AI Company Brain", "version": "1.0.0"}`
- `GET /` ➔ `200 OK` (Root metadata & paper attribution)
- `POST /api/v1/auth/login` ➔ `200 OK` (Issued valid JWT token for `admin@company.com`)
- `POST /api/v1/chat/query` ➔ `200 OK` (Hybrid query executed, reranked, anti-hallucination evaluated)

---

## 🛡️ Security, RBAC & Anti-Hallucination Features

1. **Role-Based Access Control (RBAC)**:
   - Evaluated via FastAPI dependencies in [`backend/auth.py`](file:///e:/aicompany%20brain%20major/project/backend/auth.py).
   - Strict endpoint guards ensure only `Admin` can delete documents or manage roles.
2. **Anti-Hallucination Guardrails**:
   - Chunks below `MIN_SIMILARITY_THRESHOLD` are rejected before reaching LLM synthesis.
   - Grounded prompt forces model to decline if the context is insufficient.
3. **Provable Citations**:
   - Every answer includes a structured `sources` list containing `filename`, `page_number`, `department`, and `snippet`.

---

## 📁 Repository Directory Structure

```
ai-company-brain/
├── backend/
│   ├── app.py                   # FastAPI Application Entrypoint & Lifespan
│   ├── config.py                # Pydantic Settings & Environment Loaders
│   ├── database.py              # MongoDB Motor Async Client & Beanie ODM Init
│   ├── models.py                # Beanie Document Models (User, Document, Chunk, QueryLog, AuditLog)
│   ├── auth.py                  # JWT Encoding/Decoding, Password Hashing, RBAC
│   ├── seed_data.py             # Database Initializer & Pre-Seeder
│   ├── ingestion/               # Multi-Format Parsers, Semantic Token Chunkers
│   ├── retrieval/               # FAISS Dense Store, BM25 Sparse Store, Reranker, Router
│   ├── llm/                     # Ollama Client, Local Transformers, Extractive Synthesis
│   ├── rag/                     # Hybrid Pipeline, Anti-Hallucination, Context Builder
│   ├── routers/                 # Endpoints (Auth, Chat, Documents, Dashboard, Search, Admin)
│   └── tests/                   # Pytest Automated Test Suite
├── frontend/
│   ├── src/                     # React 18 Application Source Code
│   │   ├── pages/               # Dashboard, Chat, Upload, Documents, Admin, Profile
│   │   ├── components/          # Glassmorphic UI Cards, Sidebar, Navbar, ChatWindow
│   │   ├── context/             # AuthContext, ThemeContext, ToastContext
│   │   └── services/            # Axios API Connector
│   ├── package.json             # Frontend Dependencies
│   └── vite.config.js           # Vite Configuration
├── .env                         # Active Local Configuration
├── .env.example                 # Template Environment Variables
├── README.md                    # Project Summary & Architecture Overview
└── PROJECT_MANUAL.md            # Comprehensive Enterprise System Documentation
```
