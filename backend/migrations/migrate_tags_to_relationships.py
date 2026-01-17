"""
Migration: Convert tags from TEXT to many-to-many relationships
Run once after model changes are deployed
"""
import sys
from pathlib import Path
import re

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.database import SessionLocal
from app.models.item import Item
from app.models.tag import Tag

def normalize_tag(tag: str) -> str:
    """Normalize tag name (lowercase, hyphenated, no special chars)"""
    tag = tag.lower().strip()
    tag = re.sub(r'[^\w\s-]', '', tag)
    tag = re.sub(r'[\s_]+', '-', tag)
    return tag

def migrate():
    db = SessionLocal()

    try:
        print("Starting tag migration...")

        # Get all items with tags_text
        items = db.query(Item).filter(Item.tags_text.isnot(None)).all()
        print(f"Found {len(items)} items with tags")

        tag_cache = {}  # {tag_name: Tag object}
        migrated_count = 0

        for item in items:
            if not item.tags_text or not item.tags_text.strip():
                continue

            # Parse comma-separated tags
            tag_names = [t.strip() for t in item.tags_text.split(',') if t.strip()]

            for tag_name in tag_names:
                normalized = normalize_tag(tag_name)
                if not normalized:
                    continue

                # Get or create Tag
                if normalized not in tag_cache:
                    tag = db.query(Tag).filter(Tag.name == normalized).first()
                    if not tag:
                        tag = Tag(name=normalized, usage_count=0)
                        db.add(tag)
                        db.flush()
                        print(f"  Created tag: {normalized}")
                    tag_cache[normalized] = tag

                tag = tag_cache[normalized]

                # Link item to tag (avoid duplicates)
                if tag not in item.tags:
                    item.tags.append(tag)
                    tag.usage_count += 1
                    migrated_count += 1

        db.commit()
        print(f"\nMigration complete!")
        print(f"Total items processed: {len(items)}")
        print(f"Total tags created: {len(tag_cache)}")
        print(f"Total relationships created: {migrated_count}")

    except Exception as e:
        db.rollback()
        print(f"ERROR: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    migrate()
