"""
Pydantic models for Claudine Notes
Part of Claudine Suite by Franklab
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from uuid import UUID


# ============================================
# NOTE GROUP MODELS
# ============================================

class NoteGroupBase(BaseModel):
    """Base model for NoteGroup"""
    name: str = Field(..., max_length=100)
    color: str = Field(default="#808080", pattern="^#[0-9A-Fa-f]{6}$")
    position: int = Field(default=0, ge=0)


class NoteGroupCreate(NoteGroupBase):
    """Model for creating a new note group"""
    pass


class NoteGroupUpdate(BaseModel):
    """Model for updating a note group"""
    name: Optional[str] = Field(None, max_length=100)
    color: Optional[str] = Field(None, pattern="^#[0-9A-Fa-f]{6}$")
    position: Optional[int] = Field(None, ge=0)


class NoteGroup(NoteGroupBase):
    """Complete note group model"""
    id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================
# NOTE ITEM MODELS (for checkboxes)
# ============================================

class NoteItemBase(BaseModel):
    """Base model for NoteItem"""
    text: str
    is_checked: bool = False
    position: int = Field(default=0, ge=0)


class NoteItemCreate(NoteItemBase):
    """Model for creating a new note item"""
    pass


class NoteItemUpdate(BaseModel):
    """Model for updating a note item"""
    text: Optional[str] = None
    is_checked: Optional[bool] = None
    position: Optional[int] = Field(None, ge=0)


class NoteItem(NoteItemBase):
    """Complete note item model"""
    id: UUID
    note_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================
# NOTE ATTACHMENT MODELS
# ============================================

class NoteAttachmentBase(BaseModel):
    """Base model for NoteAttachment"""
    type: str = Field(..., pattern="^(url|audio)$")
    url: Optional[str] = None
    title: Optional[str] = None
    metadata: dict = Field(default_factory=dict)


class NoteAttachmentCreate(NoteAttachmentBase):
    """Model for creating a new attachment"""
    pass


class NoteAttachmentUpdate(BaseModel):
    """Model for updating an attachment"""
    title: Optional[str] = None
    metadata: Optional[dict] = None


class NoteAttachment(NoteAttachmentBase):
    """Complete attachment model"""
    id: UUID
    note_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================
# NOTE MODELS
# ============================================

class NoteBase(BaseModel):
    """Base model for Note"""
    title: str = Field(..., max_length=200)
    content: Optional[str] = None  # Markdown format
    summary: Optional[str] = None
    group_id: Optional[UUID] = None
    priority: int = Field(default=0, ge=0, le=2)  # 0=normal, 1=high, 2=urgent
    is_active: bool = True
    follow_up_date: Optional[datetime] = None


class NoteCreate(NoteBase):
    """Model for creating a new note"""
    pass


class NoteUpdate(BaseModel):
    """Model for updating a note"""
    title: Optional[str] = Field(None, max_length=200)
    content: Optional[str] = None
    summary: Optional[str] = None
    group_id: Optional[UUID] = None
    priority: Optional[int] = Field(None, ge=0, le=2)
    is_active: Optional[bool] = None
    follow_up_date: Optional[datetime] = None


class Note(NoteBase):
    """Complete note model"""
    id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class NoteWithRelations(Note):
    """Note with related items and attachments"""
    items: List[NoteItem] = []
    attachments: List[NoteAttachment] = []
    group: Optional[NoteGroup] = None

    class Config:
        from_attributes = True


class NoteOverview(BaseModel):
    """Lightweight note overview for list views"""
    id: UUID
    title: str
    summary: Optional[str] = None
    priority: int
    is_active: bool
    follow_up_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    group_id: Optional[UUID] = None
    group_name: Optional[str] = None
    group_color: Optional[str] = None
    total_items: int = 0
    checked_items: int = 0
    attachment_count: int = 0

    class Config:
        from_attributes = True


# ============================================
# VOICE SESSION MODELS
# ============================================

class VoiceSessionStart(BaseModel):
    """Request to start a voice note session"""
    mode: str = Field(..., pattern="^(new|append)$")
    note_id: Optional[UUID] = None  # Required for append mode


class VoiceSessionStartResponse(BaseModel):
    """Response when starting voice session"""
    session_id: UUID
    note_id: UUID
    last_lines: Optional[str] = None  # Only for append mode


class VoiceSessionChunk(BaseModel):
    """Audio chunk from voice session"""
    session_id: UUID
    audio_chunk: str  # Base64 encoded
    is_final: bool = False


class VoiceSessionChunkResponse(BaseModel):
    """Response for voice chunk"""
    transcription: str
    command_detected: Optional[str] = None  # 'einde_memo', 'wijzig_titel', etc


class VoiceSessionEnd(BaseModel):
    """Request to end voice session"""
    session_id: UUID


class VoiceSessionEndResponse(BaseModel):
    """Response when ending voice session"""
    note_id: UUID
    title: str
    content: str
    summary: Optional[str] = None
    word_count: int


class VoiceChangeTitleRequest(BaseModel):
    """Request to change note title via voice"""
    note_id: UUID
    new_title: str


class VoiceChangeTitleResponse(BaseModel):
    """Response for title change"""
    note_id: UUID
    title: str


# ============================================
# SEARCH MODELS
# ============================================

class NoteSearchRequest(BaseModel):
    """Request for searching notes"""
    query: str
    group_id: Optional[UUID] = None
    is_active: Optional[bool] = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class NoteSearchResponse(BaseModel):
    """Response for note search"""
    notes: List[NoteOverview]
    total: int
    limit: int
    offset: int
