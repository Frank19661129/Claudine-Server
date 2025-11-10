"""
Transaction Log Database
Persistent storage for all API events and transactions
Uses SQLite for simplicity and persistence
"""

import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import json


class TransactionLogDB:
    """SQLite database for transaction logs"""

    def __init__(self, db_path: str = "/app/data/transaction_logs.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize database schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Create transaction_logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transaction_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                event_type TEXT NOT NULL,
                method TEXT NOT NULL,
                path TEXT NOT NULL,
                payload TEXT,
                status_code INTEGER,
                response_body TEXT,
                error TEXT,
                success BOOLEAN,
                retry_status TEXT,
                retried_by_log_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Add retry_status column if it doesn't exist (migration)
        try:
            cursor.execute('ALTER TABLE transaction_logs ADD COLUMN retry_status TEXT')
        except:
            pass  # Column already exists

        # Add retried_by_log_id column if it doesn't exist (migration)
        try:
            cursor.execute('ALTER TABLE transaction_logs ADD COLUMN retried_by_log_id INTEGER')
        except:
            pass  # Column already exists

        # Create index for faster queries
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON transaction_logs(timestamp DESC)
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_event_type
            ON transaction_logs(event_type)
        ''')

        conn.commit()
        conn.close()

    def insert_log(
        self,
        timestamp: datetime,
        event_type: str,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        status_code: Optional[int] = None,
        response_body: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> int:
        """
        Insert a new transaction log

        Args:
            timestamp: Event timestamp
            event_type: Type of event (e.g., 'calendar_create', 'auth_callback')
            method: HTTP method (GET, POST, etc.)
            path: API path
            payload: Request payload (optional)
            status_code: HTTP status code (optional)
            response_body: Response data (optional)
            error: Error message if failed (optional)

        Returns:
            Log ID
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            success = status_code and 200 <= status_code < 300

            cursor.execute('''
                INSERT INTO transaction_logs (
                    timestamp, event_type, method, path,
                    payload, status_code, response_body, error, success
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                timestamp.isoformat(),
                event_type,
                method,
                path,
                json.dumps(payload) if payload else None,
                status_code,
                json.dumps(response_body) if response_body else None,
                error,
                success
            ))

            log_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return log_id
        except Exception as e:
            print(f"Error inserting transaction log: {e}")
            return -1

    def get_logs(
        self,
        limit: int = 100,
        offset: int = 0,
        event_type: Optional[str] = None,
        success_only: Optional[bool] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get transaction logs with filtering

        Args:
            limit: Maximum number of logs to return
            offset: Offset for pagination
            event_type: Filter by event type (optional)
            success_only: Filter by success status (optional)
            start_date: Filter by start date (optional)
            end_date: Filter by end date (optional)

        Returns:
            List of log entries as dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Build query with filters
            query = 'SELECT * FROM transaction_logs WHERE 1=1'
            params = []

            if event_type:
                query += ' AND event_type = ?'
                params.append(event_type)

            if success_only is not None:
                query += ' AND success = ?'
                params.append(success_only)

            if start_date:
                query += ' AND timestamp >= ?'
                params.append(start_date.isoformat())

            if end_date:
                query += ' AND timestamp <= ?'
                params.append(end_date.isoformat())

            query += ' ORDER BY timestamp DESC LIMIT ? OFFSET ?'
            params.extend([limit, offset])

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()

            # Convert to dictionaries
            logs = []
            for row in rows:
                log_dict = dict(row)

                # Parse JSON fields
                if log_dict.get('payload'):
                    try:
                        log_dict['payload'] = json.loads(log_dict['payload'])
                    except:
                        log_dict['payload'] = {}

                if log_dict.get('response_body'):
                    try:
                        log_dict['response_body'] = json.loads(log_dict['response_body'])
                    except:
                        log_dict['response_body'] = {}

                # Add formatted date/time for UI
                if log_dict.get('timestamp'):
                    try:
                        dt = datetime.fromisoformat(log_dict['timestamp'])
                        log_dict['date'] = dt.strftime('%Y-%m-%d')
                        log_dict['time'] = dt.strftime('%H:%M:%S')
                    except:
                        pass

                logs.append(log_dict)

            return logs
        except Exception as e:
            print(f"Error getting transaction logs: {e}")
            return []

    def count_logs(
        self,
        event_type: Optional[str] = None,
        success_only: Optional[bool] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> int:
        """
        Count transaction logs with filtering

        Args:
            event_type: Filter by event type (optional)
            success_only: Filter by success status (optional)
            start_date: Filter by start date (optional)
            end_date: Filter by end date (optional)

        Returns:
            Number of logs matching criteria
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Build query with filters
            query = 'SELECT COUNT(*) FROM transaction_logs WHERE 1=1'
            params = []

            if event_type:
                query += ' AND event_type = ?'
                params.append(event_type)

            if success_only is not None:
                query += ' AND success = ?'
                params.append(success_only)

            if start_date:
                query += ' AND timestamp >= ?'
                params.append(start_date.isoformat())

            if end_date:
                query += ' AND timestamp <= ?'
                params.append(end_date.isoformat())

            cursor.execute(query, params)
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            print(f"Error counting transaction logs: {e}")
            return 0

    def cleanup_old_logs(self, days: int = 30) -> int:
        """
        Delete logs older than specified days

        Args:
            days: Number of days to keep

        Returns:
            Number of logs deleted
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = datetime.now() - timedelta(days=days)

            cursor.execute('''
                DELETE FROM transaction_logs
                WHERE timestamp < ?
            ''', (cutoff_date.isoformat(),))

            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()

            print(f"Cleaned up {deleted_count} logs older than {days} days")
            return deleted_count
        except Exception as e:
            print(f"Error cleaning up old logs: {e}")
            return 0

    def clear_all_logs(self) -> bool:
        """Clear all transaction logs"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('DELETE FROM transaction_logs')

            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error clearing logs: {e}")
            return False

    def delete_logs_by_ids(self, log_ids: List[int]) -> int:
        """
        Delete multiple logs by their IDs

        Args:
            log_ids: List of log IDs to delete

        Returns:
            Number of logs deleted
        """
        if not log_ids:
            return 0

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Create placeholders for SQL IN clause
            placeholders = ','.join('?' * len(log_ids))
            cursor.execute(f'''
                DELETE FROM transaction_logs
                WHERE id IN ({placeholders})
            ''', log_ids)

            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()

            return deleted_count
        except Exception as e:
            print(f"Error deleting logs: {e}")
            return 0

    def update_retry_status(
        self,
        log_id: int,
        retry_status: str,
        retried_by_log_id: Optional[int] = None
    ) -> bool:
        """
        Update retry status of a log entry

        Args:
            log_id: ID of the log entry to update
            retry_status: Status ('retried_successfully' or 'retried_failed')
            retried_by_log_id: ID of the retry log entry that retried this one

        Returns:
            True if successful, False otherwise
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                UPDATE transaction_logs
                SET retry_status = ?, retried_by_log_id = ?
                WHERE id = ?
            ''', (retry_status, retried_by_log_id, log_id))

            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error updating retry status: {e}")
            return False


# Singleton instance
_transaction_log_db: Optional[TransactionLogDB] = None


def get_transaction_log_db() -> TransactionLogDB:
    """Get singleton transaction log database instance"""
    global _transaction_log_db
    if _transaction_log_db is None:
        _transaction_log_db = TransactionLogDB()
    return _transaction_log_db
