import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Company Brain"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Auth / JWT
    SECRET_KEY: str = os.getenv("JWT_SECRET", "e839a1d47f9b8c2e5a1b3d4c7e9f0a2b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f")
    ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", str(60 * 24 * 7)))  # 7 days
    
    # MongoDB Database Settings
    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    DB_NAME: str = os.getenv("DB_NAME", "company_brain")
    
    # Storage Paths
    UPLOADS_DIR: Path = BASE_DIR / "uploads"
    VECTOR_STORE_DIR: Path = BASE_DIR / "vector_store"
    SPARSE_STORE_DIR: Path = BASE_DIR / "sparse_store"
    METADATA_DIR: Path = BASE_DIR / "metadata"
    SAMPLE_DOCS_DIR: Path = BASE_DIR / "sample_dataset"
    DATASET_DIR: Path = BASE_DIR / "dataset"
    
    # Chunking & Ingestion Settings
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "512"))
    CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "64"))
    CHUNK_STRATEGY: str = os.getenv("CHUNK_STRATEGY", "sentence")  # sentence, paragraph, fixed
    
    # Store Index Paths
    FAISS_INDEX_PATH: Path = BASE_DIR / "vector_store" / "faiss.index"
    FAISS_META_PATH: Path = BASE_DIR / "vector_store" / "faiss_meta.pkl"
    BM25_INDEX_PATH: Path = BASE_DIR / "sparse_store" / "bm25.pkl"
    BM25_META_PATH: Path = BASE_DIR / "sparse_store" / "bm25_meta.pkl"
    
    # Backward compatibility aliases
    CHUNK_SIZE_TOKENS: int = 512
    CHUNK_OVERLAP_TOKENS: int = 64
    
    # Models
    DENSE_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    RERANKER_MODEL_NAME: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    
    # LLM Settings (local only — no API keys needed)
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    # Local transformer fallback model (downloads once ~250MB, runs on CPU)
    LOCAL_LLM_MODEL: str = os.getenv("LOCAL_LLM_MODEL", "google/flan-t5-base")

    # Email Dataset Settings
    EMAIL_CSV_MAX_ROWS: int = int(os.getenv("EMAIL_CSV_MAX_ROWS", "5000"))  # rows to ingest from emails.csv
    
    # RAG Settings
    DENSE_TOP_K: int = 20
    SPARSE_TOP_K: int = 20
    HYBRID_TOP_K: int = 15
    RERANK_TOP_K: int = 7
    MIN_SIMILARITY_THRESHOLD: float = float(os.getenv("MIN_SIMILARITY_THRESHOLD", "0.15"))  # Lower threshold for email data
    RRF_K: int = 60
    DENSE_WEIGHT: float = 0.6
    SPARSE_WEIGHT: float = 0.4

    # FIX: Pydantic v2 SettingsConfigDict to remove deprecation warning
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

# Ensure directories exist
for directory in [
    settings.UPLOADS_DIR,
    settings.VECTOR_STORE_DIR,
    settings.SPARSE_STORE_DIR,
    settings.METADATA_DIR,
    settings.SAMPLE_DOCS_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)
