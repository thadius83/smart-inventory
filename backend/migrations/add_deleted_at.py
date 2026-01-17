"""
Migration: Add deleted_at column for soft delete functionality
Date: 2025-12-31
"""
import sqlite3
from pathlib import Path

def migrate():
    """Add deleted_at column to items table"""
    db_path = Path(__file__).parent.parent.parent / "data" / "inventory.db"

    if not db_path.exists():
        print(f"❌ Database not found at {db_path}")
        return False

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Check if column already exists
        cursor.execute("PRAGMA table_info(items)")
        columns = [col[1] for col in cursor.fetchall()]

        if 'deleted_at' in columns:
            print("✅ Column 'deleted_at' already exists")
            return True

        # Add the column
        print("Adding 'deleted_at' column to items table...")
        cursor.execute("""
            ALTER TABLE items
            ADD COLUMN deleted_at DATETIME DEFAULT NULL
        """)

        # Create index for performance
        print("Creating index on deleted_at...")
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_items_deleted_at
            ON items(deleted_at)
        """)

        conn.commit()
        print("✅ Migration completed successfully")

        # Verify
        cursor.execute("SELECT COUNT(*) FROM items WHERE deleted_at IS NULL")
        active_count = cursor.fetchone()[0]
        print(f"📊 Active items: {active_count}")

        return True

    except Exception as e:
        conn.rollback()
        print(f"❌ Migration failed: {e}")
        return False

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
