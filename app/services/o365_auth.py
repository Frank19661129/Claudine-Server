"""
Office 365 Authentication Service
Implements Device Code Flow voor eenvoudige gebruikersauthenticatie
"""

import msal
import json
from typing import Optional, Dict, Any
from cryptography.fernet import Fernet
from pathlib import Path
from app.config import settings
from .user_settings_db import get_settings_db


class O365AuthService:
    """Handles Office 365 authentication using Device Code Flow"""

    def __init__(self):
        self.client_id = settings.MS_CLIENT_ID
        self.authority = settings.AZURE_AUTHORITY
        self.scopes = settings.SCOPES

        # Initialize MSAL PublicClientApplication
        self.app = msal.PublicClientApplication(
            client_id=self.client_id,
            authority=self.authority
        )

        # Token storage - changed to support multi-user like Google auth
        self.token_file = Path("/app/data/o365_tokens.enc")
        self.token_file.parent.mkdir(parents=True, exist_ok=True)

        # Encryption
        self._init_encryption()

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
        Start device code flow

        Args:
            user_id: User identifier for multi-user support

        Returns:
            dict met user_code, verification_uri en expiry info
        """
        flow = self.app.initiate_device_flow(scopes=self.scopes)

        if "error" in flow:
            raise Exception(f"Device flow error: {flow.get('error_description', flow['error'])}")

        return {
            "user_code": flow["user_code"],
            "device_code": flow["device_code"],
            "verification_uri": flow["verification_uri"],
            "expires_in": flow["expires_in"],
            "interval": flow["interval"],
            "message": flow["message"]
        }

    def complete_device_flow(self, device_code: str, user_id: str = "default") -> Dict[str, Any]:
        """
        Complete device flow en verkrijg access token

        Args:
            device_code: Device code from start_device_flow
            user_id: User identifier for multi-user support

        Returns:
            Token info of error
        """
        # Reconstruct flow
        flow = {"device_code": device_code}

        result = self.app.acquire_token_by_device_flow(flow)

        if "error" in result:
            return {
                "success": False,
                "error": result.get("error"),
                "error_description": result.get("error_description", "Unknown error")
            }

        # Save tokens with user_id
        self._save_tokens(user_id, result)

        return {
            "success": True,
            "message": "Successfully authenticated with Office 365",
            "user": result.get("id_token_claims", {}).get("preferred_username", "Unknown")
        }

    def get_access_token(self, user_id: str = "default") -> Optional[str]:
        """
        Get valid access token (refresh if needed)

        Args:
            user_id: User identifier for multi-user support

        Returns:
            Access token or None
        """
        # Load tokens for this specific user
        tokens = self._load_tokens(user_id)
        if not tokens:
            return None

        # Return the access token (refresh logic handled separately)
        return tokens.get("access_token")

    def is_authenticated(self, user_id: str = "default") -> bool:
        """Check if user is authenticated"""
        return self.get_access_token(user_id) is not None

    def get_user_info(self, user_id: str = "default") -> Optional[Dict[str, Any]]:
        """Get authenticated user info"""
        tokens = self._load_tokens(user_id)
        if not tokens:
            return None

        # Get isPrimary from persistent database instead of token file
        settings_db = get_settings_db()
        primary_provider = settings_db.get_primary_provider(user_id)
        is_primary = (primary_provider == "o365")

        return {
            "authenticated": True,
            "user": tokens.get("user", "unknown"),
            "provider": "o365",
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
                return settings_db.set_primary_provider(user_id, "o365")
            else:
                # If setting to False, clear primary (set to None or don't change)
                # Only clear if we are currently primary
                current_primary = settings_db.get_primary_provider(user_id)
                if current_primary == "o365":
                    # Set to empty string to indicate no primary
                    return settings_db.set_primary_provider(user_id, "")
                return True

        except Exception as e:
            print(f"Error setting primary: {e}")
            return False

    def logout(self, user_id: str = "default") -> bool:
        """Remove stored tokens for specific user"""
        if not self.token_file.exists():
            return True

        try:
            # Load all tokens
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

    def _save_tokens(self, user_id: str, token_response: Dict[str, Any]):
        """Save encrypted tokens to disk for specific user"""
        try:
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
                "access_token": token_response.get("access_token"),
                "refresh_token": token_response.get("refresh_token"),
                "id_token": token_response.get("id_token"),
                "expires_in": token_response.get("expires_in"),
                "user": token_response.get("id_token_claims", {}).get("preferred_username", "Unknown")
            }

            # Encrypt and save
            json_data = json.dumps(tokens_data)
            encrypted = self.cipher.encrypt(json_data.encode())
            self.token_file.write_bytes(encrypted)

        except Exception as e:
            print(f"Error saving tokens: {e}")

    def _load_tokens(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Load encrypted tokens from disk for specific user"""
        try:
            if not self.token_file.exists():
                print(f"[O365 Auth] Token file does not exist for user_id: {user_id}")
                return None

            encrypted = self.token_file.read_bytes()
            decrypted = self.cipher.decrypt(encrypted)
            tokens_data = json.loads(decrypted.decode())

            user_tokens = tokens_data.get(user_id)
            if user_tokens:
                print(f"[O365 Auth] Successfully loaded tokens for user_id: {user_id}")
            else:
                print(f"[O365 Auth] No tokens found for user_id: {user_id}")
                print(f"[O365 Auth] Available user_ids in token file: {list(tokens_data.keys())}")

            return user_tokens

        except Exception as e:
            import traceback
            print(f"[O365 Auth] Error loading tokens for user_id '{user_id}': {e}")
            print(f"[O365 Auth] Traceback: {traceback.format_exc()}")
            return None

    def refresh_access_token(self, user_id: str = "default") -> bool:
        """
        Refresh access token using refresh token

        Args:
            user_id: User identifier

        Returns:
            True if refresh succeeded, False otherwise
        """
        tokens = self._load_tokens(user_id)
        if not tokens or not tokens.get("refresh_token"):
            return False

        try:
            # Use MSAL to refresh token
            result = self.app.acquire_token_by_refresh_token(
                refresh_token=tokens["refresh_token"],
                scopes=self.scopes
            )

            if result and "access_token" in result:
                self._save_tokens(user_id, result)
                return True

        except Exception as e:
            print(f"Token refresh failed: {e}")

        return False


# Singleton instance
_auth_service: Optional[O365AuthService] = None


def get_auth_service() -> O365AuthService:
    """Get singleton auth service instance"""
    global _auth_service
    if _auth_service is None:
        _auth_service = O365AuthService()
    return _auth_service
