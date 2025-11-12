"""
Authentication Router
Handles O365 and Google OAuth2 Device Code Flow authentication
"""

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.services.o365_auth import get_auth_service
from app.services.google_auth import get_google_auth_service
from app.services.calendar_manager import get_calendar_manager
from app.services.event_logger import get_event_logger
from app.services.jwt_service import get_jwt_service

router = APIRouter()


class DeviceFlowResponse(BaseModel):
    """Response from initiating device flow"""
    user_code: str
    verification_uri: str
    expires_in: int
    interval: int
    message: str
    device_code: str


class AuthStatusRequest(BaseModel):
    """Request to check auth status"""
    device_code: str


class AuthStatusResponse(BaseModel):
    """Response with authentication status"""
    success: bool
    message: str
    user: Optional[str] = None
    error: Optional[str] = None
    error_description: Optional[str] = None


class AuthInfoResponse(BaseModel):
    """Current authentication info"""
    authenticated: bool
    user: Optional[str] = None


@router.post("/start", response_model=DeviceFlowResponse)
async def start_device_flow():
    """
    Start Device Code Flow

    Returns user_code and verification_uri for user to complete authentication
    """
    try:
        auth_service = get_auth_service()
        flow_info = auth_service.start_device_flow()

        return DeviceFlowResponse(**flow_info)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/status", response_model=AuthStatusResponse)
async def check_auth_status(request: AuthStatusRequest, authorization: Optional[str] = Header(None)):
    """
    Check if user has completed device flow authorization

    Call this endpoint periodically (every 5 seconds) to check if user
    has completed the authorization at verification_uri

    FIX v72: Added JWT authentication to support multi-user calendar auth
    """
    jwt_service = get_jwt_service()

    # FIX: Extract user_id from JWT token for multi-user support
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Auth Status] Checking O365 auth for user_id: {user_id}")
        else:
            print(f"[Auth Status] JWT verification failed, using default user_id")
    else:
        print(f"[Auth Status] No Authorization header, using default user_id")

    try:
        auth_service = get_auth_service()
        # FIX: Pass user_id to support multi-user auth
        result = auth_service.complete_device_flow(request.device_code, user_id=user_id)

        return AuthStatusResponse(**result)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/info")
async def get_auth_info(authorization: Optional[str] = Header(None)):
    """
    Get current authentication status for all providers

    Returns authentication status for both O365 and Google
    Requires JWT authentication via Authorization header
    """
    jwt_service = get_jwt_service()

    # Get user_id from JWT token
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Auth Info] Getting auth info for user_id: {user_id}")
        else:
            print(f"[Auth Info] JWT verification failed!")
    else:
        print(f"[Auth Info] No Authorization header, using default user_id")

    try:
        calendar_manager = get_calendar_manager()
        return calendar_manager.get_auth_info(user_id=user_id)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/logout")
