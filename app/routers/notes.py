"""
Notes Router - API endpoints for Notes module
Part of Claudine Suite by Franklab
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from uuid import UUID

from app.models.notes import (
    Note, NoteCreate, NoteUpdate, NoteWithRelations, NoteOverview,
    NoteItem, NoteItemCreate, NoteItemUpdate,
    NoteAttachment, NoteAttachmentCreate,
    NoteGroup, NoteGroupCreate, NoteGroupUpdate,
    NoteSearchRequest, NoteSearchResponse
)
from app.services.notes_service import get_notes_service

router = APIRouter()


# ============================================
# NOTE GROUPS ENDPOINTS
# ============================================

@router.get("/groups", response_model=List[NoteGroup])
async def get_groups():
    """Get all note groups"""
    service = get_notes_service()
    return await service.get_groups()


@router.post("/groups", response_model=NoteGroup, status_code=201)
async def create_group(group: NoteGroupCreate):
    """Create a new note group"""
    service = get_notes_service()
    return await service.create_group(group)


@router.get("/groups/{group_id}", response_model=NoteGroup)
async def get_group(group_id: UUID):
    """Get a specific group"""
    service = get_notes_service()
    group = await service.get_group(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    return group


@router.put("/groups/{group_id}", response_model=NoteGroup)
async def update_group(group_id: UUID, group: NoteGroupUpdate):
    """Update a note group"""
    service = get_notes_service()
    updated_group = await service.update_group(group_id, group)
    if not updated_group:
        raise HTTPException(status_code=404, detail="Group not found")
    return updated_group


@router.delete("/groups/{group_id}", status_code=204)
async def delete_group(group_id: UUID):
    """Delete a note group"""
    service = get_notes_service()
    deleted = await service.delete_group(group_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Group not found")


# ============================================
# NOTES ENDPOINTS
# ============================================

@router.get("/notes", response_model=List[NoteOverview])
async def get_notes(
    group_id: Optional[UUID] = Query(None),
    is_active: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """Get notes with optional filters"""
    service = get_notes_service()
    return await service.get_notes(
        group_id=group_id,
        is_active=is_active,
        limit=limit,
        offset=offset
    )


@router.post("/notes", response_model=Note, status_code=201)
async def create_note(note: NoteCreate):
    """Create a new note"""
    service = get_notes_service()
    return await service.create_note(note)


@router.get("/notes/latest", response_model=NoteOverview)
async def get_latest_note():
    """Get the most recently created note"""
    service = get_notes_service()
    note = await service.get_latest_note()
    if not note:
        raise HTTPException(status_code=404, detail="No notes found")
    return note


@router.get("/notes/{note_id}", response_model=NoteWithRelations)
async def get_note(note_id: UUID):
    """Get a specific note with all relations"""
    service = get_notes_service()
    note = await service.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@router.put("/notes/{note_id}", response_model=Note)
async def update_note(note_id: UUID, note: NoteUpdate):
    """Update a note"""
    service = get_notes_service()
    updated_note = await service.update_note(note_id, note)
    if not updated_note:
        raise HTTPException(status_code=404, detail="Note not found")
    return updated_note


@router.delete("/notes/{note_id}", status_code=204)
async def delete_note(note_id: UUID):
    """Delete a note"""
    service = get_notes_service()
    deleted = await service.delete_note(note_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Note not found")


# ============================================
# NOTE ITEMS ENDPOINTS (checkboxes)
# ============================================

@router.post("/notes/{note_id}/items", response_model=NoteItem, status_code=201)
async def create_note_item(note_id: UUID, item: NoteItemCreate):
    """Create a new checkbox item in a note"""
    service = get_notes_service()
    # Verify note exists
    note = await service.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return await service.create_note_item(note_id, item)


@router.put("/notes/items/{item_id}", response_model=NoteItem)
async def update_note_item(item_id: UUID, item: NoteItemUpdate):
    """Update a note item"""
    service = get_notes_service()
    updated_item = await service.update_note_item(item_id, item)
    if not updated_item:
        raise HTTPException(status_code=404, detail="Item not found")
    return updated_item


@router.delete("/notes/items/{item_id}", status_code=204)
async def delete_note_item(item_id: UUID):
    """Delete a note item"""
    service = get_notes_service()
    deleted = await service.delete_note_item(item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Item not found")


# ============================================
# NOTE ATTACHMENTS ENDPOINTS
# ============================================

@router.post("/notes/{note_id}/attachments", response_model=NoteAttachment, status_code=201)
async def create_attachment(note_id: UUID, attachment: NoteAttachmentCreate):
    """Create a new attachment for a note"""
    service = get_notes_service()
    # Verify note exists
    note = await service.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return await service.create_attachment(note_id, attachment)


@router.delete("/notes/attachments/{attachment_id}", status_code=204)
async def delete_attachment(attachment_id: UUID):
    """Delete an attachment"""
    service = get_notes_service()
    deleted = await service.delete_attachment(attachment_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Attachment not found")


# ============================================
# SEARCH ENDPOINTS
# ============================================

@router.post("/notes/search", response_model=NoteSearchResponse)
async def search_notes(search_request: NoteSearchRequest):
    """Full-text search in notes"""
    service = get_notes_service()
    notes, total = await service.search_notes(
        query=search_request.query,
        group_id=search_request.group_id,
        is_active=search_request.is_active,
        limit=search_request.limit,
        offset=search_request.offset
    )

    return NoteSearchResponse(
        notes=notes,
        total=total,
        limit=search_request.limit,
        offset=search_request.offset
    )


# ============================================
# VOICE ENDPOINTS (stub for Sprint 3)
# ============================================

@router.post("/notes/voice/start")
async def start_voice_note():
    """Start a voice note session (TODO: Sprint 3)"""
    raise HTTPException(status_code=501, detail="Voice features coming in Sprint 3")


@router.post("/notes/voice/stream")
async def stream_voice_chunk():
    """Stream audio chunk (TODO: Sprint 3)"""
    raise HTTPException(status_code=501, detail="Voice features coming in Sprint 3")


@router.post("/notes/voice/end")
async def end_voice_note():
    """End voice note session (TODO: Sprint 3)"""
    raise HTTPException(status_code=501, detail="Voice features coming in Sprint 3")


@router.put("/notes/voice/change-title")
async def change_title_voice():
    """Change note title via voice (TODO: Sprint 3)"""
    raise HTTPException(status_code=501, detail="Voice features coming in Sprint 3")
