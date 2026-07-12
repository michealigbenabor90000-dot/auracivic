"""AuraCivic FastAPI Application Entry Point"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.routers import tickets, aura, auth, websocket

settings = get_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler"""
    # Startup
    print("🚀 AuraCivic API starting up...")
    yield
    # Shutdown
    print("👋 AuraCivic API shutting down...")

app = FastAPI(
    title="AuraCivic API",
    description="""
    # AuraCivic — Voice of the Block

    AI-powered municipal ticket routing platform.

    ## Features
    - 🎤 **One-Tap Ingestion**: Voice-to-text with Whisper + auto-translation
    - 🗺️ **Aura Map**: Real-time neighborhood hotspot visualization
    - 📊 **Pulse Dashboard**: Live government dispatch monitoring

    ## Tech Stack
    - FastAPI (Python) — Async API layer
    - Whisper API — Multilingual audio transcription
    - Llama-3 — Intelligent ticket routing
    - Supabase — Real-time PostgreSQL backend
    """,
    version="1.0.0",
    lifespan=lifespan
)

# CORS
origins = settings.cors_origins.split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for uploads
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")

# Include routers
app.include_router(auth.router)
app.include_router(tickets.router)
app.include_router(aura.router)
app.include_router(websocket.router)

@app.get("/")
async def root():
    return {
        "name": "AuraCivic API",
        "version": "1.0.0",
        "status": "operational",
        "features": ["voice_ingestion", "ai_routing", "realtime_map", "dispatch_dashboard"]
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