async def logout():
    """
    Remove stored tokens and log out from all providers
    """
    try:
        o365_auth = get_auth_service()
        google_auth = get_google_auth_service()

        o365_auth.logout()
        google_auth.logout()

        return {
            "success": True,
            "message": "Successfully logged out from all providers"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/set-primary/{provider}")
async def set_primary_calendar(provider: str, is_primary: bool = True, authorization: Optional[str] = Header(None)):
    """
    Set a calendar provider as primary (exclusive - only one can be primary)

    Path Parameters:
    - provider: 'o365' or 'google'

    Query Parameters:
    - is_primary: Whether to set as primary (default: True)
    """
    logger = get_event_logger()
    jwt_service = get_jwt_service()

    # Get user_id from JWT token
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Auth] Set primary for user_id: {user_id}")
        else:
            print(f"[Auth] JWT verification failed!")
    else:
        print(f"[Auth] No Authorization header, using default user_id")

    try:
        o365_auth = get_auth_service()
        google_auth = get_google_auth_service()

        if provider == "o365":
            # Set O365 as primary and unset Google
            success_o365 = o365_auth.set_primary(is_primary, user_id)
            success_google = google_auth.set_primary(False, user_id)

            if success_o365:
                response = {
                    "success": True,
                    "message": f"Microsoft O365 {'set' if is_primary else 'unset'} as primary calendar"
                }
                # Log success
                logger.log_event(
                    event_type=f"Set Primary Calendar: {provider}",
                    method="POST",
                    path=f"/api/auth/set-primary/{provider}",
                    payload={"provider": provider, "is_primary": is_primary},
                    status_code=200,
                    response_body=response
                )
                return response
            else:
                error = "Not authenticated with O365 or failed to update"
                logger.log_event(
                    event_type=f"Set Primary Calendar: {provider}",
                    method="POST",
                    path=f"/api/auth/set-primary/{provider}",
                    payload={"provider": provider, "is_primary": is_primary},
                    status_code=400,
                    error=error
                )
                raise HTTPException(status_code=400, detail=error)

        elif provider == "google":
            # Set Google as primary and unset O365
            success_google = google_auth.set_primary(is_primary, user_id)
            success_o365 = o365_auth.set_primary(False, user_id)

            if success_google:
                response = {
                    "success": True,
                    "message": f"Google {'set' if is_primary else 'unset'} as primary calendar"
                }
                # Log success
                logger.log_event(
                    event_type=f"Set Primary Calendar: {provider}",
                    method="POST",
                    path=f"/api/auth/set-primary/{provider}",
                    payload={"provider": provider, "is_primary": is_primary},
                    status_code=200,
                    response_body=response
                )
                return response
            else:
                error = "Not authenticated with Google or failed to update"
                logger.log_event(
                    event_type=f"Set Primary Calendar: {provider}",
                    method="POST",
                    path=f"/api/auth/set-primary/{provider}",
                    payload={"provider": provider, "is_primary": is_primary},
                    status_code=400,
                    error=error
                )
                raise HTTPException(status_code=400, detail=error)

        else:
            error = f"Invalid provider: {provider}. Must be 'o365' or 'google'"
            logger.log_event(
                event_type=f"Set Primary Calendar: {provider}",
                method="POST",
                path=f"/api/auth/set-primary/{provider}",
                payload={"provider": provider, "is_primary": is_primary},
                status_code=400,
                error=error
            )
            raise HTTPException(status_code=400, detail=error)

    except HTTPException:
        raise
    except Exception as e:
        logger.log_event(
            event_type=f"Set Primary Calendar: {provider}",
            method="POST",
            path=f"/api/auth/set-primary/{provider}",
            payload={"provider": provider, "is_primary": is_primary},
            status_code=500,
            error=str(e)
        )
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Google OAuth2 Endpoints
# ============================================================================

@router.post("/google/start")
async def start_google_device_flow():
    """
    Start Google OAuth2 Device Code Flow

    Returns user_code and verification_url for user to complete authentication
    """
    try:
        auth_service = get_google_auth_service()
        result = auth_service.start_device_flow()

        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "Failed to start device flow")
            )

        return {
            "user_code": result["user_code"],
            "verification_uri": result["verification_url"],
            "device_code": result["device_code"],
            "expires_in": result["expires_in"],
            "interval": result.get("interval", 5),
            "message": f"Go to {result['verification_url']} and enter code: {result['user_code']}"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/google/status")
async def check_google_auth_status(request: AuthStatusRequest, authorization: Optional[str] = Header(None)):
    """
    Check if user has completed Google device flow authorization

    Call this endpoint periodically (every 5 seconds) to check if user
    has completed the authorization at verification_url

    FIX v72: Added JWT authentication to support multi-user calendar auth
    """
    jwt_service = get_jwt_service()

    # FIX: Extract user_id from JWT token for multi-user support
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Auth Status] Checking Google auth for user_id: {user_id}")
        else:
            print(f"[Auth Status] JWT verification failed, using default user_id")
    else:
        print(f"[Auth Status] No Authorization header, using default user_id")

    try:
        auth_service = get_google_auth_service()
        # FIX: Pass user_id to support multi-user auth
        result = auth_service.poll_for_token(request.device_code, user_id=user_id)

        if result.get("success"):
            return {
                "success": True,
                "authenticated": True,
                "user": result.get("user"),
                "message": result.get("message", "Successfully authenticated")
            }
        else:
            error_type = result.get("error", "unknown")

            if error_type == "authorization_pending":
                return {
                    "success": False,
                    "message": "User hasn't completed authorization yet",
                    "error": "authorization_pending"
                }
            else:
                return {
                    "success": False,
                    "message": result.get("message", "Authentication failed"),
                    "error": error_type
                }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/google/logout")
