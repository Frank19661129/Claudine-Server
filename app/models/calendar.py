"""
Calendar Event Models
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class CalendarEventCreate(BaseModel):
    """Request model voor het aanmaken van een calendar event"""

    title: str = Field(..., description="Titel van de afspraak", example="Afspraak tandarts")
    start: datetime = Field(..., description="Starttijd (ISO 8601)", example="2024-11-05T10:00:00")
    end: Optional[datetime] = Field(None, description="Eindtijd (ISO 8601), standaard +1 uur")
    description: Optional[str] = Field(None, description="Beschrijving/notitie", example="Controle en reiniging")
    location: Optional[str] = Field(None, description="Locatie", example="Tandartspraktijk Zeist")

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Afspraak tandarts",
                "start": "2024-11-05T10:00:00",
                "end": "2024-11-05T11:00:00",
                "description": "Controle en reiniging",
                "location": "Tandartspraktijk Zeist"
            }
        }


class CalendarEventResponse(BaseModel):
    """Response model na aanmaken event"""

    success: bool
    event_id: Optional[str] = None
    title: str
    start: datetime
    end: datetime
    message: str
    o365_link: Optional[str] = None  # Link naar event in O365


class VoiceCommandRequest(BaseModel):
    """Request van Voice app met natuurlijke taal"""

    command: str = Field(..., description="Natuurlijke taal opdracht", example="Maak een afspraak morgen om 10 uur met de tandarts")
    user_id: Optional[str] = Field(None, description="User identifier voor multi-user support")
