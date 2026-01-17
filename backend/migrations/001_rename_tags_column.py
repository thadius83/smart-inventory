"""
Migration: Rename tags column to tags_text
Run this BEFORE the tag relationship migration
"""
import sqlite3
from pathlib import Path

# Database path
DB_PATH = Path(__file__).parent.parent.parent / "data" / "inventory.db"

def migrate():
    print(f"Renaming tags column in database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # SQLite doesn't support ALTER COLUMN RENAME directly
        # We need to:
        # 1. Add new column tags_text
        # 2. Copy data from tags to tags_text
        # 3. Drop old tags column (optional, can keep for safety)

        print("Step 1: Adding tags_text column...")
        cursor.execute("ALTER TABLE items ADD COLUMN tags_text TEXT")

        print("Step 2: Copying data from tags to tags_text...")
        cursor.execute("UPDATE items SET tags_text = tags WHERE tags IS NOT NULL")

        print("Step 3: Verifying data copied...")
        cursor.execute("SELECT COUNT(*) FROM items WHERE tags IS NOT NULL")
        old_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM items WHERE tags_text IS NOT NULL")
        new_count = cursor.fetchone()[0]
        print(f"  Old tags column: {old_count} items")
        print(f"  New tags_text column: {new_count} items")

        if old_count == new_count:
            print("  ✓ Data copied successfully!")
        else:
            print("  ✗ WARNING: Counts don't match!")

        # Note: NOT dropping old column for safety - can do manually later if desired
        # cursor.execute("ALTER TABLE items DROP COLUMN tags")

        conn.commit()
        print("\nMigration complete!")
        print("Note: Old 'tags' column preserved for safety. Can be dropped manually if desired.")

    except sqlite3.Error as e:
        conn.rollback()
        print(f"ERROR: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
