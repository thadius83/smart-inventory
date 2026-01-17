#!/usr/bin/env python3
"""
Migration: Add import_jobs table for bulk import tracking
Creates import_jobs table to track AliExpress and other bulk imports
"""
import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "../../data/inventory.db")

def run_migration():
    print("=" * 70)
    print("MIGRATION: Add Import Jobs Table")
    print("=" * 70)

    # Backup database first
    backup_path = DB_PATH + f".backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    print(f"\n1. Creating backup: {backup_path}")

    import shutil
    shutil.copy2(DB_PATH, backup_path)
    print("   ✓ Backup created")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # Create import_jobs table
        print("\n2. Creating import_jobs table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS import_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id VARCHAR(50) UNIQUE NOT NULL,

                -- Metadata
                source VARCHAR(50) NOT NULL,
                filename VARCHAR(255) NOT NULL,
                total_items INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                completed_at DATETIME,

                -- Status tracking
                status VARCHAR(20) DEFAULT 'pending' NOT NULL,
                current_stage VARCHAR(50),
                items_processed INTEGER DEFAULT 0,
                progress_percentage REAL DEFAULT 0.0,

                -- Result tracking
                items_imported INTEGER DEFAULT 0,
                items_skipped INTEGER DEFAULT 0,
                items_failed INTEGER DEFAULT 0,

                -- Error handling
                error TEXT,

                -- File paths
                checkpoint_file VARCHAR(500),
                preview_file VARCHAR(500),

                -- Configuration flags
                force_reprocess BOOLEAN DEFAULT 0,
                system_locked BOOLEAN DEFAULT 0
            )
        """)
        print("   ✓ Import jobs table created")

        # Create indexes
        print("\n3. Creating indexes...")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_import_jobs_job_id ON import_jobs(job_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_import_jobs_status ON import_jobs(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_import_jobs_source ON import_jobs(source)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_import_jobs_created_at ON import_jobs(created_at)")
        print("   ✓ Indexes created")

        # Commit changes
        conn.commit()
        print("\n" + "=" * 70)
        print("✓ MIGRATION COMPLETE")
        print("=" * 70)
        print(f"\nSummary:")
        print(f"  - Created import_jobs table")
        print(f"  - Created 4 indexes")
        print(f"  - Backup saved to: {backup_path}")
        print()

    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        print("Rolling back...")
        conn.rollback()
        print("Restoring from backup...")
        shutil.copy2(backup_path, DB_PATH)
        print("Database restored to pre-migration state")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    run_migration()
