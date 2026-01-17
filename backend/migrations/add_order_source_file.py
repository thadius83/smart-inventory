"""
Migration: Add source_file_path column to orders table for PDF linking
Date: 2026-01-03
"""
import sqlite3
from pathlib import Path

def migrate():
    """Add source_file_path column to orders table"""
    db_path = Path(__file__).parent.parent.parent / "data" / "inventory.db"

    if not db_path.exists():
        print(f"❌ Database not found at {db_path}")
        return False

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Check if column already exists
        cursor.execute("PRAGMA table_info(orders)")
        columns = [col[1] for col in cursor.fetchall()]

        if 'source_file_path' in columns:
            print("✅ Column 'source_file_path' already exists")
            return True

        # Add the column
        print("Adding 'source_file_path' column to orders table...")
        cursor.execute("""
            ALTER TABLE orders
            ADD COLUMN source_file_path VARCHAR(500) DEFAULT NULL
        """)

        # Create index for performance
        print("Creating index on source_file_path...")
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_orders_source_file
            ON orders(source_file_path)
        """)

        conn.commit()
        print("✅ Migration completed successfully")

        # Verify
        cursor.execute("SELECT COUNT(*) FROM orders")
        total_orders = cursor.fetchone()[0]
        print(f"📊 Total orders: {total_orders}")

        cursor.execute("SELECT COUNT(*) FROM orders WHERE source_file_path IS NOT NULL")
        orders_with_pdf = cursor.fetchone()[0]
        print(f"📄 Orders with PDF: {orders_with_pdf}")

        return True

    except Exception as e:
        conn.rollback()
        print(f"❌ Migration failed: {e}")
        return False

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
