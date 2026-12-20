import datetime
from typing import Optional, List, Dict, Any, Union
from beanie import Document, Indexed, PydanticObjectId
from pydantic import Field

class User(Document):
    email: Indexed(str, unique=True)
    hashed_password: str
    full_name: str
    role: str = Field(default="Employee")  # Admin, Manager, Employee
    department: str = Field(default="General")
    is_active: bool = Field(default=True)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    updated_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "users"
        indexes = [
            "email",
            "role",
            "department",
        ]

class Department(Document):
    name: Indexed(str, unique=True)
    description: Optional[str] = Field(default=None)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "departments"
        indexes = [
            "name",
        ]

class DocumentItem(Document):
    filename: str
    file_path: str
    file_hash: Indexed(str, unique=True)
    file_type: str = Field(default="PDF")  # PDF, DOCX, TXT, CSV
    department: str = Field(default="General")
    uploaded_by_id: Optional[str] = Field(default=None)
    owner_id: Optional[str] = Field(default=None)
    upload_time: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    total_chunks: int = Field(default=0)
    is_active: bool = Field(default=True)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    updated_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "documents"
        indexes = [
            "file_hash",
            "uploaded_by_id",
            "owner_id",
            "department",
            "is_active",
        ]

# Alias for backward-compatibility with routers importing Document
DocumentModel = DocumentItem

class DocumentChunk(Document):
    chunk_id: Indexed(str, unique=True)
    document_id: Optional[str] = Field(default=None)
    content: str
    page_number: int = Field(default=1)
    chunk_index: int = Field(default=0)
    token_count: int = Field(default=0)
    source_file: Optional[str] = Field(default=None)
    metadata_json: Optional[Dict[str, Any]] = Field(default=None)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "chunks"
        indexes = [
            "chunk_id",
            "document_id",
            "source_file",
        ]

class QueryLog(Document):
    user_id: Optional[str] = Field(default=None)
    query_text: str
    retrieval_type: str = Field(default="Hybrid")  # Hybrid, Dense, Sparse
    confidence_score: float = Field(default=0.0)
    answer_preview: str = Field(default="")
    sources_json: Optional[List[Dict[str, Any]]] = Field(default=None)
    timestamp: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "queries"
        indexes = [
            "user_id",
            "timestamp",
        ]

class AuditLog(Document):
    user_id: Optional[str] = Field(default=None)
    action: str
    details: Optional[str] = Field(default=None)
    timestamp: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "audit_logs"
        indexes = [
            "user_id",
            "timestamp",
        ]

class ChatSession(Document):
    session_id: Indexed(str, unique=True)
    user_id: Optional[str] = Field(default=None)
    title: str = Field(default="New Session")
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    updated_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "chat_sessions"
        indexes = [
            "session_id",
            "user_id",
        ]

class ChatMessage(Document):
    message_id: Indexed(str, unique=True)
    session_id: Indexed(str)
    user_id: Optional[str] = Field(default=None)
    role: str = Field(default="user")  # user, assistant, system
    content: str
    sources: Optional[List[Dict[str, Any]]] = Field(default=None)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

    class Settings:
        name = "messages"
        indexes = [
            "message_id",
            "session_id",
            "user_id",
        ]

# List of all Beanie document models for initialization
ALL_MODELS = [
    User,
    Department,
    DocumentItem,
    DocumentChunk,
    QueryLog,
    AuditLog,
    ChatSession,
    ChatMessage,
]
