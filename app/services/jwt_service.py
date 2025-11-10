"""
JWT Token Service
Handles JWT token generation and validation for user sessions
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
import uuid


class JWTService:
    """JWT token service for user authentication"""

    def __init__(self, secret_key: str, algorithm: str = "HS256"):
        self.secret_key = secret_key
        self.algorithm = algorithm
        self.access_token_expire_minutes = 60 * 24 * 30  # 30 days

    def create_access_token(
        self, user_id: str, email: str, extra_data: Optional[Dict[str, Any]] = None
    ) -> tuple[str, datetime]:
        """
        Create JWT access token for user

        Returns:
            tuple: (token_string, expires_at_datetime)
        """
        expires_at = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)

        to_encode = {
            "sub": str(user_id),  # Subject = user ID (convert UUID to string)
            "email": email,
            "exp": expires_at,
            "iat": datetime.utcnow(),  # Issued at
            "jti": str(uuid.uuid4()),  # JWT ID (unique token identifier)
        }

        if extra_data:
            to_encode.update(extra_data)

        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt, expires_at

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Verify and decode JWT token

        Returns:
            User payload dict if valid, None if invalid/expired
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except JWTError as e:
            print(f"JWT verification failed: {e}")
            return None

    def get_user_id_from_token(self, token: str) -> Optional[str]:
        """Extract user_id from token"""
        payload = self.verify_token(token)
        if payload:
            return payload.get("sub")  # 'sub' contains user_id
        return None


# Singleton instance
_jwt_service: Optional[JWTService] = None


def get_jwt_service() -> JWTService:
    """Get or create JWT service singleton"""
    global _jwt_service

    if _jwt_service is None:
        from app.config import settings
        # Use existing TOKEN_ENCRYPTION_KEY as JWT secret
        _jwt_service = JWTService(secret_key=settings.TOKEN_ENCRYPTION_KEY)

    return _jwt_service
