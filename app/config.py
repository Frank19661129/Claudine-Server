"""
Configuration for Claudine Server
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # Azure AD / O365 Configuration
    AZURE_CLIENT_ID: str = "PLACEHOLDER"  # Te vervangen na Azure app registratie
    AZURE_TENANT_ID: str = "common"  # "common" = multi-tenant (persoonlijk + werk accounts)
    AZURE_AUTHORITY: str = "https://login.microsoftonline.com/common"

    # Microsoft Graph API
    GRAPH_API_ENDPOINT: str = "https://graph.microsoft.com/v1.0"
    SCOPES: list[str] = [
        "User.Read",  # Basic user info
        "Calendars.ReadWrite"  # Calendar access
        # Note: offline_access wordt automatisch door MSAL toegevoegd
    ]

    # Google OAuth2 / Calendar Configuration
    GOOGLE_CLIENT_ID: str = "PLACEHOLDER"  # Google Cloud Console OAuth2 Client ID
    GOOGLE_CLIENT_SECRET: str = "PLACEHOLDER"  # Google Cloud Console OAuth2 Client Secret
    GOOGLE_PROJECT_ID: str = "PLACEHOLDER"  # Google Cloud Project ID

    # Google Calendar API
    GOOGLE_CALENDAR_SCOPES: list[str] = [
        "https://www.googleapis.com/auth/calendar",  # Full calendar access
        "https://www.googleapis.com/auth/userinfo.email",  # Email for identification
    ]

    # Token encryption key (generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
    TOKEN_ENCRYPTION_KEY: str = "PLACEHOLDER"  # Te genereren bij eerste setup

    # Claude AI Configuration
    CLAUDE_API_KEY: str = "PLACEHOLDER"  # Anthropic API key for natural language processing

    # Database
    DATABASE_URL: str = "postgresql://claudine:claudine@claudine-server-db:5432/claudine_notes"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
