"""
Migration 014: Fix orphaned reserved stock
Date: 2026-01-10
Description: Detect and fix items with quantity_reserved that doesn't match BOM allocations
             (handles phantom reservations from old migrations or bugs)
"""
import sqlite3
from datetime import datetime, timezone

def migrate(db_path):
    """Fix orphaned reserved stock"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Find items where quantity_reserved doesn't match actual BOM allocations
        cursor.execute("""
            SELECT
                i.id,
                i.sku,
                i.title,
                i.quantity_reserved,
                i.quantity_available,
                COALESCE(SUM(b.quantity_allocated), 0) as actual_allocated
            FROM items i
            LEFT JOIN bom_items b ON i.id = b.item_id
            WHERE i.quantity_reserved > 0
            GROUP BY i.id
            HAVING i.quantity_reserved != actual_allocated
        """)

        orphaned_items = cursor.fetchall()

        if not orphaned_items:
            print("✓ No orphaned reservations found")
            return

        print(f"Found {len(orphaned_items)} items with orphaned reservations:")

        for item_id, sku, title, reserved, available, actual_allocated in orphaned_items:
            phantom_stock = reserved - actual_allocated
            new_reserved = actual_allocated
            new_available = available + phantom_stock

            print(f"\n  Item #{item_id}: {sku}")
            print(f"    Reserved: {reserved} → {new_reserved}")
            print(f"    Available: {available} → {new_available}")
            print(f"    Phantom stock returned: {phantom_stock}")

            # Update quantities
            cursor.execute("""
                UPDATE items
                SET quantity_reserved = ?,
                    quantity_available = ?
                WHERE id = ?
            """, (new_reserved, new_available, item_id))

            # Create audit transaction
            cursor.execute("""
                INSERT INTO transactions (
                    item_id,
                    transaction_type,
                    quantity_change,
                    quantity_before,
                    quantity_after,
                    reason,
                    notes,
                    user,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item_id,
                'adjust',
                phantom_stock,
                available,
                new_available,
                'data_fix',
                f'Migration 014: Fixed orphaned reservation. Released {phantom_stock} phantom reserved units (reserved was {reserved}, actual BOM allocations: {actual_allocated})',
                'system',
                datetime.now(timezone.utc).isoformat()
            ))

        conn.commit()
        print(f"\n✓ Migration 014 complete: Fixed {len(orphaned_items)} items with orphaned reservations")

    except Exception as e:
        conn.rollback()
        print(f"✗ Migration 014 failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    import sys
    from pathlib import Path

    # Get database path from arg or use default
    if len(sys.argv) > 1:
        db_path = sys.argv[1]
    else:
        project_root = Path(__file__).parent.parent.parent
        db_path = project_root / "data" / "inventory.db"

    print(f"Running migration 014 on: {db_path}")
    migrate(str(db_path))
