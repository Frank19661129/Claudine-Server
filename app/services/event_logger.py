"""
Event Logger Service
Logs all incoming requests and their responses for monitoring
Now with persistent storage using SQLite database
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from collections import deque
import json
from .transaction_log_db import get_transaction_log_db


class EventLog:
    """Single event log entry"""

    def __init__(
        self,
        event_type: str,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        status_code: Optional[int] = None,
        response_body: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ):
        self.timestamp = datetime.now()
        self.event_type = event_type
        self.method = method
        self.path = path
        self.payload = payload or {}
        self.status_code = status_code
        self.response_body = response_body
        self.error = error
        self.success = status_code and 200 <= status_code < 300

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "date": self.timestamp.strftime("%Y-%m-%d"),
            "time": self.timestamp.strftime("%H:%M:%S"),
            "event_type": self.event_type,
            "method": self.method,
            "path": self.path,
            "payload": self.payload,
            "status_code": self.status_code,
            "response_body": self.response_body,
            "error": self.error,
            "success": self.success,
        }


class EventLogger:
    """Event logger service - stores events persistently in database with in-memory cache"""

    def __init__(self, max_cache_events: int = 100):
        self.max_cache_events = max_cache_events
        self.cache: deque[EventLog] = deque(maxlen=max_cache_events)  # In-memory cache for quick access
        self.db = get_transaction_log_db()

    def log_event(
        self,
        event_type: str,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        status_code: Optional[int] = None,
        response_body: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> EventLog:
        """Log a new event - stores in both database and cache"""
        event = EventLog(
            event_type=event_type,
            method=method,
            path=path,
            payload=payload,
            status_code=status_code,
            response_body=response_body,
            error=error,
        )

        # Add to in-memory cache for quick access
        self.cache.appendleft(event)  # Most recent first

        # Store in persistent database
        try:
            self.db.insert_log(
                timestamp=event.timestamp,
                event_type=event.event_type,
                method=event.method,
                path=event.path,
                payload=event.payload,
                status_code=event.status_code,
                response_body=event.response_body,
                error=event.error,
            )
        except Exception as e:
            print(f"Warning: Failed to persist event to database: {e}")

        return event

    def get_events(
        self,
        limit: Optional[int] = None,
        from_db: bool = False,
        event_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get events - can retrieve from cache or database

        Args:
            limit: Maximum number of events to return
            from_db: If True, retrieve from database (default: False, uses cache)
            event_type: Filter by event type (only works with from_db=True)

        Returns:
            List of event dictionaries
        """
        if from_db:
            # Retrieve from persistent database
            return self.db.get_logs(
                limit=limit or 100,
                event_type=event_type,
            )
        else:
            # Retrieve from in-memory cache (fast)
            events_list = list(self.cache)
            if limit:
                events_list = events_list[:limit]
            return [event.to_dict() for event in events_list]

    def clear_events(self, clear_db: bool = False):
        """
        Clear events

        Args:
            clear_db: If True, also clear database (default: False, only clears cache)
        """
        self.cache.clear()

        if clear_db:
            self.db.clear_all_logs()

    def cleanup_old_logs(self, days: int = 30) -> int:
        """
        Clean up old logs from database

        Args:
            days: Number of days to keep

        Returns:
            Number of logs deleted
        """
        return self.db.cleanup_old_logs(days=days)


# Singleton instance
_event_logger: Optional[EventLogger] = None


def get_event_logger() -> EventLogger:
    """Get singleton event logger instance"""
    global _event_logger
    if _event_logger is None:
        _event_logger = EventLogger(max_cache_events=100)
    return _event_logger
