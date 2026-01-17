#!/usr/bin/env python3
"""
Migration: Add multi-inventory support
Creates inventories table and adds inventory_id to items and categories
"""
import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "../../data/inventory.db")

def run_migration():
    print("=" * 70)
    print("MIGRATION: Add Multi-Inventory Support")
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
        # Step 1: Create inventories table
        print("\n2. Creating inventories table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS inventories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(255) NOT NULL UNIQUE,
                description TEXT,
                icon VARCHAR(50),
                color VARCHAR(7),
                is_default BOOLEAN DEFAULT 0,
                ai_keywords JSON,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_inventories_name ON inventories(name)")
        print("   ✓ Inventories table created")

        # Step 2: Insert default inventory
        print("\n3. Creating default inventory...")
        cursor.execute("""
            INSERT INTO inventories (name, description, icon, color, is_default, ai_keywords)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "Main Inventory",
            "Default inventory for existing items",
            "📦",
            "#3B82F6",
            1,
            '["electronics", "components", "parts", "tools", "supplies"]'
        ))
        default_inventory_id = cursor.lastrowid
        print(f"   ✓ Default inventory created (ID: {default_inventory_id})")

        # Step 3: Add inventory_id to items table
        print("\n4. Adding inventory_id column to items table...")
        try:
            cursor.execute("ALTER TABLE items ADD COLUMN inventory_id INTEGER")
            cursor.execute("CREATE INDEX idx_items_inventory_id ON items(inventory_id)")
            print("   ✓ Column added")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e).lower():
                print("   ⚠ Column already exists, skipping")
            else:
                raise

        # Step 4: Update all existing items to use default inventory
        print("\n5. Assigning existing items to default inventory...")
        cursor.execute("UPDATE items SET inventory_id = ? WHERE inventory_id IS NULL", (default_inventory_id,))
        updated_items = cursor.rowcount
        print(f"   ✓ Updated {updated_items} items")

        # Step 5: Add inventory_id to categories table
        print("\n6. Adding inventory_id column to categories table...")
        try:
            cursor.execute("ALTER TABLE categories ADD COLUMN inventory_id INTEGER")
            cursor.execute("CREATE INDEX idx_categories_inventory_id ON categories(inventory_id)")
            print("   ✓ Column added")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e).lower():
                print("   ⚠ Column already exists, skipping")
            else:
                raise

        # Step 6: Update all existing categories to use default inventory
        print("\n7. Assigning existing categories to default inventory...")
        cursor.execute("UPDATE categories SET inventory_id = ? WHERE inventory_id IS NULL", (default_inventory_id,))
        updated_categories = cursor.rowcount
        print(f"   ✓ Updated {updated_categories} categories")

        # Commit changes
        conn.commit()
        print("\n" + "=" * 70)
        print("✓ MIGRATION COMPLETE")
        print("=" * 70)
        print(f"\nSummary:")
        print(f"  - Created inventories table")
        print(f"  - Created default inventory (ID: {default_inventory_id})")
        print(f"  - Updated {updated_items} items")
        print(f"  - Updated {updated_categories} categories")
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
