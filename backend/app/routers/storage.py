"""
Storage API endpoints - Container tracking and stats
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from pydantic import BaseModel
from ..database import get_db
from ..models import Item

router = APIRouter(prefix="/api/storage", tags=["storage"])


class ContainerStats(BaseModel):
    """Container with item count"""
    container: str
    item_count: int


@router.get("/containers", response_model=List[ContainerStats])
def get_container_stats(db: Session = Depends(get_db)):
    """
    Get all storage containers with item counts
    Only returns containers with active (non-deleted) items
    """
    results = db.query(
        Item.storage_container,
        func.count(Item.id).label('item_count')
    ).filter(
        Item.deleted_at.is_(None),
        Item.storage_container.isnot(None),
        Item.storage_container != ''
    ).group_by(
        Item.storage_container
    ).order_by(
        Item.storage_container
    ).all()

    return [
        ContainerStats(container=container, item_count=count)
        for container, count in results
    ]


@router.get("/containers/autocomplete", response_model=List[str])
def get_container_autocomplete(db: Session = Depends(get_db)):
    """
    Get list of all container names for autocomplete
    """
    results = db.query(Item.storage_container).filter(
        Item.deleted_at.is_(None),
        Item.storage_container.isnot(None),
        Item.storage_container != ''
    ).distinct().order_by(Item.storage_container).all()

    return [r[0] for r in results]
