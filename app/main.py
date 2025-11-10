"""
Claudine Server - Main FastAPI Application
Part of Claudine Suite by Franklab
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import calendar, auth, monitor, config, notes
from app.services.database import connect_database, disconnect_database
import uuid
from datetime import datetime

# Generate a unique server session ID on startup
# This will change every time the server restarts
SERVER_SESSION_ID = str(uuid.uuid4())
SERVER_START_TIME = datetime.now().isoformat()

app = FastAPI(
    title="Claudine Server",
    description="Backend API voor Claudine Voice Assistant",
    version="0.1.0"
)

# Startup/shutdown events
@app.on_event("startup")
async def startup():
    """Initialize database connection on startup"""
    await connect_database()
    print(f"🚀 Server started with session ID: {SERVER_SESSION_ID}")
    print(f"🕐 Server start time: {SERVER_START_TIME}")


@app.on_event("shutdown")
async def shutdown():
    """Close database connection on shutdown"""
    await disconnect_database()

# CORS configuratie (voor Voice app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Later restricten naar specifieke origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
app.include_router(calendar.router, prefix="/api/calendar", tags=["calendar"])
app.include_router(config.router, prefix="/api/config", tags=["configuration"])
app.include_router(notes.router, prefix="/api/notes", tags=["notes"])
app.include_router(monitor.router, prefix="/monitor", tags=["monitoring"])


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "Claudine Server",
        "version": "0.1.0"
    }


@app.get("/health")
async def health_check():
    """Detailed health check"""
    from app.services.o365_auth import get_auth_service

    auth_service = get_auth_service()
    o365_status = "authenticated" if auth_service.is_authenticated() else "ready"

    return {
        "status": "healthy",
        "service": "Claudine Server",
        "session_id": SERVER_SESSION_ID,
        "start_time": SERVER_START_TIME,
        "components": {
            "api": "operational",
            "o365_auth": o365_status
        }
    }


@app.get("/api/session")
async def get_session_info():
    """
    Get current server session information

    Returns:
        session_id: Unique ID that changes on every server restart
        start_time: When the server was started

    Clients should cache this session_id and invalidate local cache
    if the session_id changes (indicating a server restart)
    """
    return {
        "session_id": SERVER_SESSION_ID,
        "start_time": SERVER_START_TIME,
        "version": "0.1.0"
    }
