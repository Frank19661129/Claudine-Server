"""
Calendar API Routes
Supports both O365 and Google Calendar via unified CalendarManager
"""

from fastapi import APIRouter, HTTPException, Request, Header
from app.models.calendar import CalendarEventCreate, CalendarEventResponse, VoiceCommandRequest
from app.services.calendar_manager import get_calendar_manager, CalendarProvider
from app.services.event_logger import get_event_logger
from app.services.transaction_log_db import get_transaction_log_db
from app.services.synonym_manager import get_synonym_manager
from datetime import datetime, timedelta
from typing import Optional

router = APIRouter()


def _parse_provider_synonym(provider: Optional[str], user_id: str = "default") -> Optional[CalendarProvider]:
    """
    Helper function to parse provider with synonym support

    Priority:
    1. Check learned synonyms (user-defined)
    2. Check built-in synonyms
    3. Raise error if unknown
    """
    if not provider:
        return None

    provider_lower = provider.lower().strip()

    # First check learned synonyms
    synonym_manager = get_synonym_manager()
    learned_target = synonym_manager.resolve_synonym(provider_lower, user_id)

    if learned_target:
        # Map learned target to CalendarProvider
        if learned_target == "both":
            return None  # Use ALL providers
        elif learned_target in ["o365", "google"]:
            return CalendarProvider(learned_target)

    # Built-in synonym mapping
    provider_synonyms = {
        # O365 synonyms
        "o365": "o365",
        "office365": "o365",
        "office 365": "o365",
        "outlook": "o365",
        "microsoft": "o365",
        # Google synonyms
        "google": "google",
        "gmail": "google",
        "gcal": "google",
        # Special cases - use ALL providers
        "madano": None,  # None = use ALL providers
        "all": None,
        "both": None,
        "alle": None,  # Dutch: all
        "alles": None,  # Dutch: all/everything
        "al mijn": None,  # Dutch: all my
        "allemaal": None,  # Dutch: all of them
        "beide": None,  # Dutch: both
    }

    if provider_lower in provider_synonyms:
        normalized = provider_synonyms[provider_lower]
        if normalized:
            return CalendarProvider(normalized)
        return None  # Use all providers
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown provider: {provider}. Supported: o365, outlook, google, gmail, madano, all"
        )


@router.post("/create", response_model=CalendarEventResponse)
async def create_calendar_event(event: CalendarEventCreate, request: Request, provider: Optional[str] = None, authorization: Optional[str] = Header(None)):
    """
    Maak een nieuwe afspraak in Calendar (O365 of Google)
    Provider wordt auto-detected als niet gespecificeerd
    """
    from app.services.jwt_service import get_jwt_service

    logger = get_event_logger()
    calendar_manager = get_calendar_manager()
    jwt_service = get_jwt_service()

    # Get user_id from JWT token
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Calendar Create] Extracted user_id from JWT: {user_id}")

    # Log incoming request
    payload = {
        "title": event.title,
        "start": event.start.isoformat() if event.start else None,
        "end": event.end.isoformat() if event.end else None,
        "location": event.location,
        "description": event.description,
        "provider": provider,
    }

    # Parse provider with synonym support
    calendar_provider = _parse_provider_synonym(provider, user_id)

    # Create event via CalendarManager (FIX: Pass user_id for multi-user support)
    result = calendar_manager.create_event(
        title=event.title,
        start=event.start,
        end=event.end,
        description=event.description,
        location=event.location,
        provider=calendar_provider,
        user_id=user_id
    )

    if not result.get("success"):
        # Log error to database
        db = get_transaction_log_db()
        status_code = 401 if "authenticated" in result.get("error", "").lower() else 500
        db.insert_log(
            timestamp=datetime.now(),
            event_type="Calendar Event Create",
            method="POST",
            path="/api/calendar/create",
            payload=payload,
            status_code=status_code,
            error=result.get("error", "Failed to create event")
        )

        raise HTTPException(
            status_code=401 if "authenticated" in result.get("error", "").lower() else 500,
            detail=result.get("error", "Failed to create event")
        )

    response = CalendarEventResponse(
        success=True,
        event_id=result.get("event_id"),
        title=result.get("title"),
        start=result.get("start"),
        end=result.get("end"),
        message=result.get("message"),
        o365_link=result.get("webLink")
    )

    # Log success to database
    db = get_transaction_log_db()
    db.insert_log(
        timestamp=datetime.now(),
        event_type=f"Calendar Event Create",
        method="POST",
        path="/api/calendar/create",
        payload=payload,
        status_code=200,
        response_body={
            "success": response.success,
            "event_id": response.event_id,
            "title": response.title,
            "message": response.message
        }
    )

    return response


