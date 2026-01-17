"""
Fix double category names in database

Issue: Some subcategories have names like "Other > Home & Kitchen"
when they should just be "Home & Kitchen"

This script strips the parent path from subcategory names.
"""
import sqlite3
import os

# Database path
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'data', 'inventory.db')

def fix_category_names():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # Get all subcategories (those with parent_id)
        cursor.execute("""
            SELECT c.id, c.name, c.parent_id, p.name as parent_name
            FROM categories c
            JOIN categories p ON c.parent_id = p.id
            WHERE c.parent_id IS NOT NULL
        """)

        subcategories = cursor.fetchall()

        fixed_count = 0
        for cat_id, cat_name, parent_id, parent_name in subcategories:
            # Check if the subcategory name contains " > "
            if ' > ' in cat_name:
                # Extract just the last part (the actual subcategory name)
                parts = cat_name.split(' > ')
                new_name = parts[-1].strip()

                print(f"Fixing category {cat_id}: '{cat_name}' → '{new_name}'")

                # Update the category name
                cursor.execute("""
                    UPDATE categories
                    SET name = ?
                    WHERE id = ?
                """, (new_name, cat_id))

                fixed_count += 1

        conn.commit()
        print(f"\nFixed {fixed_count} category names")

    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("Fixing double category names...")
    fix_category_names()
    print("Done!")
