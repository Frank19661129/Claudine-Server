"""
WebSocket Manager for Real-Time Configuration Sync
Manages WebSocket connections and broadcasts config updates
"""

from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, Set, Any
import json
import asyncio
from datetime import datetime


class ConnectionManager:
    """Manages WebSocket connections for config sync"""

    def __init__(self):
        # user_id -> set of websockets
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: str = "default"):
        """Accept and register a new WebSocket connection"""
        await websocket.accept()

        async with self._lock:
            if user_id not in self.active_connections:
                self.active_connections[user_id] = set()
            self.active_connections[user_id].add(websocket)

        print(f"WebSocket connected for user {user_id}. Total connections: {len(self.active_connections[user_id])}")

    async def disconnect(self, websocket: WebSocket, user_id: str = "default"):
        """Remove a WebSocket connection"""
        async with self._lock:
            if user_id in self.active_connections:
                self.active_connections[user_id].discard(websocket)

                # Clean up empty user entries
                if not self.active_connections[user_id]:
                    del self.active_connections[user_id]

        print(f"WebSocket disconnected for user {user_id}")

    async def send_personal_message(self, message: Dict[str, Any], websocket: WebSocket):
        """Send a message to a specific websocket"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            print(f"Error sending message: {e}")

    async def broadcast_to_user(self, message: Dict[str, Any], user_id: str = "default"):
        """
        Broadcast a message to all connections for a specific user

        Args:
            message: Dict containing the message data
            user_id: User identifier
        """
        async with self._lock:
            if user_id not in self.active_connections:
                return

            connections = self.active_connections[user_id].copy()

        # Send to all connections (outside lock to avoid blocking)
        disconnected = []

        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error broadcasting to connection: {e}")
                disconnected.append(connection)

        # Remove disconnected connections
        if disconnected:
            async with self._lock:
                if user_id in self.active_connections:
                    for conn in disconnected:
                        self.active_connections[user_id].discard(conn)

    async def broadcast_synonym_added(self, synonym: str, target: str, user_id: str = "default"):
        """Broadcast that a synonym was added"""
        message = {
            "type": "synonym_added",
            "data": {
                "synonym": synonym,
                "target": target,
                "user_id": user_id
            },
            "timestamp": datetime.now().isoformat()
        }
        await self.broadcast_to_user(message, user_id)

    async def broadcast_synonym_deleted(self, synonym: str, user_id: str = "default"):
        """Broadcast that a synonym was deleted"""
        message = {
            "type": "synonym_deleted",
            "data": {
                "synonym": synonym,
                "user_id": user_id
            },
            "timestamp": datetime.now().isoformat()
        }
        await self.broadcast_to_user(message, user_id)

    async def broadcast_synonym_updated(self, synonym: str, target: str, user_id: str = "default"):
        """Broadcast that a synonym was updated"""
        message = {
            "type": "synonym_updated",
            "data": {
                "synonym": synonym,
                "target": target,
                "user_id": user_id
            },
            "timestamp": datetime.now().isoformat()
        }
        await self.broadcast_to_user(message, user_id)


# Singleton instance
_connection_manager: ConnectionManager = None


def get_connection_manager() -> ConnectionManager:
    """Get singleton connection manager instance"""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = ConnectionManager()
    return _connection_manager
