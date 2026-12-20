# Enterprise Migration & Setup Guide

This document outlines the migration from SQLite/SQLAlchemy to MongoDB (Motor async driver + Beanie ODM), dataset ingestion, RAG pipeline evaluation, and operational instructions for **AI Company Brain**.

---

## 1. Environment Variables Reference

Create a `.env` file in the project root or configure these variables in your deployment environment:

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `VITE_API_URL` | `http://localhost:8000` | Backend API URL for Vite React frontend |
| `MONGODB_URI` | `mongodb://localhost:27017` | MongoDB connection URI (local or Atlas) |
| `DB_NAME` | `company_brain` | MongoDB database name |
| `JWT_SECRET` | `change_me_in_production` | Secret key for JWT cryptographic signing |
| `JWT_ALGORITHM` | `HS256` | JWT signature algorithm |
| `JWT_EXPIRE_MINUTES` | `60` | Token validity duration in minutes |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | SentenceTransformer model for dense embeddings |
| `CHUNK_SIZE` | `512` | Token limit per document chunk |
| `CHUNK_OVERLAP` | `64` | Token overlap between consecutive chunks |
| `CHUNK_STRATEGY` | `sentence` | Chunking split strategy (`sentence`, `paragraph`, `fixed`) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Endpoint for local Ollama LLM provider |
| `OLLAMA_MODEL` | `llama3.1:8b` | Model name deployed in Ollama |
| `HF_API_TOKEN` | *(empty)* | HuggingFace Inference API token (fallback) |
| `HF_MODEL_ID` | `mistralai/Mistral-7B-Instruct-v0.2` | Model identifier on HuggingFace |
| `MIN_SIMILARITY_THRESHOLD`| `0.25` | Anti-hallucination confidence score cutoff |

---

## 2. MongoDB Setup

### Local MongoDB
1. Install MongoDB Community Edition or run via Docker:
   ```bash
   docker run -d --name mongodb -p 27017:27017 -v mongo_data:/data/db mongo:7.0
   ```
2. Verify connectivity:
   ```bash
   mongosh --eval "db.runCommand({ ping: 1 })"
   ```

### MongoDB Atlas
1. Create a cluster on [MongoDB Atlas](https://www.mongodb.com/cloud/atlas).
2. Create a database user and allow your IP address in Network Access.
3. Obtain connection URI and set in `.env`:
   ```env
   MONGODB_URI=mongodb+srv://<username>:<password>@cluster0.abcde.mongodb.net/?retryWrites=true&w=majority
   DB_NAME=company_brain
   ```

---

## 3. Data Seeding

Seed default departments, roles (`Admin`, `Manager`, `Employee`), initial enterprise documents, and indexes:

```bash
python -m backend.seed_data
```

Default credentials seeded:
- **Admin**: `admin@company.com` / `Admin123!`
- **Manager**: `manager@company.com` / `Manager123!`
- **Employee**: `employee@company.com` / `Employee123!`

---

## 4. Dataset Ingestion Pipeline

To load and index the full enterprise dataset (`backend/dataset/`):

```bash
# Run ingestion across all dataset files (.csv, .json, .jsonl, .md, .pdf)
python -m backend.ingestion.run_ingestion

# To wipe existing FAISS and BM25 indexes and rebuild from scratch:
python -m backend.ingestion.run_ingestion --reset

# To specify a custom dataset directory or limit CSV row parsing for large files:
python -m backend.ingestion.run_ingestion --dataset-dir backend/dataset --max-csv-rows 500
```

The pipeline will:
1. Recursively discover files across `structured_data/`, `projects/`, `shared_enterprise_knowledge/`, `rag_data/`, etc.
2. Clean text and chunk using the configured strategy (`sentence`, `paragraph`, or `fixed`).
3. Compute dense embeddings with `all-MiniLM-L6-v2` and index into FAISS.
4. Tokenize and index into BM25 sparse store.
5. Persist chunk records into MongoDB `chunks` collection.
6. Generate `backend/dataset/evaluation/ingestion_report.json`.

---

## 5. RAG Pipeline Benchmark Evaluation

Run the evaluation harness against the golden question-answer test sets:

```bash
# Evaluate using default golden set (all_questions.jsonl)
python -m backend.rag.evaluate

# Evaluate with custom path and top-k depth
python -m backend.rag.evaluate --golden backend/dataset/evaluation/all_questions.jsonl -k 5
```

The evaluator benchmarks:
- **Precision@k**
- **Recall@k**
- **Mean Reciprocal Rank (MRR)**
- **Faithfulness Score** (context grounding verification)
- **Answer Relevance Score** (semantic overlap against golden ground truth)
- Outputs report to `backend/dataset/evaluation/evaluation_report.json`.

---

## 6. Running Application

### Running Backend (FastAPI)
```bash
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```
API Documentation will be available at: `http://localhost:8000/docs`

### Running Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Frontend will be available at: `http://localhost:5173`

### Running Automated Smoke Tests
```bash
python -m pytest backend/tests/test_smoke.py -v
```
Verifies `/health`, MongoDB mock ODM connectivity, auth JWT login, RAG query response shapes, and dataset loader chunking.
