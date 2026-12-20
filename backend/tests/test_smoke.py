import os
import sys
import io
import asyncio
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Ensure root backend module is resolvable
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Mock MongoDB before app initialization
from mongomock_motor import AsyncMongoMockClient
from beanie import init_beanie
from backend.models import ALL_MODELS, User
from backend.auth import get_password_hash
from backend.app import app
from backend.database import init_db
from backend.ingestion.dataset_loader import DatasetLoader

@pytest.fixture(scope="session", autouse=True)
def setup_mock_database():
    """Initializes in-memory mock MongoDB with Beanie models for smoke tests."""
    mock_client = AsyncMongoMockClient()
    mock_db = mock_client["company_brain_test"]

    async def _init():
        # Apply patch for mongomock compatibility with Beanie 2.2+
        orig_lcn = mock_db.list_collection_names
        async def custom_lcn(*args, **kwargs):
            kwargs.pop("authorizedCollections", None)
            kwargs.pop("nameOnly", None)
            return await orig_lcn(*args, **kwargs)
        mock_db.list_collection_names = custom_lcn

        await init_beanie(database=mock_db, document_models=ALL_MODELS)
        # Create a test user for auth testing
        existing_user = await User.find_one(User.email == "smoke_admin@company.com")
        if not existing_user:
            user = User(
                email="smoke_admin@company.com",
                hashed_password=get_password_hash("SmokePass123!"),
                full_name="Smoke Test Admin",
                role="Admin",
                department="Engineering"
            )
            await user.insert()

    asyncio.run(_init())

def test_health_check():
    """Test 1: Health check GET /health returns 200 and healthy status."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data

def test_auth_login():
    """Test 2: POST /api/v1/auth/login returns JWT bearer token."""
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "smoke_admin@company.com", "password": "SmokePass123!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "smoke_admin@company.com"

def test_rag_chat_query():
    """Test 3: POST /api/v1/chat/query returns answer and sources array."""
    client = TestClient(app)
    # Login to obtain token
    login_res = client.post(
        "/api/v1/auth/login",
        data={"username": "smoke_admin@company.com", "password": "SmokePass123!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    token = login_res.json()["access_token"]

    query_payload = {"query": "What is the employee handbook leave policy?"}
    response = client.post(
        "/api/v1/chat/query",
        json=query_payload,
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "sources" in data
    assert isinstance(data["sources"], list)
    assert "retrieval_type" in data

def test_dataset_loader_mock_csv(tmp_path):
    """Test 4: Run dataset_loader on a small mock CSV and verify chunks produced."""
    mock_csv = tmp_path / "test_knowledge.csv"
    mock_csv.write_text(
        "id,title,policy_details\n1,Remote Work,Employees may work remotely 3 days per week.\n2,PTO,Employees receive 20 days vacation.",
        encoding="utf-8"
    )

    loader = DatasetLoader(str(tmp_path))
    chunks = loader.load_all()

    assert len(chunks) == 2
    assert "Remote Work" in chunks[0]["text"] or "PTO" in chunks[0]["text"]
    assert chunks[0]["doc_type"] == "CSV"
    assert "metadata" in chunks[0]

if __name__ == "__main__":
    pytest.main(["-v", __file__])
