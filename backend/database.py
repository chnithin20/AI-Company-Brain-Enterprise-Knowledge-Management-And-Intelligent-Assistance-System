import os
import re
from typing import Optional
from contextlib import asynccontextmanager
from motor.motor_asyncio import AsyncIOMotorClient
from mongomock_motor import AsyncMongoMockClient
from beanie import init_beanie

from backend.config import settings
from backend.models import ALL_MODELS, User
from backend.auth import get_password_hash
from backend.utils.logger import logger

# ── Fix Motor / Beanie compatibility ─────────────────────────────────────────
# Newer Motor releases lack append_metadata, which Beanie tries to invoke on client
AsyncIOMotorClient.append_metadata = lambda self, *args, **kwargs: None
AsyncMongoMockClient.append_metadata = lambda self, *args, **kwargs: None


def _apply_mongomock_compat():
    """Applies compatibility patch if mongomock is used for in-memory operation."""
    try:
        import mongomock
        orig_lcn = mongomock.database.Database.list_collection_names

        def custom_lcn(self, filter=None, session=None, **kwargs):
            return orig_lcn(self, filter=filter)

        mongomock.database.Database.list_collection_names = custom_lcn
    except ImportError:
        pass


_apply_mongomock_compat()

# Global client and database handles
client: Optional[AsyncIOMotorClient] = None
db = None


async def _seed_default_users():
    """Seeds default admin and employee accounts if database is empty."""
    try:
        existing_admin = await User.find_one(User.email == "admin@company.com")
        if not existing_admin:
            admin = User(
                email="admin@company.com",
                hashed_password=get_password_hash("password123"),
                full_name="System Admin",
                role="Admin",
                department="IT",
                is_active=True
            )
            await admin.insert()
            logger.info("Created default admin user: admin@company.com / password123")

        existing_employee = await User.find_one(User.email == "employee@company.com")
        if not existing_employee:
            emp = User(
                email="employee@company.com",
                hashed_password=get_password_hash("password123"),
                full_name="Enron Analyst",
                role="Employee",
                department="Trading",
                is_active=True
            )
            await emp.insert()
            logger.info("Created default employee user: employee@company.com / password123")
    except Exception as e:
        logger.warning(f"Could not seed default users: {e}")


async def init_db(client_override: Optional[AsyncIOMotorClient] = None):
    """
    Connects to MongoDB and initializes Beanie ODM with all document models.
    If real MongoDB is unavailable, automatically falls back to in-memory mongomock
    so the entire application works offline with zero external DB setup.
    """
    global client, db
    _apply_mongomock_compat()

    db_name = getattr(settings, "DB_NAME", os.getenv("DB_NAME", "company_brain"))

    if client_override is not None:
        client = client_override
        db = client[db_name]
        await init_beanie(database=db, document_models=ALL_MODELS)
        await _seed_default_users()
        return db

    mongodb_uri = getattr(settings, "MONGODB_URI", os.getenv("MONGODB_URI", "mongodb://localhost:27017"))

    # 1. Attempt connection to real MongoDB (5s timeout for Atlas/cloud clusters)
    try:
        motor_kwargs = {"serverSelectionTimeoutMS": 5000}
        try:
            import certifi
            motor_kwargs["tlsCAFile"] = certifi.where()
        except ImportError:
            pass

        real_client = AsyncIOMotorClient(mongodb_uri, **motor_kwargs)
        # Test ping to see if server is responsive
        await real_client.admin.command("ping")
        client = real_client
        db = client[db_name]
        await init_beanie(database=db, document_models=ALL_MODELS)
        sanitized_uri = re.sub(r"://([^:]+):([^@]+)@", r"://\1:****@", mongodb_uri)
        logger.info(f"Connected to live MongoDB at {sanitized_uri} (db: '{db_name}')")
        await _seed_default_users()
        return db
    except Exception as e:
        logger.info(f"Live MongoDB not reachable ({e}). Falling back to high-performance in-memory MongoDB (mongomock).")

    # 2. In-memory fallback (mongomock_motor)
    try:
        mock_client = AsyncMongoMockClient()
        client = mock_client
        db = client[db_name]
        await init_beanie(database=db, document_models=ALL_MODELS)
        logger.info(f"Initialized in-memory MongoDB (mongomock) for database '{db_name}'. Fully functional!")
        await _seed_default_users()
        return db
    except Exception as e:
        logger.error(f"Failed to initialize in-memory database: {e}")
        return None


def get_database():
    """FastAPI Dependency for accessing current database instance."""
    return db


async def get_db():
    yield db


@asynccontextmanager
async def lifespan(app):
    """FastAPI application lifespan event handler."""
    logger.info("FastAPI Lifespan starting: Initializing MongoDB Beanie ODM...")
    try:
        await init_db()
    except Exception as e:
        logger.warning(f"Error during DB initialization: {e}")
    yield
    global client
    if client is not None:
        try:
            client.close()
            logger.info("Closed MongoDB connections.")
        except Exception:
            pass
