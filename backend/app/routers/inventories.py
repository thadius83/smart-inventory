"""
Inventories API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List

from ..database import get_db
from ..models import Inventory, Item, Category
from ..schemas.inventory import (
    InventoryCreate,
    InventoryUpdate,
    InventoryResponse,
    InventoryStatsResponse
)

router = APIRouter(prefix="/api/inventories", tags=["inventories"])


@router.get("", response_model=List[InventoryResponse])
def list_inventories(db: Session = Depends(get_db)):
    """List all inventories"""
    inventories = db.query(Inventory).order_by(Inventory.is_default.desc(), Inventory.name).all()
    return inventories


@router.get("/stats", response_model=List[InventoryStatsResponse])
def get_inventory_stats(db: Session = Depends(get_db)):
    """Get inventories with statistics"""
    inventories = db.query(Inventory).order_by(Inventory.is_default.desc(), Inventory.name).all()

    results = []
    for inventory in inventories:
        # Count items (exclude deleted)
        item_count = db.query(func.count(Item.id)).filter(
            Item.inventory_id == inventory.id,
            Item.deleted_at.is_(None)
        ).scalar()

        # Count categories
        category_count = db.query(func.count(Category.id)).filter(
            Category.inventory_id == inventory.id
        ).scalar()

        # Calculate total value
        total_value = db.query(func.sum(Item.cost_per_unit * Item.quantity_total)).filter(
            Item.inventory_id == inventory.id,
            Item.deleted_at.is_(None)
        ).scalar() or 0.0

        results.append(InventoryStatsResponse(
            id=inventory.id,
            name=inventory.name,
            description=inventory.description,
            icon=inventory.icon,
            color=inventory.color,
            is_default=inventory.is_default,
            created_at=inventory.created_at,
            item_count=item_count,
            category_count=category_count,
            total_value=total_value
        ))

    return results


@router.get("/{inventory_id}", response_model=InventoryResponse)
def get_inventory(inventory_id: int, db: Session = Depends(get_db)):
    """Get single inventory"""
    inventory = db.query(Inventory).filter(Inventory.id == inventory_id).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found")

    return inventory


@router.post("", response_model=InventoryResponse, status_code=201)
def create_inventory(inventory_data: InventoryCreate, db: Session = Depends(get_db)):
    """Create new inventory"""
    # Check for duplicate name
    existing = db.query(Inventory).filter(Inventory.name == inventory_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Inventory '{inventory_data.name}' already exists")

    inventory = Inventory(**inventory_data.model_dump())
    db.add(inventory)
    db.commit()
    db.refresh(inventory)

    return inventory


@router.put("/{inventory_id}", response_model=InventoryResponse)
def update_inventory(inventory_id: int, inventory_data: InventoryUpdate, db: Session = Depends(get_db)):
    """Update existing inventory"""
    inventory = db.query(Inventory).filter(Inventory.id == inventory_id).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found")

    # Check for duplicate name if name is being changed
    if inventory_data.name and inventory_data.name != inventory.name:
        existing = db.query(Inventory).filter(Inventory.name == inventory_data.name).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Inventory '{inventory_data.name}' already exists")

    # Update only provided fields
    update_data = inventory_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(inventory, field, value)

    db.commit()
    db.refresh(inventory)

    return inventory


@router.delete("/{inventory_id}", status_code=204)
def delete_inventory(inventory_id: int, db: Session = Depends(get_db)):
    """
    Delete inventory
    Prevents deletion if inventory has items or categories
    """
    inventory = db.query(Inventory).filter(Inventory.id == inventory_id).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found")

    # Prevent deletion of default inventory
    if inventory.is_default:
        raise HTTPException(status_code=400, detail="Cannot delete default inventory")

    # Check if inventory has items
    item_count = db.query(func.count(Item.id)).filter(
        Item.inventory_id == inventory_id,
        Item.deleted_at.is_(None)
    ).scalar()

    if item_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete inventory: {item_count} item(s) still assigned to this inventory"
        )

    # Check if inventory has categories
    category_count = db.query(func.count(Category.id)).filter(
        Category.inventory_id == inventory_id
    ).scalar()

    if category_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete inventory: {category_count} category(ies) assigned to this inventory"
        )

    db.delete(inventory)
    db.commit()

    return None
