"""
Notes Service - Business logic for Notes module
Part of Claudine Suite by Franklab
"""

from uuid import UUID, uuid4
from datetime import datetime
from typing import List, Optional
from databases import Database

from app.models.notes import (
    Note, NoteCreate, NoteUpdate, NoteWithRelations,
    NoteItem, NoteItemCreate, NoteItemUpdate,
    NoteAttachment, NoteAttachmentCreate, NoteAttachmentUpdate,
    NoteGroup, NoteGroupCreate, NoteGroupUpdate,
    NoteOverview
)
from app.services.database import get_database


class NotesService:
    """Service for managing notes"""

    def __init__(self):
        self.db: Optional[Database] = None

    async def _get_db(self) -> Database:
        """Get database instance"""
        if self.db is None:
            self.db = await get_database()
        return self.db

    # ============================================
    # NOTE GROUPS
    # ============================================

    async def get_groups(self) -> List[NoteGroup]:
        """Get all note groups"""
        db = await self._get_db()
        query = """
            SELECT id, name, color, position, created_at
            FROM note_groups
            ORDER BY position ASC
        """
        rows = await db.fetch_all(query)
        return [NoteGroup(**dict(row)) for row in rows]

    async def create_group(self, group: NoteGroupCreate) -> NoteGroup:
        """Create a new note group"""
        db = await self._get_db()
        group_id = uuid4()
        query = """
            INSERT INTO note_groups (id, name, color, position)
            VALUES (:id, :name, :color, :position)
            RETURNING id, name, color, position, created_at
        """
        values = {
            "id": group_id,
            "name": group.name,
            "color": group.color,
            "position": group.position
        }
        row = await db.fetch_one(query, values)
        return NoteGroup(**dict(row))

    async def update_group(self, group_id: UUID, group: NoteGroupUpdate) -> Optional[NoteGroup]:
        """Update a note group"""
        db = await self._get_db()

        # Build dynamic update query
        updates = []
        values = {"id": group_id}

        if group.name is not None:
            updates.append("name = :name")
            values["name"] = group.name
        if group.color is not None:
            updates.append("color = :color")
            values["color"] = group.color
        if group.position is not None:
            updates.append("position = :position")
            values["position"] = group.position

        if not updates:
            return await self.get_group(group_id)

        query = f"""
            UPDATE note_groups
            SET {", ".join(updates)}
            WHERE id = :id
            RETURNING id, name, color, position, created_at
        """
        row = await db.fetch_one(query, values)
        return NoteGroup(**dict(row)) if row else None

    async def get_group(self, group_id: UUID) -> Optional[NoteGroup]:
        """Get a single group by ID"""
        db = await self._get_db()
        query = """
            SELECT id, name, color, position, created_at
            FROM note_groups
            WHERE id = :id
        """
        row = await db.fetch_one(query, {"id": group_id})
        return NoteGroup(**dict(row)) if row else None

    async def delete_group(self, group_id: UUID) -> bool:
        """Delete a note group"""
        db = await self._get_db()
        query = "DELETE FROM note_groups WHERE id = :id"
        result = await db.execute(query, {"id": group_id})
        return result > 0

    # ============================================
    # NOTES
    # ============================================

    async def get_notes(
        self,
        group_id: Optional[UUID] = None,
        is_active: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[NoteOverview]:
        """Get notes with filters"""
        db = await self._get_db()

        where_clauses = []
        values = {"limit": limit, "offset": offset}

        if group_id is not None:
            where_clauses.append("group_id = :group_id")
            values["group_id"] = group_id

        if is_active is not None:
            where_clauses.append("is_active = :is_active")
            values["is_active"] = is_active

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        query = f"""
            SELECT *
            FROM v_notes_overview
            WHERE {where_sql}
            ORDER BY updated_at DESC
            LIMIT :limit OFFSET :offset
        """

        rows = await db.fetch_all(query, values)
        return [NoteOverview(**dict(row)) for row in rows]

    async def get_note(self, note_id: UUID) -> Optional[NoteWithRelations]:
        """Get a single note with all relations"""
        db = await self._get_db()

        # Get note
        note_query = """
            SELECT id, title, content, summary, group_id, priority,
                   is_active, follow_up_date, created_at, updated_at
            FROM notes
            WHERE id = :id
        """
        note_row = await db.fetch_one(note_query, {"id": note_id})
        if not note_row:
            return None

        note_dict = dict(note_row)

        # Get group if exists
        group = None
        if note_dict.get("group_id"):
            group = await self.get_group(note_dict["group_id"])

        # Get items
        items_query = """
            SELECT id, note_id, text, is_checked, position, created_at
            FROM note_items
            WHERE note_id = :note_id
            ORDER BY position ASC
        """
        items_rows = await db.fetch_all(items_query, {"note_id": note_id})
        items = [NoteItem(**dict(row)) for row in items_rows]

        # Get attachments
        attachments_query = """
            SELECT id, note_id, type, url, title, metadata, created_at
            FROM note_attachments
            WHERE note_id = :note_id
        """
        attachments_rows = await db.fetch_all(attachments_query, {"note_id": note_id})
        attachments = [NoteAttachment(**dict(row)) for row in attachments_rows]

        return NoteWithRelations(
            **note_dict,
            items=items,
            attachments=attachments,
            group=group
        )

    async def create_note(self, note: NoteCreate) -> Note:
        """Create a new note"""
        db = await self._get_db()
        note_id = uuid4()
        now = datetime.utcnow()

        query = """
            INSERT INTO notes (
                id, title, content, summary, group_id, priority,
                is_active, follow_up_date, created_at, updated_at
            )
            VALUES (
                :id, :title, :content, :summary, :group_id, :priority,
                :is_active, :follow_up_date, :created_at, :updated_at
            )
            RETURNING id, title, content, summary, group_id, priority,
                      is_active, follow_up_date, created_at, updated_at
        """

        values = {
            "id": note_id,
            "title": note.title,
            "content": note.content,
            "summary": note.summary,
            "group_id": note.group_id,
            "priority": note.priority,
            "is_active": note.is_active,
            "follow_up_date": note.follow_up_date,
            "created_at": now,
            "updated_at": now
        }

        row = await db.fetch_one(query, values)
        return Note(**dict(row))

    async def update_note(self, note_id: UUID, note: NoteUpdate) -> Optional[Note]:
        """Update a note"""
        db = await self._get_db()

        # Build dynamic update query
        updates = ["updated_at = :updated_at"]
        values = {"id": note_id, "updated_at": datetime.utcnow()}

        if note.title is not None:
            updates.append("title = :title")
            values["title"] = note.title
        if note.content is not None:
            updates.append("content = :content")
            values["content"] = note.content
        if note.summary is not None:
            updates.append("summary = :summary")
            values["summary"] = note.summary
        if note.group_id is not None:
            updates.append("group_id = :group_id")
            values["group_id"] = note.group_id
        if note.priority is not None:
            updates.append("priority = :priority")
            values["priority"] = note.priority
        if note.is_active is not None:
            updates.append("is_active = :is_active")
            values["is_active"] = note.is_active
        if note.follow_up_date is not None:
            updates.append("follow_up_date = :follow_up_date")
            values["follow_up_date"] = note.follow_up_date

        query = f"""
            UPDATE notes
            SET {", ".join(updates)}
            WHERE id = :id
            RETURNING id, title, content, summary, group_id, priority,
                      is_active, follow_up_date, created_at, updated_at
        """

        row = await db.fetch_one(query, values)
        return Note(**dict(row)) if row else None

    async def delete_note(self, note_id: UUID) -> bool:
        """Delete a note"""
        db = await self._get_db()
        query = "DELETE FROM notes WHERE id = :id"
        result = await db.execute(query, {"id": note_id})
        return result > 0

    async def get_latest_note(self) -> Optional[NoteOverview]:
        """Get the most recently created note"""
        db = await self._get_db()
        query = """
            SELECT *
            FROM v_notes_overview
            ORDER BY created_at DESC
            LIMIT 1
        """
        row = await db.fetch_one(query)
        return NoteOverview(**dict(row)) if row else None

    # ============================================
    # NOTE ITEMS (checkboxes)
    # ============================================

    async def create_note_item(self, note_id: UUID, item: NoteItemCreate) -> NoteItem:
        """Create a new note item"""
        db = await self._get_db()
        item_id = uuid4()

        query = """
            INSERT INTO note_items (id, note_id, text, is_checked, position)
            VALUES (:id, :note_id, :text, :is_checked, :position)
            RETURNING id, note_id, text, is_checked, position, created_at
        """

        values = {
            "id": item_id,
            "note_id": note_id,
            "text": item.text,
            "is_checked": item.is_checked,
            "position": item.position
        }

        row = await db.fetch_one(query, values)
        return NoteItem(**dict(row))

    async def update_note_item(self, item_id: UUID, item: NoteItemUpdate) -> Optional[NoteItem]:
        """Update a note item"""
        db = await self._get_db()

        updates = []
        values = {"id": item_id}

        if item.text is not None:
            updates.append("text = :text")
            values["text"] = item.text
        if item.is_checked is not None:
            updates.append("is_checked = :is_checked")
            values["is_checked"] = item.is_checked
        if item.position is not None:
            updates.append("position = :position")
            values["position"] = item.position

        if not updates:
            return None

        query = f"""
            UPDATE note_items
            SET {", ".join(updates)}
            WHERE id = :id
            RETURNING id, note_id, text, is_checked, position, created_at
        """

        row = await db.fetch_one(query, values)
        return NoteItem(**dict(row)) if row else None

    async def delete_note_item(self, item_id: UUID) -> bool:
        """Delete a note item"""
        db = await self._get_db()
        query = "DELETE FROM note_items WHERE id = :id"
        result = await db.execute(query, {"id": item_id})
        return result > 0

    # ============================================
    # NOTE ATTACHMENTS
    # ============================================

    async def create_attachment(self, note_id: UUID, attachment: NoteAttachmentCreate) -> NoteAttachment:
        """Create a new attachment"""
        db = await self._get_db()
        attachment_id = uuid4()

        query = """
            INSERT INTO note_attachments (id, note_id, type, url, title, metadata)
            VALUES (:id, :note_id, :type, :url, :title, :metadata)
            RETURNING id, note_id, type, url, title, metadata, created_at
        """

        values = {
            "id": attachment_id,
            "note_id": note_id,
            "type": attachment.type,
            "url": attachment.url,
            "title": attachment.title,
            "metadata": attachment.metadata
        }

        row = await db.fetch_one(query, values)
        return NoteAttachment(**dict(row))

    async def delete_attachment(self, attachment_id: UUID) -> bool:
        """Delete an attachment"""
        db = await self._get_db()
        query = "DELETE FROM note_attachments WHERE id = :id"
        result = await db.execute(query, {"id": attachment_id})
        return result > 0

    # ============================================
    # SEARCH
    # ============================================

    async def search_notes(
        self,
        query: str,
        group_id: Optional[UUID] = None,
        is_active: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0
    ) -> tuple[List[NoteOverview], int]:
        """Full-text search in notes"""
        db = await self._get_db()

        where_clauses = ["to_tsvector('dutch', coalesce(title, '') || ' ' || coalesce(content, '')) @@ plainto_tsquery('dutch', :query)"]
        values = {"query": query, "limit": limit, "offset": offset}

        if group_id is not None:
            where_clauses.append("group_id = :group_id")
            values["group_id"] = group_id

        if is_active is not None:
            where_clauses.append("is_active = :is_active")
            values["is_active"] = is_active

        where_sql = " AND ".join(where_clauses)

        # Get total count
        count_query = f"""
            SELECT COUNT(*)
            FROM notes
            WHERE {where_sql}
        """
        total = await db.fetch_val(count_query, values)

        # Get results
        search_query = f"""
            SELECT v.*
            FROM v_notes_overview v
            JOIN notes n ON v.id = n.id
            WHERE {where_sql}
            ORDER BY n.updated_at DESC
            LIMIT :limit OFFSET :offset
        """

        rows = await db.fetch_all(search_query, values)
        notes = [NoteOverview(**dict(row)) for row in rows]

        return notes, total


# Global service instance
_notes_service: Optional[NotesService] = None


def get_notes_service() -> NotesService:
    """Get notes service instance"""
    global _notes_service
    if _notes_service is None:
        _notes_service = NotesService()
    return _notes_service
