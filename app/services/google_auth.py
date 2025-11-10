"""
Google OAuth2 Authentication Service
Handles Google OAuth2 Device Flow for Calendar API access
"""

import httpx
import json
from typing import Optional, Dict, Any
from pathlib import Path
from cryptography.fernet import Fernet
from app.config import settings
from .user_settings_db import get_settings_db


class GoogleAuthService:
    """Handles Google OAuth2 authentication with Device Flow"""

    def __init__(self):
        self.client_id = settings.GOOGLE_CLIENT_ID
        self.client_secret = settings.GOOGLE_CLIENT_SECRET
        self.scopes = settings.GOOGLE_CALENDAR_SCOPES
        self.token_file = Path("/app/data/google_tokens.enc")
        self.token_file.parent.mkdir(parents=True, exist_ok=True)

        # Token encryption
        self._init_encryption()

        # OAuth2 endpoints
        self.device_code_url = "https://oauth2.googleapis.com/device/code"
        self.token_url = "https://oauth2.googleapis.com/token"
        self.userinfo_url = "https://www.googleapis.com/oauth2/v1/userinfo"

    def _init_encryption(self):
        """Initialize encryption for token storage"""
        key = settings.TOKEN_ENCRYPTION_KEY

        if key == "PLACEHOLDER":
            # Generate a new key for development
            self.cipher = Fernet(Fernet.generate_key())
            print("⚠️  WARNING: Using auto-generated encryption key. Set TOKEN_ENCRYPTION_KEY in production!")
        else:
            self.cipher = Fernet(key.encode())

    def start_device_flow(self, user_id: str = "default") -> Dict[str, Any]:
        """
        Start Google OAuth2 Device Flow

        Returns:
            dict with device_code, user_code, verification_url, expires_in
        """
        try:
            response = httpx.post(
                self.device_code_url,
                data={
                    "client_id": self.client_id,
                    "scope": " ".join(self.scopes),
                },
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "device_code": data["device_code"],
                    "user_code": data["user_code"],
                    "verification_url": data["verification_url"],
                    "expires_in": data["expires_in"],
                    "interval": data.get("interval", 5),  # Polling interval
                }
            else:
                return {
                    "success": False,
                    "error": f"Device flow failed: {response.status_code}",
                    "details": response.text
                }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to start device flow: {str(e)}"
            }

    def poll_for_token(self, device_code: str, user_id: str = "default") -> Dict[str, Any]:
        """
        Poll for access token using device_code

        Returns:
            dict with success status and token info or error
        """
        try:
            print(f"[Google Auth] Polling for token with device_code: {device_code[:20]}...")
            response = httpx.post(
                self.token_url,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "device_code": device_code,
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                },
                timeout=10.0
            )

            print(f"[Google Auth] Response status: {response.status_code}")
            print(f"[Google Auth] Response body: {response.text}")

            if response.status_code == 200:
                token_data = response.json()

                # Get user info
                user_email = self._get_user_email(token_data["access_token"])

                # Save tokens (encrypted)
                self._save_tokens(
                    user_id=user_id,
                    access_token=token_data["access_token"],
                    refresh_token=token_data.get("refresh_token"),
                    expires_in=token_data.get("expires_in", 3600),
                    user_email=user_email
                )

                return {
                    "success": True,
                    "authenticated": True,
                    "user": user_email,
                    "message": "Successfully authenticated with Google"
                }
            else:
                error_data = response.json()
                error_type = error_data.get("error", "unknown")
                error_desc = error_data.get("error_description", "No description")

                print(f"[Google Auth] Error type: {error_type}")
                print(f"[Google Auth] Error description: {error_desc}")
                print(f"[Google Auth] Full error data: {error_data}")

                if error_type == "authorization_pending":
                    return {
                        "success": False,
                        "error": "authorization_pending",
                        "message": "User hasn't completed authorization yet"
                    }
                elif error_type == "slow_down":
                    return {
                        "success": False,
                        "error": "slow_down",
                        "message": "Polling too frequently"
                    }
                elif error_type == "expired_token":
                    return {
                        "success": False,
                        "error": "expired_token",
                        "message": "Device code expired"
                    }
                elif error_type == "access_denied":
                    return {
                        "success": False,
                        "error": "access_denied",
                        "message": "User denied access"
                    }
                else:
                    return {
                        "success": False,
                        "error": error_type,
                        "message": error_desc,
                        "full_error": error_data
                    }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to poll for token: {str(e)}"
            }

    def _get_user_email(self, access_token: str) -> str:
        """Get user email from Google userinfo endpoint"""
        try:
            response = httpx.get(
                self.userinfo_url,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=5.0
            )
            if response.status_code == 200:
                return response.json().get("email", "unknown@google.com")
        except:
            pass
        return "unknown@google.com"

    def _save_tokens(
        self,
        user_id: str,
        access_token: str,
        refresh_token: Optional[str],
        expires_in: int,
        user_email: str
    ):
        """Save tokens to encrypted file"""
        # Load existing tokens
        tokens_data = {}
        if self.token_file.exists():
            try:
                encrypted_data = self.token_file.read_bytes()
                decrypted_data = self.cipher.decrypt(encrypted_data)
                tokens_data = json.loads(decrypted_data)
            except:
                pass

        # Update user tokens
        tokens_data[user_id] = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": expires_in,
            "user_email": user_email
        }

        # Encrypt and save
        json_data = json.dumps(tokens_data)
        encrypted_data = self.cipher.encrypt(json_data.encode())
        self.token_file.write_bytes(encrypted_data)

    def _load_tokens(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Load tokens from encrypted file"""
        if not self.token_file.exists():
            return None

        try:
            encrypted_data = self.token_file.read_bytes()
            decrypted_data = self.cipher.decrypt(encrypted_data)
            tokens_data = json.loads(decrypted_data)
            return tokens_data.get(user_id)
        except:
            return None

    def get_access_token(self, user_id: str = "default") -> Optional[str]:
        """
        Get valid access token (auto-refresh if needed)

        Returns:
            access_token string or None if not authenticated
        """
        tokens = self._load_tokens(user_id)
        if not tokens:
            return None

        # TODO: Implement token refresh logic
        # For now, just return the token (tokens don't expire immediately)
        return tokens.get("access_token")

    def refresh_access_token(self, user_id: str = "default") -> bool:
        """
        Refresh access token using refresh token

        Returns:
            True if refresh succeeded, False otherwise
        """
        tokens = self._load_tokens(user_id)
        if not tokens or not tokens.get("refresh_token"):
            return False

        try:
            response = httpx.post(
                self.token_url,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": tokens["refresh_token"],
                    "grant_type": "refresh_token",
                },
                timeout=10.0
            )

            if response.status_code == 200:
                token_data = response.json()

                # Update tokens (keep existing refresh_token if not returned)
                self._save_tokens(
                    user_id=user_id,
                    access_token=token_data["access_token"],
                    refresh_token=token_data.get("refresh_token", tokens["refresh_token"]),
                    expires_in=token_data.get("expires_in", 3600),
                    user_email=tokens.get("user_email", "unknown@google.com")
                )
                return True

        except Exception as e:
            print(f"Token refresh failed: {e}")

        return False

    def is_authenticated(self, user_id: str = "default") -> bool:
        """Check if user has valid tokens"""
        tokens = self._load_tokens(user_id)
        return tokens is not None and "access_token" in tokens

    def get_user_info(self, user_id: str = "default") -> Optional[Dict[str, Any]]:
        """Get authenticated user info"""
        tokens = self._load_tokens(user_id)
        if not tokens:
            return None

        # Get isPrimary from persistent database instead of token file
        settings_db = get_settings_db()
        primary_provider = settings_db.get_primary_provider(user_id)
        is_primary = (primary_provider == "google")

        return {
            "authenticated": True,
            "user": tokens.get("user_email", "unknown"),
            "provider": "google",
            "isPrimary": is_primary
        }

    def set_primary(self, is_primary: bool, user_id: str = "default") -> bool:
        """
        Set this provider as primary for the user

        Args:
            is_primary: Whether this is the primary provider
            user_id: User identifier

        Returns:
            True if successful, False otherwise
        """
        try:
            # Verify user is authenticated
            tokens = self._load_tokens(user_id)
            if not tokens:
                return False

            # Store in persistent database
            settings_db = get_settings_db()
            if is_primary:
                return settings_db.set_primary_provider(user_id, "google")
            else:
                # If setting to False, clear primary (set to None or don't change)
                # Only clear if we are currently primary
                current_primary = settings_db.get_primary_provider(user_id)
                if current_primary == "google":
                    # Set to empty string to indicate no primary
                    return settings_db.set_primary_provider(user_id, "")
                return True

        except Exception as e:
            print(f"Error setting primary: {e}")
            return False

    def logout(self, user_id: str = "default") -> bool:
        """Remove stored tokens for user"""
        if not self.token_file.exists():
            return True

        try:
            encrypted_data = self.token_file.read_bytes()
            decrypted_data = self.cipher.decrypt(encrypted_data)
            tokens_data = json.loads(decrypted_data)

            # Remove user tokens
            if user_id in tokens_data:
                del tokens_data[user_id]

            # Save updated data
            if tokens_data:
                json_data = json.dumps(tokens_data)
                encrypted_data = self.cipher.encrypt(json_data.encode())
                self.token_file.write_bytes(encrypted_data)
            else:
                # No more tokens, delete file
                self.token_file.unlink()

            return True
        except:
            return False


# Singleton instance
_google_auth_service: Optional[GoogleAuthService] = None


def get_google_auth_service() -> GoogleAuthService:
    """Get singleton Google auth service instance"""
    global _google_auth_service
    if _google_auth_service is None:
        _google_auth_service = GoogleAuthService()
    return _google_auth_service
