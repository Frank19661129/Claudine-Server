"""
Database connection and utilities for Claudine Server
Part of Claudine Suite by Franklab
"""

import os
from databases import Database
from typing import Optional

# Database URL from environment variable
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://claudine:claudine@localhost:5432/claudine_notes")

# Global database instance
database: Optional[Database] = None


async def get_database() -> Database:
    """Get database instance, create if doesn't exist"""
    global database
    if database is None:
        database = Database(DATABASE_URL)
        await database.connect()
    return database


async def connect_database():
    """Connect to database on startup"""
    global database
    if database is None:
        database = Database(DATABASE_URL)
    await database.connect()
    print(f"✅ Database connected: {DATABASE_URL}")


async def disconnect_database():
    """Disconnect from database on shutdown"""
    global database
    if database is not None:
        await database.disconnect()
        print("✅ Database disconnected")
