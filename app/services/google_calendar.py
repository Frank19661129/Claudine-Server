"""
Google Calendar Service
Handles calendar operations via Google Calendar API
"""

import httpx
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from app.config import settings
from app.services.google_auth import get_google_auth_service


class GoogleCalendarService:
    """Handles Google Calendar operations"""

    def __init__(self):
        self.auth_service = get_google_auth_service()
        self.calendar_api_base = "https://www.googleapis.com/calendar/v3"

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
        calendar_id: str = "primary",
        user_id: str = "default",
        is_reminder: bool = False
    ) -> Dict[str, Any]:
        """
        Create a calendar event in Google Calendar

        Args:
            title: Event title/summary
            start: Start datetime
            end: End datetime (defaults to start + 1 hour if not provided)
            description: Event description
            location: Event location
            calendar_id: Calendar ID (default: "primary" for main calendar)
            user_id: User identifier
            is_reminder: Whether this is a reminder (will be colored red)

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
            end = start + timedelta(hours=1)

        # Build event payload for Google Calendar API
        event_payload = {
            "summary": title,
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
            event_payload["description"] = description

        if location:
            event_payload["location"] = location

        # Set red color for reminders (colorId 11 = red in Google Calendar)
        if is_reminder:
            event_payload["colorId"] = "11"

        try:
            # Create event via Google Calendar API
            response = httpx.post(
                f"{self.calendar_api_base}/calendars/{calendar_id}/events",
                headers=headers,
                json=event_payload,
                timeout=10.0
            )

            if response.status_code == 200:
                event_data = response.json()

                return {
                    "success": True,
                    "event_id": event_data.get("id"),
                    "title": event_data.get("summary"),
                    "start": event_data.get("start", {}).get("dateTime"),
                    "end": event_data.get("end", {}).get("dateTime"),
                    "location": event_data.get("location"),
                    "message": f"Event '{title}' succesvol aangemaakt in Google Calendar",
                    "webLink": event_data.get("htmlLink")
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
                    "error": f"Google Calendar API error: {response.status_code}",
                    "details": error_data.get("error", {}).get("message", response.text)
                }

        except httpx.TimeoutException:
            return {
                "success": False,
                "error": "Request timeout while connecting to Google Calendar API"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to create event: {str(e)}"
            }

    def list_calendars(self, user_id: str = "default") -> Dict[str, Any]:
        """
        List all available Google calendars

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
                f"{self.calendar_api_base}/users/me/calendarList",
                headers=headers,
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                calendars = data.get("items", [])

                return {
                    "success": True,
                    "calendars": [
                        {
                            "id": cal.get("id"),
                            "name": cal.get("summary"),
                            "owner": cal.get("id"),
                            "canEdit": cal.get("accessRole") in ["owner", "writer"]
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
        calendar_id: str = "primary",
        max_results: int = 10,
        user_id: str = "default"
    ) -> Dict[str, Any]:
        """
        Get recent events from calendar

        Args:
            calendar_id: Calendar ID (default: primary calendar)
            max_results: Number of events to retrieve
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
                f"{self.calendar_api_base}/calendars/{calendar_id}/events",
                headers=headers,
                params={
                    "maxResults": max_results,
                    "orderBy": "startTime",
                    "singleEvents": True,
                    "timeMin": datetime.now().isoformat() + "Z"
                },
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                events = data.get("items", [])

                return {
                    "success": True,
                    "events": [
                        {
                            "id": event.get("id"),
                            "subject": event.get("summary"),
                            "start": event.get("start", {}).get("dateTime"),
                            "end": event.get("end", {}).get("dateTime"),
                            "location": event.get("location")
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
_google_calendar_service: Optional[GoogleCalendarService] = None


def get_google_calendar_service() -> GoogleCalendarService:
    """Get singleton Google calendar service instance"""
    global _google_calendar_service
    if _google_calendar_service is None:
        _google_calendar_service = GoogleCalendarService()
    return _google_calendar_service