async def logout_google():
    """
    Remove stored Google tokens and log out
    """
    try:
        auth_service = get_google_auth_service()
        auth_service.logout()

        return {
            "success": True,
            "message": "Successfully logged out from Google"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Universal Device Flow Endpoint (for adding new calendar accounts)
# ============================================================================

@router.post("/device-flow/start")
async def start_universal_device_flow(provider: str, authorization: Optional[str] = Header(None)):
    """
    Start OAuth Device Flow for a specific provider

    Query Parameters:
    - provider: 'o365' or 'google'

    Returns device_code, user_code, and verification_url for user authentication

    FIX v72: Added JWT authentication to support multi-user calendar auth
    """
    jwt_service = get_jwt_service()

    # FIX: Extract user_id from JWT token for multi-user support
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Device Flow] Starting flow for user_id: {user_id}, provider: {provider}")
        else:
            print(f"[Device Flow] JWT verification failed, using default user_id")
    else:
        print(f"[Device Flow] No Authorization header, using default user_id")

    try:
        if provider == "o365":
            auth_service = get_auth_service()
            # FIX: Pass user_id to support multi-user auth
            flow_info = auth_service.start_device_flow(user_id=user_id)

            return {
                "success": True,
                "device_code": flow_info["device_code"],
                "user_code": flow_info["user_code"],
                "verification_url": flow_info["verification_uri"],
                "expires_in": flow_info["expires_in"],
                "interval": flow_info.get("interval", 5),
                "message": f"Go to {flow_info['verification_uri']} and enter code: {flow_info['user_code']}"
            }

        elif provider == "google":
            auth_service = get_google_auth_service()
            # FIX: Pass user_id to support multi-user auth
            result = auth_service.start_device_flow(user_id=user_id)

            if not result.get("success"):
                raise HTTPException(
                    status_code=500,
                    detail=result.get("error", "Failed to start device flow")
                )

            return {
                "success": True,
                "device_code": result["device_code"],
                "user_code": result["user_code"],
                "verification_url": result["verification_url"],
                "expires_in": result["expires_in"],
                "interval": result.get("interval", 5),
                "message": f"Go to {result['verification_url']} and enter code: {result['user_code']}"
            }

        else:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid provider: {provider}. Must be 'o365' or 'google'"
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# USER LOGIN/AUTHENTICATION (Multi-User Support)
# ============================================================================

from fastapi import Header

class GoogleUserLoginRequest(BaseModel):
    """Google OAuth user login request"""
    id_token: str
    device_id: Optional[str] = None
    device_name: Optional[str] = None


class UserLoginResponse(BaseModel):
    """User login response with JWT token"""
    success: bool
    jwt_token: str
    user_id: str
    email: str
    display_name: str
    message: str


class CurrentUserResponse(BaseModel):
    """Current user info"""
    user_id: str
    email: str
    display_name: str
    provider: str


