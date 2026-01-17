"""
Migration 013: Add missing columns to projects table
Date: 2026-01-10
Description: Add quantity column to projects table if it doesn't exist
             (handles database restores from before this column was added)
"""
import sqlite3
from pathlib import Path

def migrate(db_path):
    """Add missing columns to projects table"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Check if projects table exists
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name='projects'
        """)
        if not cursor.fetchone():
            print("⚠ Projects table doesn't exist, skipping migration 013")
            return

        # Get existing columns
        cursor.execute("PRAGMA table_info(projects)")
        columns = {row[1] for row in cursor.fetchall()}

        # Add quantity column if missing
        if 'quantity' not in columns:
            print("✓ Adding 'quantity' column to projects table")
            cursor.execute("""
                ALTER TABLE projects
                ADD COLUMN quantity INTEGER DEFAULT 1 NOT NULL
            """)
            conn.commit()
            print("✓ Migration 013 complete: quantity column added")
        else:
            print("⚠ Column 'quantity' already exists, skipping")

    except Exception as e:
        conn.rollback()
        print(f"✗ Migration 013 failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    # For testing
    import sys
    from pathlib import Path

    # Get database path from arg or use default
    if len(sys.argv) > 1:
        db_path = sys.argv[1]
    else:
        project_root = Path(__file__).parent.parent.parent
        db_path = project_root / "data" / "inventory.db"

    print(f"Running migration 013 on: {db_path}")
    migrate(str(db_path))
