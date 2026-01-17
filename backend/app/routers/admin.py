"""Admin operations router - database backup/restore/reset"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from datetime import datetime
import os
import shutil
from pathlib import Path
from typing import List
from sqlalchemy.orm import Session
from ..database import DATA_DIR, get_db, Base, engine
from ..models.item import Item
from ..models.transaction import Transaction
from ..models.category import Category
from ..models.order import Order
from ..models.location import Location
from ..models.inventory import Inventory
from ..models.import_job import ImportJob
from ..models.tag import Tag  # Import Tag for database reset to work
from ..config.categories_schema import CATEGORY_SCHEMA

router = APIRouter(prefix="/api/admin", tags=["admin"])


class ResetConfirmation(BaseModel):
    confirmation: str

# Database paths
DB_PATH = DATA_DIR / "inventory.db"
BACKUP_DIR = DATA_DIR / "backups"
MAX_BACKUPS = 10

# Ensure backup directory exists
BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def get_backup_filename() -> str:
    """Generate backup filename with timestamp"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"inventory_{timestamp}.db"


def cleanup_old_backups():
    """Keep only the most recent MAX_BACKUPS backups"""
    backups = sorted(BACKUP_DIR.glob("inventory_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_backup in backups[MAX_BACKUPS:]:
        old_backup.unlink()


@router.post("/backup/create")
def create_backup():
    """Create a server-side backup without downloading"""
    if not DB_PATH.exists():
        raise HTTPException(status_code=404, detail="Database file not found")

    backup_filename = get_backup_filename()
    backup_path = BACKUP_DIR / backup_filename

    shutil.copy2(DB_PATH, backup_path)
    cleanup_old_backups()

    return {
        "success": True,
        "filename": backup_filename,
        "size_mb": round(backup_path.stat().st_size / 1024 / 1024, 2),
        "message": "Backup created successfully"
    }


@router.get("/backup/download/current")
def download_current_database():
    """Download the current live database"""
    if not DB_PATH.exists():
        raise HTTPException(status_code=404, detail="Database file not found")

    return FileResponse(
        path=str(DB_PATH),
        filename=f"inventory_current_{datetime.now().strftime('%Y%m%d')}.db",
        media_type="application/x-sqlite3"
    )


@router.get("/backup/download/{filename}")
def download_specific_backup(filename: str):
    """Download a specific backup file"""
    backup_path = BACKUP_DIR / filename

    if not backup_path.exists():
        raise HTTPException(status_code=404, detail="Backup file not found")

    # Security: Ensure the file is within backups directory
    if not str(backup_path.resolve()).startswith(str(BACKUP_DIR.resolve())):
        raise HTTPException(status_code=403, detail="Access denied")

    return FileResponse(
        path=str(backup_path),
        filename=filename,
        media_type="application/x-sqlite3"
    )


@router.post("/backup/restore/upload")
async def restore_backup(file: UploadFile = File(...)):
    """Restore database from uploaded backup file"""
    if not file.filename.endswith(".db"):
        raise HTTPException(status_code=400, detail="Only .db files are allowed")

    # Create backup of current database before restoring
    if DB_PATH.exists():
        pre_restore_backup = BACKUP_DIR / f"pre_restore_{get_backup_filename()}"
        shutil.copy2(DB_PATH, pre_restore_backup)

    # Write uploaded file to temporary location
    temp_path = DB_PATH.parent / f"temp_{file.filename}"
    try:
        content = await file.read()
        temp_path.write_bytes(content)

        # Validate it's a SQLite database (basic check)
        if not content.startswith(b"SQLite format 3"):
            temp_path.unlink()
            raise HTTPException(status_code=400, detail="Invalid SQLite database file")

        # Replace current database
        shutil.move(str(temp_path), str(DB_PATH))

        # Dispose all database connections to prevent stale connection errors
        engine.dispose()

        # Cleanup old backups
        cleanup_old_backups()

        return {
            "success": True,
            "message": "Database restored successfully",
            "backup_created": str(pre_restore_backup.name) if DB_PATH.exists() else None
        }

    except Exception as e:
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(status_code=500, detail=f"Restore failed: {str(e)}")


@router.post("/backup/restore/{filename}")
async def restore_from_backup(filename: str):
    """Restore database from a server-side backup"""
    backup_path = BACKUP_DIR / filename

    if not backup_path.exists():
        raise HTTPException(status_code=404, detail="Backup file not found")

    # Security: Ensure the file is within backups directory
    if not str(backup_path.resolve()).startswith(str(BACKUP_DIR.resolve())):
        raise HTTPException(status_code=403, detail="Access denied")

    # Create backup of current database before restoring
    if DB_PATH.exists():
        pre_restore_backup = BACKUP_DIR / f"pre_restore_{get_backup_filename()}"
        shutil.copy2(DB_PATH, pre_restore_backup)

    try:
        # Validate it's a SQLite database
        with open(backup_path, 'rb') as f:
            header = f.read(16)
            if not header.startswith(b"SQLite format 3"):
                raise HTTPException(status_code=400, detail="Invalid SQLite database file")

        # Replace current database with backup
        shutil.copy2(backup_path, DB_PATH)

        # Dispose all database connections to prevent stale connection errors
        engine.dispose()

        # Cleanup old backups
        cleanup_old_backups()

        return {
            "success": True,
            "message": f"Database restored from {filename}",
            "backup_created": str(pre_restore_backup.name) if 'pre_restore_backup' in locals() else None
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Restore failed: {str(e)}")


@router.get("/backup/list")
def list_backups():
    """List all available backup files"""
    backups = sorted(BACKUP_DIR.glob("inventory_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)

    return {
        "backups": [
            {
                "filename": backup.name,
                "size_mb": round(backup.stat().st_size / 1024 / 1024, 2),
                "created_at": datetime.fromtimestamp(backup.stat().st_mtime).isoformat()
            }
            for backup in backups
        ],
        "total": len(backups),
        "max_backups": MAX_BACKUPS
    }


@router.get("/database/stats")
def get_database_stats(db: Session = Depends(get_db)):
    """Get database statistics for display before reset"""
    return {
        "items": db.query(Item).count(),
        "transactions": db.query(Transaction).count(),
        "categories": db.query(Category).count(),
        "orders": db.query(Order).count(),
        "locations": db.query(Location).count(),
        "inventories": db.query(Inventory).count()
    }


@router.post("/database/reset")
def reset_database(request: ResetConfirmation, db: Session = Depends(get_db)):
    """Reset database - DELETE ALL DATA and reinitialize schema

    DANGER: This will delete all data!
    - Creates automatic backup first (prefix: pre_reset_)
    - Drops all tables
    - Recreates schema
    - Repopulates default inventory and categories
    """
    # Validate confirmation phrase
    if request.confirmation != "DELETE ALL DATA":
        raise HTTPException(status_code=400, detail="Invalid confirmation phrase")

    # Create automatic backup
    if not DB_PATH.exists():
        raise HTTPException(status_code=404, detail="Database file not found")

    backup_filename = f"pre_reset_{get_backup_filename()}"
    backup_path = BACKUP_DIR / backup_filename
    shutil.copy2(DB_PATH, backup_path)
    cleanup_old_backups()

    try:
        # Close the injected session
        db.close()

        # Dispose of all connections in the pool
        engine.dispose()

        # Drop all tables
        Base.metadata.drop_all(bind=engine)

        # Recreate all tables
        Base.metadata.create_all(bind=engine)

        # Get new session
        from ..database import SessionLocal
        new_db = SessionLocal()

        try:
            # Create default inventory
            default_inventory = Inventory(
                id=1,
                name="Main Inventory",
                description="Default inventory",
                icon="📦",
                is_default=True
            )
            new_db.add(default_inventory)
            new_db.commit()

            # Repopulate categories from schema
            category_map = {}

            # Iterate over category schema (dict format)
            for cat_name, cat_data in CATEGORY_SCHEMA.items():
                category = Category(
                    name=cat_name,
                    parent_id=None,
                    description=cat_data.get("description"),
                    icon="📦"
                )
                new_db.add(category)
                new_db.flush()
                category_map[cat_name] = category.id

                # Create subcategories
                for subcat_name in cat_data.get("subcategories", []):
                    subcategory = Category(
                        name=subcat_name,
                        parent_id=category.id,
                        icon="📦"
                    )
                    new_db.add(subcategory)

            new_db.commit()

            return {
                "success": True,
                "message": "Database reset successfully",
                "backup_created": backup_filename,
                "stats": {
                    "inventories": 1,
                    "categories": new_db.query(Category).count(),
                    "items": 0,
                    "transactions": 0
                }
            }

        finally:
            new_db.close()

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")


@router.get("/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get dashboard statistics"""
    from sqlalchemy import func

    # Get order count
    order_count = db.query(Order).count()

    # Get total items (non-deleted)
    item_count = db.query(Item).filter(Item.deleted_at.is_(None)).count()

    # Get category count
    category_count = db.query(Category).count()

    # Get total inventory value
    total_value = db.query(func.sum(Item.quantity_total * Item.cost_per_unit))\
        .filter(Item.deleted_at.is_(None))\
        .scalar() or 0

    return {
        "orders": order_count,
        "items": item_count,
        "categories": category_count,
        "total_value": round(float(total_value), 2)
    }