@router.post("/user/login/google", response_model=UserLoginResponse)
async def user_login_google(request: GoogleUserLoginRequest):
    """User login with Google OAuth"""
    from app.services.google_login import get_google_login_service
    from app.services.user_db import get_user_db_service
    from app.services.jwt_service import get_jwt_service

    google_service = get_google_login_service()
    user_db = get_user_db_service()
    jwt_service = get_jwt_service()

    await user_db.connect()

    try:
        google_user_info = await google_service.verify_google_token(request.id_token)

        if not google_user_info:
            raise HTTPException(status_code=401, detail="Invalid Google token")

        # Check if user already exists with this Google account
        existing_user = await user_db.get_user_by_provider(
            provider="google",
            provider_user_id=google_user_info["provider_user_id"]
        )

        if existing_user:
            user = existing_user
        else:
            # Check if user exists with same email (from another provider)
            user_by_email = await user_db.get_user_by_email(google_user_info["email"])

            if user_by_email:
                # User exists with another provider (e.g., Microsoft)
                # Use the existing user account
                print(f"ℹ️ User {google_user_info['email']} logging in with Google, but already has account with provider: {user_by_email['provider']}")
                user = user_by_email
            else:
                # Create new user
                user = await user_db.create_user(
                    email=google_user_info["email"],
                    display_name=google_user_info["display_name"],
                    provider="google",
                    provider_user_id=google_user_info["provider_user_id"]
                )

        jwt_token, expires_at = jwt_service.create_access_token(
            user_id=user["id"],
            email=user["email"],
            extra_data={"provider": "google"}
        )

        return UserLoginResponse(
            success=True,
            jwt_token=jwt_token,
            user_id=str(user["id"]),  # Convert UUID to string
            email=user["email"],
            display_name=user["display_name"],
            message=f"Welcome {user['display_name']}!"
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Google user login error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")


@router.get("/user/me", response_model=CurrentUserResponse)
async def get_current_user_info(authorization: Optional[str] = Header(None)):
    """Get current user info from JWT token"""
    from app.services.jwt_service import get_jwt_service
    from app.services.user_db import get_user_db_service

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

    jwt_token = authorization.replace("Bearer ", "")
    jwt_service = get_jwt_service()
    user_db = get_user_db_service()

    await user_db.connect()

    try:
        payload = jwt_service.verify_token(jwt_token)
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        user_id = payload.get("sub")
        user = await user_db.get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        return CurrentUserResponse(
            user_id=str(user["id"]),  # FIX: Explicit UUID to string conversion
            email=user["email"],
            display_name=user["display_name"],
            provider=user["provider"]
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Get current user error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get user info: {str(e)}")


# ============================================================================
# Microsoft OAuth2 User Login
# ============================================================================

class MicrosoftUserLoginRequest(BaseModel):
    """Microsoft OAuth user login request"""
    id_token: Optional[str] = None
    access_token: str
    device_id: Optional[str] = None
    device_name: Optional[str] = None


@router.post("/user/login/microsoft", response_model=UserLoginResponse)
async def user_login_microsoft(request: MicrosoftUserLoginRequest):
    """User login with Microsoft OAuth"""
    from app.services.microsoft_login import get_microsoft_login_service
    from app.services.user_db import get_user_db_service
    from app.services.jwt_service import get_jwt_service

    microsoft_service = get_microsoft_login_service()
    user_db = get_user_db_service()
    jwt_service = get_jwt_service()

    await user_db.connect()

    try:
        # Verify Microsoft access token and get user info
        microsoft_user_info = await microsoft_service.verify_microsoft_token(request.access_token)

        if not microsoft_user_info:
            raise HTTPException(status_code=401, detail="Invalid Microsoft token")

        # Check if user already exists with this Microsoft account
        existing_user = await user_db.get_user_by_provider(
            provider="microsoft",
            provider_user_id=microsoft_user_info["provider_user_id"]
        )

        if existing_user:
            user = existing_user
        else:
            # Check if user exists with same email (from another provider)
            user_by_email = await user_db.get_user_by_email(microsoft_user_info["email"])

            if user_by_email:
                # User exists with another provider (e.g., Google)
                # Use the existing user account
                print(f"ℹ️ User {microsoft_user_info['email']} logging in with Microsoft, but already has account with provider: {user_by_email['provider']}")
                user = user_by_email
            else:
                # Create new user
                user = await user_db.create_user(
                    email=microsoft_user_info["email"],
                    display_name=microsoft_user_info["display_name"],
                    provider="microsoft",
                    provider_user_id=microsoft_user_info["provider_user_id"]
                )

        # Generate JWT token for our system
        jwt_token, expires_at = jwt_service.create_access_token(
            user_id=user["id"],
            email=user["email"],
            extra_data={"provider": "microsoft"}
        )

        return UserLoginResponse(
            success=True,
            jwt_token=jwt_token,
            user_id=str(user["id"]),  # Convert UUID to string
            email=user["email"],
            display_name=user["display_name"],
            message=f"Welcome {user['display_name']}!"
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Microsoft user login error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")
