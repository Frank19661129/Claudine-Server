"""
User Settings Database
Stores user preferences like primary calendar provider
Uses SQLite for simplicity and persistence
"""

import sqlite3
from pathlib import Path
from typing import Optional
import json


class UserSettingsDB:
    """SQLite database for user settings"""

    def __init__(self, db_path: str = "/app/data/user_settings.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize database schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Create user_settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id TEXT PRIMARY KEY,
                primary_provider TEXT,
                settings_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()

    def set_primary_provider(self, user_id: str, provider: str) -> bool:
        """
        Set primary calendar provider for user

        Args:
            user_id: User identifier
            provider: Provider name ('o365' or 'google')

        Returns:
            True if successful
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Insert or update
            cursor.execute('''
                INSERT INTO user_settings (user_id, primary_provider, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    primary_provider = excluded.primary_provider,
                    updated_at = CURRENT_TIMESTAMP
            ''', (user_id, provider))

            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error setting primary provider: {e}")
            return False

    def get_primary_provider(self, user_id: str) -> Optional[str]:
        """
        Get primary calendar provider for user

        Args:
            user_id: User identifier

        Returns:
            Provider name or None
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute(
                'SELECT primary_provider FROM user_settings WHERE user_id = ?',
                (user_id,)
            )

            result = cursor.fetchone()
            conn.close()

            return result[0] if result else None
        except Exception as e:
            print(f"Error getting primary provider: {e}")
            return None

    def get_all_settings(self, user_id: str) -> dict:
        """
        Get all settings for user

        Args:
            user_id: User identifier

        Returns:
            Dict with settings
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute('''
                SELECT primary_provider, settings_json
                FROM user_settings
                WHERE user_id = ?
            ''', (user_id,))

            result = cursor.fetchone()
            conn.close()

            if result:
                settings = {
                    'primary_provider': result[0],
                }
                if result[1]:
                    settings.update(json.loads(result[1]))
                return settings
            return {}
        except Exception as e:
            print(f"Error getting settings: {e}")
            return {}


# Singleton instance
_settings_db: Optional[UserSettingsDB] = None


def get_settings_db() -> UserSettingsDB:
    """Get singleton settings database instance"""
    global _settings_db
    if _settings_db is None:
        _settings_db = UserSettingsDB()
    return _settings_db
