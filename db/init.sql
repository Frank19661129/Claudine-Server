-- ============================================
-- CLAUDINE NOTES DATABASE SCHEMA
-- Part of: Claudine Suite by Franklab
-- Version: 1.0
-- ============================================

-- Create database (if running init separately)
-- CREATE DATABASE claudine_notes;

-- Connect to database
-- \c claudine_notes;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- NOTE GROUPS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS note_groups (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(100) NOT NULL,
    color VARCHAR(7) DEFAULT '#808080',  -- Hex color code
    position INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(name)
);

-- Create default "General" group
INSERT INTO note_groups (name, position, color)
VALUES ('General', 0, '#808080')
ON CONFLICT (name) DO NOTHING;

-- ============================================
-- NOTES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS notes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title VARCHAR(200) NOT NULL,
    content TEXT,  -- Markdown format, full transcription
    summary TEXT,  -- AI-generated summary for long notes
    group_id UUID REFERENCES note_groups(id) ON DELETE SET NULL,
    priority INTEGER DEFAULT 0 CHECK (priority IN (0, 1, 2)),  -- 0=normal, 1=high, 2=urgent
    is_active BOOLEAN DEFAULT TRUE,
    follow_up_date TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_notes_group ON notes(group_id);
CREATE INDEX IF NOT EXISTS idx_notes_active ON notes(is_active);
CREATE INDEX IF NOT EXISTS idx_notes_followup ON notes(follow_up_date) WHERE follow_up_date IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_notes_created ON notes(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes(updated_at DESC);

-- Full-text search index on title and content
CREATE INDEX IF NOT EXISTS idx_notes_search ON notes USING gin(to_tsvector('dutch', coalesce(title, '') || ' ' || coalesce(content, '')));

-- ============================================
-- NOTE ITEMS TABLE (for checkboxes)
-- ============================================
CREATE TABLE IF NOT EXISTS note_items (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    note_id UUID NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    is_checked BOOLEAN DEFAULT FALSE,
    position INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_note_items_note ON note_items(note_id);
CREATE INDEX IF NOT EXISTS idx_note_items_position ON note_items(note_id, position);

-- ============================================
-- NOTE ATTACHMENTS TABLE (URLs, audio, etc)
-- ============================================
CREATE TABLE IF NOT EXISTS note_attachments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    note_id UUID NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    type VARCHAR(20) NOT NULL CHECK (type IN ('url', 'audio')),  -- Extensible for future types
    url TEXT,
    title TEXT,  -- For url type: page title
    metadata JSONB DEFAULT '{}',  -- Extra data like audio duration, etc
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_note_attachments_note ON note_attachments(note_id);
CREATE INDEX IF NOT EXISTS idx_note_attachments_type ON note_attachments(type);

-- ============================================
-- VOICE SESSIONS TABLE (for tracking voice recordings)
-- ============================================
CREATE TABLE IF NOT EXISTS voice_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    note_id UUID REFERENCES notes(id) ON DELETE CASCADE,
    session_type VARCHAR(20) NOT NULL CHECK (session_type IN ('new', 'append')),
    started_at TIMESTAMP NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMP NULL,
    duration_seconds INTEGER NULL,
    word_count INTEGER NULL,
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'completed', 'failed'))
);

CREATE INDEX IF NOT EXISTS idx_voice_sessions_note ON voice_sessions(note_id);
CREATE INDEX IF NOT EXISTS idx_voice_sessions_status ON voice_sessions(status);

-- ============================================
-- TRIGGER: Update updated_at timestamp
-- ============================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_notes_updated_at
    BEFORE UPDATE ON notes
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- VIEWS FOR CONVENIENCE
-- ============================================

-- View: Notes with group info and item counts
CREATE OR REPLACE VIEW v_notes_overview AS
SELECT
    n.id,
    n.title,
    n.content,
    n.summary,
    n.priority,
    n.is_active,
    n.follow_up_date,
    n.created_at,
    n.updated_at,
    g.id as group_id,
    g.name as group_name,
    g.color as group_color,
    COALESCE(item_stats.total_items, 0) as total_items,
    COALESCE(item_stats.checked_items, 0) as checked_items,
    COALESCE(att_stats.attachment_count, 0) as attachment_count
FROM notes n
LEFT JOIN note_groups g ON n.group_id = g.id
LEFT JOIN (
    SELECT
        note_id,
        COUNT(*) as total_items,
        COUNT(*) FILTER (WHERE is_checked = TRUE) as checked_items
    FROM note_items
    GROUP BY note_id
) item_stats ON n.id = item_stats.note_id
LEFT JOIN (
    SELECT
        note_id,
        COUNT(*) as attachment_count
    FROM note_attachments
    GROUP BY note_id
) att_stats ON n.id = att_stats.note_id;

-- ============================================
-- SAMPLE DATA (for development)
-- ============================================

-- Create some sample groups
INSERT INTO note_groups (name, position, color) VALUES
    ('Work', 1, '#FF5722'),
    ('Personal', 2, '#4CAF50'),
    ('Ideas', 3, '#2196F3')
ON CONFLICT (name) DO NOTHING;

-- Create sample note
INSERT INTO notes (title, content, group_id) VALUES
    ('Welcome to Claudine Notes',
     E'# Welcome!\n\nThis is your first note in Claudine Notes.\n\n## Features\n- Voice input\n- Markdown support\n- Checklists\n- Smart organization',
     (SELECT id FROM note_groups WHERE name = 'General' LIMIT 1)
    );

-- Add sample checklist items
INSERT INTO note_items (note_id, text, position) VALUES
    ((SELECT id FROM notes WHERE title = 'Welcome to Claudine Notes' LIMIT 1), 'Try voice input', 0),
    ((SELECT id FROM notes WHERE title = 'Welcome to Claudine Notes' LIMIT 1), 'Create a group', 1),
    ((SELECT id FROM notes WHERE title = 'Welcome to Claudine Notes' LIMIT 1), 'Share an article', 2);

-- Grant permissions (adjust username as needed)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO claudine_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO claudine_user;

-- ============================================
-- CLEANUP FUNCTIONS (for maintenance)
-- ============================================

-- Function to delete old completed sessions
CREATE OR REPLACE FUNCTION cleanup_old_voice_sessions(days INTEGER DEFAULT 30)
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM voice_sessions
    WHERE status = 'completed'
    AND ended_at < NOW() - INTERVAL '1 day' * days;

    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- Function to archive inactive notes
CREATE OR REPLACE FUNCTION archive_old_notes(days INTEGER DEFAULT 90)
RETURNS INTEGER AS $$
DECLARE
    archived_count INTEGER;
BEGIN
    UPDATE notes
    SET is_active = FALSE
    WHERE is_active = TRUE
    AND updated_at < NOW() - INTERVAL '1 day' * days
    AND follow_up_date IS NULL;

    GET DIAGNOSTICS archived_count = ROW_COUNT;
    RETURN archived_count;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- END OF SCHEMA
-- ============================================
