"""
Calendar Manager - Unified interface for multiple calendar providers
Supports both O365 and Google Calendar
"""

from enum import Enum
from typing import Optional, Dict, Any
from datetime import datetime
from app.services.o365_calendar import get_calendar_service as get_o365_service
from app.services.google_calendar import get_google_calendar_service
from app.services.o365_auth import get_auth_service as get_o365_auth
from app.services.google_auth import get_google_auth_service


class CalendarProvider(str, Enum):
    """Calendar provider types"""
    O365 = "o365"
    GOOGLE = "google"


class CalendarManager:
    """
    Unified calendar manager supporting multiple providers
    Routes requests to appropriate provider based on user preference
    """

    def __init__(self):
        self.o365_service = get_o365_service()
        self.google_service = get_google_calendar_service()
        self.o365_auth = get_o365_auth()
        self.google_auth = get_google_auth_service()

        # Default provider per user (can be extended to database)
        self._user_providers: Dict[str, CalendarProvider] = {}

    def set_user_provider(self, user_id: str, provider: CalendarProvider):
        """Set calendar provider preference for user"""
        self._user_providers[user_id] = provider

    def get_user_provider(self, user_id: str = "default") -> Optional[CalendarProvider]:
        """Get user's preferred calendar provider"""
        return self._user_providers.get(user_id)

    def auto_detect_provider(self, user_id: str = "default") -> Optional[CalendarProvider]:
        """
        Auto-detect which provider user is authenticated with
        Returns first authenticated provider
        """
        if self.o365_auth.is_authenticated(user_id):
            return CalendarProvider.O365
        elif self.google_auth.is_authenticated(user_id):
            return CalendarProvider.GOOGLE
        return None

    def is_authenticated(self, provider: CalendarProvider, user_id: str = "default") -> bool:
        """Check if user is authenticated with specified provider"""
        if provider == CalendarProvider.O365:
            return self.o365_auth.is_authenticated(user_id)
        elif provider == CalendarProvider.GOOGLE:
            return self.google_auth.is_authenticated(user_id)
        return False

    def get_auth_info(self, user_id: str = "default") -> Dict[str, Any]:
        """
        Get authentication info for all providers

        Returns dict with auth status for each provider
        """
        o365_info = self.o365_auth.get_user_info(user_id)
        google_info = self.google_auth.get_user_info(user_id)

        return {
            "o365": {
                "authenticated": o365_info is not None,
                "user": o365_info.get("user") if o365_info else None,
                "isPrimary": o365_info.get("isPrimary", False) if o365_info else False,
            },
            "google": {
                "authenticated": google_info is not None,
                "user": google_info.get("user") if google_info else None,
                "isPrimary": google_info.get("isPrimary", False) if google_info else False,
            },
            "active_provider": self.get_user_provider(user_id) or self.auto_detect_provider(user_id),
        }

    def create_event(
        self,
        title: str,
        start: datetime,
        end: Optional[datetime] = None,
        description: Optional[str] = None,
        location: Optional[str] = None,
        provider: Optional[CalendarProvider] = None,
        user_id: str = "default",
        is_reminder: bool = False
    ) -> Dict[str, Any]:
        """
        Create calendar event using specified provider or ALL authenticated providers

        Args:
            title: Event title
            start: Start datetime
            end: End datetime (optional)
            description: Event description (optional)
            location: Event location (optional)
            provider: Calendar provider to use (optional, uses ALL if not specified)
            user_id: User identifier
            is_reminder: Whether this is a reminder (will be colored red)

        Returns:
            Dict with success status and event details
        """
        # If no provider specified, create in ALL authenticated providers
        if provider is None:
            o365_authenticated = self.is_authenticated(CalendarProvider.O365, user_id)
            google_authenticated = self.is_authenticated(CalendarProvider.GOOGLE, user_id)

            if not o365_authenticated and not google_authenticated:
                return {
                    "success": False,
                    "error": "Not authenticated with any calendar provider. Please login first."
                }

            # Create event in all authenticated providers
            results = []
            providers_used = []

            if o365_authenticated:
                o365_result = self.o365_service.create_event(
                    title=title,
                    start=start,
                    end=end,
                    description=description,
                    location=location,
                    user_id=user_id,
                    is_reminder=is_reminder
                )
                results.append(o365_result)
                if o365_result.get("success"):
                    providers_used.append("o365")

            if google_authenticated:
                google_result = self.google_service.create_event(
                    title=title,
                    start=start,
                    end=end,
                    description=description,
                    location=location,
                    user_id=user_id,
                    is_reminder=is_reminder
                )
                results.append(google_result)
                if google_result.get("success"):
                    providers_used.append("google")

            # Return combined result
            all_successful = all(r.get("success") for r in results)

            if all_successful:
                return {
                    "success": True,
                    "event_id": results[0].get("event_id"),  # Use first provider's ID
                    "title": title,
                    "start": results[0].get("start"),
                    "end": results[0].get("end"),
                    "message": f"Event '{title}' created in {' and '.join(providers_used)}",
                    "providers": providers_used,
                    "webLink": results[0].get("webLink")
                }
            else:
                # Some failed
                failed_providers = [
                    r.get("error", "Unknown error")
                    for r in results if not r.get("success")
                ]
                return {
                    "success": False,
                    "error": f"Failed to create in some providers: {'; '.join(failed_providers)}",
                    "partial_success": any(r.get("success") for r in results),
                    "providers": providers_used
                }

        # Single provider specified
        if provider == CalendarProvider.O365:
            result = self.o365_service.create_event(
                title=title,
                start=start,
                end=end,
                description=description,
                location=location,
                user_id=user_id
            )
        elif provider == CalendarProvider.GOOGLE:
            result = self.google_service.create_event(
                title=title,
                start=start,
                end=end,
                description=description,
                location=location,
                user_id=user_id
            )
        else:
            return {
                "success": False,
                "error": f"Unknown calendar provider: {provider}"
            }

        # Add provider info to result
        if result.get("success"):
            result["provider"] = provider.value

        return result

    def list_calendars(
        self,
        provider: Optional[CalendarProvider] = None,
        user_id: str = "default"
    ) -> Dict[str, Any]:
        """List calendars from specified provider"""
        if provider is None:
            provider = self.get_user_provider(user_id) or self.auto_detect_provider(user_id)

        if provider is None:
            return {
                "success": False,
                "error": "Not authenticated with any calendar provider"
            }

        if provider == CalendarProvider.O365:
            return self.o365_service.list_calendars(user_id=user_id)
        elif provider == CalendarProvider.GOOGLE:
            return self.google_service.list_calendars(user_id=user_id)

        return {
            "success": False,
            "error": f"Unknown provider: {provider}"
        }

    def get_events(
        self,
        calendar_id: str = "primary",
        top: int = 10,
        provider: Optional[CalendarProvider] = None,
        user_id: str = "default"
    ) -> Dict[str, Any]:
        """Get events from specified provider"""
        if provider is None:
            provider = self.get_user_provider(user_id) or self.auto_detect_provider(user_id)

        if provider is None:
            return {
                "success": False,
                "error": "Not authenticated with any calendar provider"
            }

        if provider == CalendarProvider.O365:
            return self.o365_service.get_events(calendar_id=calendar_id, top=top, user_id=user_id)
        elif provider == CalendarProvider.GOOGLE:
            return self.google_service.get_events(calendar_id=calendar_id, max_results=top, user_id=user_id)

        return {
            "success": False,
            "error": f"Unknown provider: {provider}"
        }


# Singleton instance
_calendar_manager: Optional[CalendarManager] = None


def get_calendar_manager() -> CalendarManager:
    """Get singleton calendar manager instance"""
    global _calendar_manager
    if _calendar_manager is None:
        _calendar_manager = CalendarManager()
    return _calendar_manager
