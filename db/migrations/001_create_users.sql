-- Migration 001: Create users and authentication tables
-- Created: 2025-11-09
-- Purpose: Multi-user support with OAuth and email/password authentication

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    display_name VARCHAR(255),
    password_hash VARCHAR(255),  -- Nullable for OAuth-only users
    provider VARCHAR(50) NOT NULL DEFAULT 'email',  -- google, microsoft, email, etc
    provider_user_id VARCHAR(255),  -- External OAuth provider user ID
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- User calendar tokens (replaces global token files)
CREATE TABLE IF NOT EXISTS user_calendar_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider VARCHAR(50) NOT NULL,  -- 'o365' or 'google'
    access_token TEXT,  -- Will be encrypted
    refresh_token TEXT,  -- Will be encrypted
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, provider)  -- One token set per provider per user
);

-- User sessions (JWT tokens for app authentication)
CREATE TABLE IF NOT EXISTS user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    jwt_token TEXT NOT NULL,
    device_id VARCHAR(255),  -- Optional: track device
    device_name VARCHAR(255),  -- Optional: "Nicole's Pixel 7"
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Update user_settings to be user-specific (if table exists)
-- Add user_id column to existing user_settings table
DO $$
BEGIN
    IF EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'user_settings') THEN
        -- Add user_id column if not exists
        IF NOT EXISTS (SELECT FROM information_schema.columns
                      WHERE table_name = 'user_settings' AND column_name = 'user_id') THEN
            ALTER TABLE user_settings ADD COLUMN user_id UUID REFERENCES users(id) ON DELETE CASCADE;
        END IF;
    END IF;
END $$;

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_provider ON users(provider, provider_user_id);
CREATE INDEX IF NOT EXISTS idx_calendar_tokens_user ON user_calendar_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_token ON user_sessions(jwt_token);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON user_sessions(expires_at);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updated_at
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_calendar_tokens_updated_at BEFORE UPDATE ON user_calendar_tokens
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
