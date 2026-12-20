import sys
from pathlib import Path
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Ensure root backend module is resolvable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import settings
from backend.database import lifespan
from backend.utils.logger import logger
from backend.routers import auth, documents, chat, dashboard, search, profile, admin

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Enterprise Knowledge Management System - Hybrid RAG Architecture (FAISS, BM25, Cross-Encoder, MongoDB)",
    lifespan=lifespan
)

# Configure CORS for Vite React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
api_v1 = settings.API_V1_STR
app.include_router(auth.router, prefix=api_v1)
app.include_router(documents.router, prefix=api_v1)
app.include_router(chat.router, prefix=api_v1)
app.include_router(dashboard.router, prefix=api_v1)
app.include_router(search.router, prefix=api_v1)
app.include_router(profile.router, prefix=api_v1)
app.include_router(admin.router, prefix=api_v1)

@app.get("/")
def root():
    return {
        "status": "online",
        "app": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs_url": "/docs",
        "paper": "Enterprise RAG Architecture for Institutional Knowledge Management (Praveen Kumar Dora, 2024)"
    }

@app.get("/health")
def health_check():
    """Health check endpoint for smoke tests, container probes, and system uptime monitoring."""
    return {
        "status": "healthy",
        "app": settings.PROJECT_NAME,
        "version": settings.VERSION
    }

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception caught on {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred.", "error": str(exc)}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=True)
