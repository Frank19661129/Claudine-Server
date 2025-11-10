"""
Synonym Model
Represents a user-defined calendar provider synonym
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class SynonymCreate(BaseModel):
    """Request model for creating a new synonym"""
    synonym: str = Field(..., min_length=1, max_length=50, description="The synonym text (e.g., 'MO', 'werk')")
    target: str = Field(..., description="The target provider(s): 'o365', 'google', 'both', 'all'")
    user_id: str = Field(default="default", description="User identifier")


class SynonymDelete(BaseModel):
    """Request model for deleting a synonym"""
    synonym: str = Field(..., min_length=1, description="The synonym to delete")
    user_id: str = Field(default="default", description="User identifier")


class SynonymItem(BaseModel):
    """Synonym data item"""
    synonym: str
    target: str
    user_id: str
    created_at: datetime
    updated_at: datetime


class SynonymResponse(BaseModel):
    """Response model for synonym operations"""
    success: bool
    message: Optional[str] = None
    synonym: Optional[SynonymItem] = None
    error: Optional[str] = None


class SynonymSyncResponse(BaseModel):
    """Response model for sync endpoint"""
    success: bool
    synonyms: list[SynonymItem]
    timestamp: datetime
