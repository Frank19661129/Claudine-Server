"""
User Database Service
Handles user CRUD operations with PostgreSQL
"""

import asyncpg
from typing import Optional, Dict, Any
from datetime import datetime
import uuid
from passlib.context import CryptContext

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class UserDatabaseService:
    """PostgreSQL database service for user management"""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        """Create connection pool"""
        if not self.pool:
            self.pool = await asyncpg.create_pool(self.connection_string)

    async def disconnect(self):
        """Close connection pool"""
        if self.pool:
            await self.pool.close()
            self.pool = None

    async def create_user(
        self,
        email: str,
        display_name: str,
        provider: str = "email",
        provider_user_id: Optional[str] = None,
        password: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a new user

        Args:
            email: User email address
            display_name: Display name
            provider: Auth provider (google, microsoft, email)
            provider_user_id: External OAuth provider user ID
            password: Plain text password (will be hashed) - only for email provider

        Returns:
            User dict with id, email, etc
        """
        user_id = str(uuid.uuid4())
        password_hash = None

        if password and provider == "email":
            password_hash = pwd_context.hash(password)

        query = """
            INSERT INTO users (id, email, display_name, provider, provider_user_id, password_hash)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id, email, display_name, provider, created_at
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                query,
                user_id,
                email,
                display_name,
                provider,
                provider_user_id,
                password_hash,
            )

            return dict(row) if row else None

    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID"""
        query = """
            SELECT id, email, display_name, provider, provider_user_id, is_active, created_at
            FROM users
            WHERE id = $1 AND is_active = true
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, user_id)
            return dict(row) if row else None

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get user by email"""
        query = """
            SELECT id, email, display_name, provider, provider_user_id, password_hash, is_active, created_at
            FROM users
            WHERE email = $1 AND is_active = true
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, email)
            return dict(row) if row else None

    async def get_user_by_provider(
        self, provider: str, provider_user_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get user by OAuth provider and external user ID"""
        query = """
            SELECT id, email, display_name, provider, provider_user_id, is_active, created_at
            FROM users
            WHERE provider = $1 AND provider_user_id = $2 AND is_active = true
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, provider, provider_user_id)
            return dict(row) if row else None

    async def verify_password(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Verify email/password and return user if valid"""
        user = await self.get_user_by_email(email)

        if not user:
            return None

        password_hash = user.get("password_hash")
        if not password_hash:
            return None  # OAuth user, no password

        if not pwd_context.verify(password, password_hash):
            return None  # Wrong password

        # Remove password_hash from returned user
        user.pop("password_hash", None)
        return user

    async def update_user(
        self, user_id: str, display_name: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Update user display name"""
        if not display_name:
            return await self.get_user_by_id(user_id)

        query = """
            UPDATE users
            SET display_name = $2, updated_at = CURRENT_TIMESTAMP
            WHERE id = $1
            RETURNING id, email, display_name, provider, created_at
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, user_id, display_name)
            return dict(row) if row else None

    async def store_calendar_token(
        self,
        user_id: str,
        provider: str,  # 'o365' or 'google'
        access_token: str,
        refresh_token: str,
        expires_at: datetime,
    ) -> bool:
        """Store calendar provider tokens for user"""
        query = """
            INSERT INTO user_calendar_tokens (user_id, provider, access_token, refresh_token, expires_at)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (user_id, provider)
            DO UPDATE SET
                access_token = EXCLUDED.access_token,
                refresh_token = EXCLUDED.refresh_token,
                expires_at = EXCLUDED.expires_at,
                updated_at = CURRENT_TIMESTAMP
        """

        async with self.pool.acquire() as conn:
            await conn.execute(
                query, user_id, provider, access_token, refresh_token, expires_at
            )
            return True

    async def get_calendar_token(
        self, user_id: str, provider: str
    ) -> Optional[Dict[str, Any]]:
        """Get calendar provider tokens for user"""
        query = """
            SELECT access_token, refresh_token, expires_at
            FROM user_calendar_tokens
            WHERE user_id = $1 AND provider = $2
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, user_id, provider)
            return dict(row) if row else None


# Singleton instance
_user_db_service: Optional[UserDatabaseService] = None


def get_user_db_service() -> UserDatabaseService:
    """Get or create user database service singleton"""
    global _user_db_service

    if _user_db_service is None:
        from app.config import settings
        _user_db_service = UserDatabaseService(settings.DATABASE_URL)

    return _user_db_service
