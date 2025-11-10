#!/usr/bin/env python3
"""
Migration script: Move isPrimary flag from token files to user_settings database
"""

import json
import sys
from pathlib import Path

# Add app directory to path
sys.path.insert(0, '/app')

from app.config import settings
from app.services.user_settings_db import get_settings_db
from cryptography.fernet import Fernet


def migrate_o365_primary():
    """Migrate isPrimary from O365 token file"""
    token_file = Path("/app/data/o365_tokens.enc")

    if not token_file.exists():
        print("❌ O365 token file not found")
        return False

    try:
        # Initialize cipher
        key = settings.TOKEN_ENCRYPTION_KEY
        if key == "PLACEHOLDER":
            cipher = Fernet(Fernet.generate_key())
        else:
            cipher = Fernet(key.encode())

        # Load and decrypt tokens
        encrypted_data = token_file.read_bytes()
        decrypted_data = cipher.decrypt(encrypted_data)
        tokens_data = json.loads(decrypted_data)

        print(f"📋 Found {len(tokens_data)} user(s) in O365 tokens")

        # Check for isPrimary flag
        settings_db = get_settings_db()
        migrated = 0

        for user_id, token_info in tokens_data.items():
            if token_info.get("isPrimary"):
                print(f"✅ Migrating O365 as primary for user: {user_id}")
                settings_db.set_primary_provider(user_id, "o365")
                migrated += 1

        return migrated > 0

    except Exception as e:
        print(f"❌ Error migrating O365: {e}")
        return False


def migrate_google_primary():
    """Migrate isPrimary from Google token file"""
    # Try both old and new file names
    token_files = [
        Path("/app/data/google_tokens.enc"),
        Path("/app/data/google_tokens.json")
    ]

    token_file = None
    for tf in token_files:
        if tf.exists():
            token_file = tf
            break

    if not token_file:
        print("❌ Google token file not found")
        return False

    try:
        # Initialize cipher
        key = settings.TOKEN_ENCRYPTION_KEY
        if key == "PLACEHOLDER":
            cipher = Fernet(Fernet.generate_key())
        else:
            cipher = Fernet(key.encode())

        # Load tokens (encrypted or plain JSON)
        if token_file.suffix == ".enc":
            encrypted_data = token_file.read_bytes()
            decrypted_data = cipher.decrypt(encrypted_data)
            tokens_data = json.loads(decrypted_data)
        else:
            # Plain JSON
            with open(token_file) as f:
                tokens_data = json.load(f)

        print(f"📋 Found {len(tokens_data)} user(s) in Google tokens")

        # Check for isPrimary flag
        settings_db = get_settings_db()
        migrated = 0

        for user_id, token_info in tokens_data.items():
            if token_info.get("isPrimary"):
                print(f"✅ Migrating Google as primary for user: {user_id}")
                settings_db.set_primary_provider(user_id, "google")
                migrated += 1

        return migrated > 0

    except Exception as e:
        print(f"❌ Error migrating Google: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("🔄 Starting isPrimary migration...")
    print()

    o365_migrated = migrate_o365_primary()
    print()
    google_migrated = migrate_google_primary()
    print()

    if o365_migrated or google_migrated:
        print("✅ Migration completed successfully!")

        # Show results
        print("\n📊 Current settings:")
        from app.services.user_settings_db import get_settings_db
        settings_db = get_settings_db()

        import sqlite3
        conn = sqlite3.connect('/app/data/user_settings.db')
        cursor = conn.cursor()
        cursor.execute('SELECT user_id, primary_provider FROM user_settings')
        rows = cursor.fetchall()

        for row in rows:
            print(f"  User: {row[0]} -> Primary: {row[1]}")

        conn.close()
    else:
        print("⚠️  No isPrimary flags found in token files")
        print("   User will need to set primary calendar manually")
