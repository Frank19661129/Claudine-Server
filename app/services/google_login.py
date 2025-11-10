"""
Google OAuth Login Service
Handles Google OAuth2 for USER authentication (login)
This is SEPARATE from Google Calendar auth
"""

from google.auth.transport import requests
from google.oauth2 import id_token
from typing import Optional, Dict, Any
import httpx


class GoogleLoginService:
    """Google OAuth service for user login"""

    def __init__(self, client_id: str):
        self.client_id = client_id
        self.google_userinfo_url = "https://www.googleapis.com/oauth2/v3/userinfo"

    async def verify_google_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Verify Google ID token and extract user info

        Args:
            token: Google ID token from mobile app

        Returns:
            Dict with user info (email, name, sub) if valid, None if invalid
        """
        try:
            # Verify the token
            idinfo = id_token.verify_oauth2_token(
                token, requests.Request(), self.client_id
            )

            # Token is valid, extract user info
            return {
                "provider_user_id": idinfo["sub"],  # Google user ID
                "email": idinfo["email"],
                "display_name": idinfo.get("name", idinfo["email"]),
                "picture": idinfo.get("picture"),
                "email_verified": idinfo.get("email_verified", False),
            }
        except ValueError as e:
            print(f"Google token verification failed: {e}")
            return None

    async def get_user_info_from_access_token(
        self, access_token: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get user info from Google using access token
        Alternative method if ID token is not available

        Args:
            access_token: Google OAuth2 access token

        Returns:
            Dict with user info if valid, None if invalid
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    self.google_userinfo_url,
                    headers={"Authorization": f"Bearer {access_token}"},
                )

                if response.status_code == 200:
                    data = response.json()
                    return {
                        "provider_user_id": data["sub"],
                        "email": data["email"],
                        "display_name": data.get("name", data["email"]),
                        "picture": data.get("picture"),
                        "email_verified": data.get("email_verified", False),
                    }
                else:
                    print(f"Google userinfo failed: {response.status_code}")
                    return None
        except Exception as e:
            print(f"Google userinfo exception: {e}")
            return None


# Singleton instance
_google_login_service: Optional[GoogleLoginService] = None


def get_google_login_service() -> GoogleLoginService:
    """Get or create Google login service singleton"""
    global _google_login_service

    if _google_login_service is None:
        from app.config import settings
        # Use Google client ID from env (will need to add this)
        client_id = getattr(settings, "GOOGLE_CLIENT_ID", None)
        if not client_id:
            raise ValueError("GOOGLE_CLIENT_ID not configured in .env")

        _google_login_service = GoogleLoginService(client_id=client_id)

    return _google_login_service
