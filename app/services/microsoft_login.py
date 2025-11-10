"""
Microsoft OAuth Login Service
Handles Microsoft OAuth2 for USER authentication (login)
This is SEPARATE from O365 Calendar auth
"""

from typing import Optional, Dict, Any
import httpx
from msal import ConfidentialClientApplication


class MicrosoftLoginService:
    """Microsoft OAuth service for user login"""

    def __init__(self, client_id: str, client_secret: str, tenant_id: str = "common"):
        self.client_id = client_id
        self.client_secret = client_secret
        self.tenant_id = tenant_id
        self.authority = f"https://login.microsoftonline.com/{tenant_id}"
        self.graph_userinfo_url = "https://graph.microsoft.com/v1.0/me"
        
    async def verify_microsoft_token(self, access_token: str) -> Optional[Dict[str, Any]]:
        """
        Verify Microsoft access token and extract user info
        
        Args:
            access_token: Microsoft OAuth2 access token from mobile app
            
        Returns:
            Dict with user info (email, name, id) if valid, None if invalid
        """
        try:
            # Get user info from Microsoft Graph API
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    self.graph_userinfo_url,
                    headers={"Authorization": f"Bearer {access_token}"},
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return {
                        "provider_user_id": data["id"],  # Microsoft user ID
                        "email": data.get("mail") or data.get("userPrincipalName"),
                        "display_name": data.get("displayName", data.get("userPrincipalName")),
                        "email_verified": True,  # Microsoft accounts are verified
                    }
                else:
                    print(f"Microsoft userinfo failed: {response.status_code} - {response.text}")
                    return None
        except Exception as e:
            print(f"Microsoft token verification failed: {e}")
            return None

    async def verify_microsoft_id_token(self, id_token: str) -> Optional[Dict[str, Any]]:
        """
        Verify Microsoft ID token (JWT)
        
        Args:
            id_token: Microsoft ID token from mobile app
            
        Returns:
            Dict with user info if valid, None if invalid
        """
        try:
            # For ID token verification, we would need to validate the JWT signature
            # For now, we'll use the access token method above
            # In production, implement proper JWT verification with Microsoft's public keys
            print("Warning: ID token verification not fully implemented, use access token instead")
            return None
        except Exception as e:
            print(f"Microsoft ID token verification failed: {e}")
            return None


# Singleton instance
_microsoft_login_service: Optional[MicrosoftLoginService] = None


def get_microsoft_login_service() -> MicrosoftLoginService:
    """Get or create Microsoft login service singleton"""
    global _microsoft_login_service
    
    if _microsoft_login_service is None:
        from app.config import settings
        client_id = getattr(settings, "AZURE_CLIENT_ID", None)
        tenant_id = getattr(settings, "AZURE_TENANT_ID", "common")
        
        if not client_id:
            raise ValueError("AZURE_CLIENT_ID not configured in .env")
        
        # For user login, we might not need client_secret if using public client flow
        # But include it anyway in case we need it
        client_secret = getattr(settings, "AZURE_CLIENT_SECRET", "")
        
        _microsoft_login_service = MicrosoftLoginService(
            client_id=client_id,
            client_secret=client_secret,
            tenant_id=tenant_id
        )
    
    return _microsoft_login_service