@router.post("/create-from-voice")
async def create_from_voice_command(request: VoiceCommandRequest, authorization: Optional[str] = Header(None)):
    """
    Verwerk natuurlijke taal opdracht van Voice app met Claude AI

    Deze endpoint gebruikt Claude AI om natuurlijke taal te interpreteren
    en voert vervolgens de juiste actie uit (calendar create, set primary, etc.)

    Requires JWT authentication via Authorization header
    """
    from app.services.claude_ai import get_claude_service
    from app.services.user_settings_db import get_settings_db
    from app.services.relative_time_parser import get_relative_time_parser
    from app.services.jwt_service import get_jwt_service

    logger = get_event_logger()
    claude_service = get_claude_service()
    calendar_manager = get_calendar_manager()
    settings_db = get_settings_db()
    db = get_transaction_log_db()
    relative_time_parser = get_relative_time_parser()
    jwt_service = get_jwt_service()

    # Get user_id from JWT token
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[Auth] Extracted user_id from JWT: {user_id}")
        else:
            print(f"[Auth] JWT verification failed!")
    else:
        print(f"[Auth] No Authorization header, using default user_id")

    # Get user's primary provider setting
    primary_provider = settings_db.get_primary_provider(user_id)
    print(f"[Settings] Primary provider for {user_id}: {primary_provider}")

    # Preprocess command to convert relative times to absolute times
    # This happens BEFORE Claude AI processing
    processed_command, was_modified = relative_time_parser.preprocess_command(
        request.command,
        datetime.now()
    )

    if was_modified:
        print(f"[Preprocessing] Original: {request.command}")
        print(f"[Preprocessing] Processed: {processed_command}")

    # Log incoming request
    payload = {
        "command": request.command,
        "processed_command": processed_command if was_modified else None,
        "location": getattr(request, 'location', None),
    }

    # Process command with Claude AI (using preprocessed command)
    ai_result = claude_service.process_voice_command(
        command=processed_command,  # Use preprocessed command
        user_location=getattr(request, 'location', None),
        primary_provider=primary_provider
    )

    # Handle different action types
    if ai_result["action"] == "calendar_create":
        # Extract calendar data from AI response
        data = ai_result["data"]

        # Use smart time parser to correct ambiguous times
        from app.services.time_parser import get_time_parser
        time_parser = get_time_parser()

        # Parse datetime with smart correction
        try:
            date_str = data.get("date", "")
            time_str = data.get("time", "09:00")

            # If no date provided, use today
            if not date_str or date_str.strip() == "":
                date_str = datetime.now().strftime("%Y-%m-%d")
                print(f"[Time Parser] No date provided, using today: {date_str}")

            # Convert relative dates like [morgen], [vandaag], [overmorgen] to actual dates
            if date_str.startswith("[") and date_str.endswith("]"):
                relative_date = date_str[1:-1].lower()  # Remove brackets
                today = datetime.now()

                if relative_date == "vandaag":
                    date_str = today.strftime("%Y-%m-%d")
                elif relative_date == "morgen":
                    date_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
                elif relative_date == "overmorgen":
                    date_str = (today + timedelta(days=2)).strftime("%Y-%m-%d")
                elif relative_date == "gisteren":
                    date_str = (today - timedelta(days=1)).strftime("%Y-%m-%d")
                else:
                    # Unknown relative date, use today
                    date_str = today.strftime("%Y-%m-%d")

                print(f"[Time Parser] Converted relative date '{relative_date}' to: {date_str}")

            # Correct the time based on context and current time
            corrected_time = time_parser.parse_and_correct_time(
                original_command=request.command,
                claude_time=time_str,
                current_time=datetime.now()
            )

            datetime_str = f"{date_str} {corrected_time}"
            print(f"[Time Parser] Parsing: {datetime_str}")
            start_dt = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M")

            # Check if this is a reminder (5 min) or regular event (1 hour)
            is_reminder = any(keyword in request.command.lower() for keyword in
                            ['herinner', 'reminder', 'denk aan', 'vergeet niet'])

            if is_reminder:
                end_dt = start_dt + timedelta(minutes=5)
                print(f"[Reminder] Creating 5-minute reminder event")
            else:
                end_dt = start_dt + timedelta(hours=1)
                print(f"[Calendar] Creating 1-hour calendar event")
        except ValueError as e:
            print(f"[Error] Date/time parsing failed: {e}")
            print(f"[Error] Claude AI data: {data}")
            print(f"[Error] date_str='{date_str}', time_str='{time_str}', corrected_time='{corrected_time}'")
            raise HTTPException(
                status_code=400,
                detail=f"Invalid date/time format: {e}. Date: '{date_str}', Time: '{time_str}'"
            )

        # Parse provider
        provider_str = data.get("provider")
        calendar_provider = _parse_provider_synonym(provider_str, user_id)

        # Create event (FIX: Pass user_id for multi-user support)
        result = calendar_manager.create_event(
            title=data.get("title", "Afspraak"),
            start=start_dt,
            end=end_dt,
            description=data.get("description"),
            location=data.get("location"),
            provider=calendar_provider,
            user_id=user_id
        )

        if not result.get("success"):
            # Log error to database
            db.insert_log(
                timestamp=datetime.now(),
                event_type="Voice Command (Calendar Create)",
                method="POST",
                path="/api/calendar/create-from-voice",
                payload=payload,
                status_code=500,
                error=result.get("error", "Failed to create event")
            )

            raise HTTPException(
                status_code=500,
                detail=result.get("error", "Failed to create event")
            )

        # Log success to database
        response_data = {
            "success": True,
            "response": ai_result["response"],
            "action": "calendar_create",
            "event_id": result.get("event_id"),
            "title": result.get("title"),
            "start": result.get("start"),
            "provider": provider_str
        }

        db.insert_log(
            timestamp=datetime.now(),
            event_type="Voice Command (Calendar Create)",
            method="POST",
            path="/api/calendar/create-from-voice",
            payload=payload,
            status_code=200,
            response_body=response_data
        )

        return response_data

    elif ai_result["action"] == "set_primary":
        # Set primary provider
        provider = ai_result["data"]["provider"]
        settings_db.set_primary_provider(user_id, provider)

        response_data = {
            "success": True,
            "response": ai_result["response"],
            "action": "set_primary",
            "provider": provider
        }

        # Log success to database
        db.insert_log(
            timestamp=datetime.now(),
            event_type="Voice Command (Set Primary)",
            method="POST",
            path="/api/calendar/create-from-voice",
            payload=payload,
            status_code=200,
            response_body=response_data
        )

        return response_data

    elif ai_result["action"] == "ask_question":
        # Claude AI needs clarification - ask user via voice
        response_data = {
            "success": True,
            "response": ai_result["response"],
            "action": "ask_question",
            "question": ai_result["data"].get("question"),
            "context": ai_result["data"].get("context", {})
        }

        # Log to database
        db.insert_log(
            timestamp=datetime.now(),
            event_type="Voice Command (Ask Question)",
            method="POST",
            path="/api/calendar/create-from-voice",
            payload=payload,
            status_code=200,
            response_body=response_data
        )

        return response_data

    else:
        # General response (no action)
        response_data = {
            "success": True,
            "response": ai_result["response"],
            "action": "general"
        }

        # Log to database
        db.insert_log(
            timestamp=datetime.now(),
            event_type="Voice Command (General)",
            method="POST",
            path="/api/calendar/create-from-voice",
            payload=payload,
            status_code=200,
            response_body=response_data
        )

        return response_data


