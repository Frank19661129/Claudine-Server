"""
Office 365 Calendar Service
Handles calendar operations via Microsoft Graph API
"""

import httpx
from typing import Optional, Dict, Any
from datetime import datetime
from app.config import settings
from app.services.o365_auth import get_auth_service


class O365CalendarService:
    """Handles Office 365 calendar operations"""

    def __init__(self):
        self.auth_service = get_auth_service()
        self.graph_endpoint = settings.GRAPH_API_ENDPOINT

    def _get_headers(self, user_id: str = "default") -> Optional[Dict[str, str]]:
        """Get authorization headers with access token"""
        token = self.auth_service.get_access_token(user_id)
        if not token:
            return None

        return {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }

    def create_event(
        self,
        title: str,
        start: datetime,
        end: Optional[datetime] = None,
        description: Optional[str] = None,
        location: Optional[str] = None,
        calendar_id: str = "calendar",  # "calendar" = default calendar
        user_id: str = "default",
        is_reminder: bool = False
    ) -> Dict[str, Any]:
        """
        Create a calendar event in Office 365

        Args:
            title: Event title/subject
            start: Start datetime
            end: End datetime (defaults to start + 1 hour if not provided)
            description: Event description/body
            location: Event location
            calendar_id: Calendar ID (default: "calendar" for primary calendar)
            user_id: User identifier
            is_reminder: Whether this is a reminder (will be marked as important/red)

        Returns:
            Dict with success status and event details
        """
        headers = self._get_headers(user_id)
        if not headers:
            return {
                "success": False,
                "error": "Not authenticated. Please login first."
            }

        # Default end time to 1 hour after start
        if not end:
            from datetime import timedelta
            end = start + timedelta(hours=1)

        # Build event payload for Graph API
        event_payload = {
            "subject": title,
            "start": {
                "dateTime": start.isoformat(),
                "timeZone": "Europe/Amsterdam"
            },
            "end": {
                "dateTime": end.isoformat(),
                "timeZone": "Europe/Amsterdam"
            }
        }

        # Add optional fields
        if description:
            event_payload["body"] = {
                "contentType": "text",
                "content": description
            }

        if location:
            event_payload["location"] = {
                "displayName": location
            }

        # Set importance to high and red category for reminders
        if is_reminder:
            event_payload["importance"] = "high"
            event_payload["categories"] = ["Rode categorie"]  # Red category in Dutch
            event_payload["showAs"] = "busy"

        try:
            # Create event via Graph API
            response = httpx.post(
                f"{self.graph_endpoint}/me/calendars/{calendar_id}/events",
                headers=headers,
                json=event_payload,
                timeout=10.0
            )

            if response.status_code == 201:
                event_data = response.json()

                return {
                    "success": True,
                    "event_id": event_data.get("id"),
                    "title": event_data.get("subject"),
                    "start": event_data.get("start", {}).get("dateTime"),
                    "end": event_data.get("end", {}).get("dateTime"),
                    "location": event_data.get("location", {}).get("displayName"),
                    "message": f"Event '{title}' succesvol aangemaakt in O365",
                    "webLink": event_data.get("webLink")
                }
            else:
                # Try token refresh on 401
                if response.status_code == 401:
                    if self.auth_service.refresh_access_token(user_id):
                        # Retry with new token
                        return self.create_event(title, start, end, description, location, calendar_id, user_id, is_reminder)

                error_data = response.json() if response.text else {}
                return {
                    "success": False,
                    "error": f"Graph API error: {response.status_code}",
                    "details": error_data.get("error", {}).get("message", response.text)
                }

        except httpx.TimeoutException:
            return {
                "success": False,
                "error": "Request timeout while connecting to Microsoft Graph API"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to create event: {str(e)}"
            }

    def list_calendars(self, user_id: str = "default") -> Dict[str, Any]:
        """
        List all available calendars

        Args:
            user_id: User identifier

        Returns:
            Dict with success status and list of calendars
        """
        headers = self._get_headers(user_id)
        if not headers:
            return {
                "success": False,
                "error": "Not authenticated"
            }

        try:
            response = httpx.get(
                f"{self.graph_endpoint}/me/calendars",
                headers=headers,
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                calendars = data.get("value", [])

                return {
                    "success": True,
                    "calendars": [
                        {
                            "id": cal.get("id"),
                            "name": cal.get("name"),
                            "owner": cal.get("owner", {}).get("name"),
                            "canEdit": cal.get("canEdit", False)
                        }
                        for cal in calendars
                    ]
                }
            else:
                return {
                    "success": False,
                    "error": f"Failed to list calendars: {response.status_code}"
                }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to list calendars: {str(e)}"
            }

    def get_events(
        self,
        calendar_id: str = "calendar",
        top: int = 10,
        user_id: str = "default"
    ) -> Dict[str, Any]:
        """
        Get recent events from calendar

        Args:
            calendar_id: Calendar ID (default: primary calendar)
            top: Number of events to retrieve
            user_id: User identifier

        Returns:
            Dict with success status and list of events
        """
        headers = self._get_headers(user_id)
        if not headers:
            return {
                "success": False,
                "error": "Not authenticated"
            }

        try:
            response = httpx.get(
                f"{self.graph_endpoint}/me/calendars/{calendar_id}/events?$top={top}",
                headers=headers,
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                events = data.get("value", [])

                return {
                    "success": True,
                    "events": [
                        {
                            "id": event.get("id"),
                            "subject": event.get("subject"),
                            "start": event.get("start", {}).get("dateTime"),
                            "end": event.get("end", {}).get("dateTime"),
                            "location": event.get("location", {}).get("displayName")
                        }
                        for event in events
                    ]
                }
            else:
                return {
                    "success": False,
                    "error": f"Failed to get events: {response.status_code}"
                }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to get events: {str(e)}"
            }


# Singleton instance
_calendar_service: Optional[O365CalendarService] = None


def get_calendar_service() -> O365CalendarService:
    """Get singleton calendar service instance"""
    global _calendar_service
    if _calendar_service is None:
        _calendar_service = O365CalendarService()
    return _calendar_service
