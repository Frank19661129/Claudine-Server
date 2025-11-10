"""
Configuration API Routes
Handles user-defined configuration like calendar provider synonyms
"""

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from app.models.synonym import (
    SynonymCreate, SynonymDelete, SynonymResponse, SynonymSyncResponse
)
from app.services.synonym_manager import get_synonym_manager
from app.services.event_logger import get_event_logger
from app.services.websocket_manager import get_connection_manager
from datetime import datetime
import asyncio

router = APIRouter()


@router.post("/synonyms/learn", response_model=SynonymResponse)
async def learn_synonym(request: SynonymCreate):
    """
    Learn a new calendar provider synonym

    Example:
        POST /api/config/synonyms/learn
        {
            "synonym": "MO",
            "target": "both",
            "user_id": "default"
        }

    Returns:
        Success response with created synonym item
    """
    logger = get_event_logger()
    synonym_manager = get_synonym_manager()

    success, synonym_item, error = synonym_manager.learn_synonym(
        synonym=request.synonym,
        target=request.target,
        user_id=request.user_id
    )

    if not success:
        logger.log_event(
            event_type="Synonym Learn Failed",
            method="POST",
            path="/api/config/synonyms/learn",
            payload=request.model_dump(),
            status_code=400,
            error=error
        )
        raise HTTPException(status_code=400, detail=error)

    response = SynonymResponse(
        success=True,
        message=f"Synonym '{request.synonym}' learned successfully",
        synonym=synonym_item
    )

    logger.log_event(
        event_type="Synonym Learned",
        method="POST",
        path="/api/config/synonyms/learn",
        payload=request.model_dump(),
        status_code=200,
        response_body=response.model_dump()
    )

    # Broadcast via WebSocket to all connected clients
    connection_manager = get_connection_manager()
    await connection_manager.broadcast_synonym_added(
        synonym=synonym_item.synonym,
        target=synonym_item.target,
        user_id=request.user_id
    )

    return response


@router.delete("/synonyms/{synonym}", response_model=SynonymResponse)
async def delete_synonym(synonym: str, user_id: str = "default"):
    """
    Delete a calendar provider synonym

    Example:
        DELETE /api/config/synonyms/MO?user_id=default

    Returns:
        Success response
    """
    logger = get_event_logger()
    synonym_manager = get_synonym_manager()

    # Check if exists
    if not synonym_manager.exists(synonym, user_id):
        raise HTTPException(
            status_code=404,
            detail=f"Synonym '{synonym}' does not exist"
        )

    success, error = synonym_manager.delete_synonym(synonym, user_id)

    if not success:
        logger.log_event(
            event_type="Synonym Delete Failed",
            method="DELETE",
            path=f"/api/config/synonyms/{synonym}",
            payload={"synonym": synonym, "user_id": user_id},
            status_code=400,
            error=error
        )
        raise HTTPException(status_code=400, detail=error)

    response = SynonymResponse(
        success=True,
        message=f"Synonym '{synonym}' deleted successfully"
    )

    logger.log_event(
        event_type="Synonym Deleted",
        method="DELETE",
        path=f"/api/config/synonyms/{synonym}",
        payload={"synonym": synonym, "user_id": user_id},
        status_code=200,
        response_body=response.model_dump()
    )

    # Broadcast via WebSocket to all connected clients
    connection_manager = get_connection_manager()
    await connection_manager.broadcast_synonym_deleted(
        synonym=synonym,
        user_id=user_id
    )

    return response


@router.get("/synonyms/sync", response_model=SynonymSyncResponse)
async def sync_synonyms(user_id: str = "default"):
    """
    Get all synonyms for client synchronization

    Example:
        GET /api/config/synonyms/sync?user_id=default

    Returns:
        List of all user synonyms
    """
    synonym_manager = get_synonym_manager()
    synonyms = synonym_manager.list_synonyms(user_id)

    return SynonymSyncResponse(
        success=True,
        synonyms=synonyms,
        timestamp=datetime.now()
    )


@router.get("/synonyms/resolve/{synonym}")
async def resolve_synonym(synonym: str, user_id: str = "default"):
    """
    Resolve a synonym to its target provider (for testing)

    Example:
        GET /api/config/synonyms/resolve/MO?user_id=default

    Returns:
        Target provider or error if not found
    """
    synonym_manager = get_synonym_manager()
    target = synonym_manager.resolve_synonym(synonym, user_id)

    if target is None:
        raise HTTPException(
            status_code=404,
            detail=f"Synonym '{synonym}' not found"
        )

    return {
        "synonym": synonym,
        "target": target,
        "user_id": user_id
    }


@router.get("/synonyms")
async def list_synonyms(user_id: str = "default"):
    """
    List all synonyms for a user

    Example:
        GET /api/config/synonyms?user_id=default

    Returns:
        List of synonym items
    """
    synonym_manager = get_synonym_manager()
    synonyms = synonym_manager.list_synonyms(user_id)

    return {
        "success": True,
        "count": len(synonyms),
        "synonyms": [s.model_dump() for s in synonyms]
    }


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, user_id: str = "default"):
    """
    WebSocket endpoint for real-time configuration sync

    Clients connect to receive live updates when synonyms are added/deleted/updated

    Example:
        ws://localhost:8000/api/config/ws?user_id=default

    Messages sent to client:
        - synonym_added: {"type": "synonym_added", "data": {"synonym": "MO", "target": "both"}}
        - synonym_deleted: {"type": "synonym_deleted", "data": {"synonym": "MO"}}
        - synonym_updated: {"type": "synonym_updated", "data": {"synonym": "MO", "target": "o365"}}
    """
    connection_manager = get_connection_manager()

    await connection_manager.connect(websocket, user_id)

    try:
        # Send initial sync message
        synonym_manager = get_synonym_manager()
        synonyms = synonym_manager.list_synonyms(user_id)

        await connection_manager.send_personal_message({
            "type": "sync",
            "data": {
                "synonyms": [s.model_dump() for s in synonyms],
                "user_id": user_id
            },
            "timestamp": datetime.now().isoformat()
        }, websocket)

        # Keep connection alive and handle incoming messages
        while True:
            data = await websocket.receive_text()

            # Handle ping/pong for keep-alive
            if data == "ping":
                await websocket.send_text("pong")
            else:
                # Echo back for debugging
                await websocket.send_json({
                    "type": "echo",
                    "data": data,
                    "timestamp": datetime.now().isoformat()
                })

    except WebSocketDisconnect:
        await connection_manager.disconnect(websocket, user_id)
    except Exception as e:
        print(f"WebSocket error: {e}")
        await connection_manager.disconnect(websocket, user_id)