@router.get("/calendars")
async def list_calendars(provider: Optional[str] = None, authorization: Optional[str] = Header(None)):
    """
    List all available calendars (O365 or Google)
    Provider is auto-detected if not specified
    Supports synonyms: outlook=o365, gmail=google, madano=all
    """
    from app.services.jwt_service import get_jwt_service

    calendar_manager = get_calendar_manager()
    jwt_service = get_jwt_service()

    # Get user_id from JWT token
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[List Calendars] Extracted user_id from JWT: {user_id}")

    calendar_provider = _parse_provider_synonym(provider, user_id)

    result = calendar_manager.list_calendars(provider=calendar_provider, user_id=user_id)

    if not result.get("success"):
        raise HTTPException(
            status_code=401 if "authenticated" in result.get("error", "").lower() else 500,
            detail=result.get("error", "Failed to list calendars")
        )

    return result


@router.get("/events")
async def list_events(calendar_id: str = "primary", top: int = 10, provider: Optional[str] = None, authorization: Optional[str] = Header(None)):
    """
    Get recent events from calendar (O365 or Google)

    Args:
        calendar_id: Calendar ID (default: primary calendar)
        top: Number of events to retrieve (max 100)
        provider: Calendar provider (supports: o365, outlook, google, gmail, madano, all)
    """
    from app.services.jwt_service import get_jwt_service

    calendar_manager = get_calendar_manager()
    jwt_service = get_jwt_service()

    # Get user_id from JWT token
    user_id = "default"  # Fallback for backward compatibility
    if authorization and authorization.startswith("Bearer "):
        jwt_token = authorization.replace("Bearer ", "")
        payload = jwt_service.verify_token(jwt_token)
        if payload:
            user_id = payload.get("sub")  # User ID from JWT
            print(f"[List Events] Extracted user_id from JWT: {user_id}")

    calendar_provider = _parse_provider_synonym(provider, user_id)

    result = calendar_manager.get_events(
        calendar_id=calendar_id,
        top=min(top, 100),
        provider=calendar_provider,
        user_id=user_id
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=401 if "authenticated" in result.get("error", "").lower() else 500,
            detail=result.get("error", "Failed to get events")
        )

    return result


@router.get("/test")
async def test_endpoint():
    """Test endpoint om connectie te verifiëren"""
    calendar_manager = get_calendar_manager()
    auth_info = calendar_manager.get_auth_info()

    return {
        "status": "ok",
        "message": "Calendar router is operational",
        "auth_status": auth_info,
        "timestamp": datetime.now().isoformat()
    }
