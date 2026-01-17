"""
Locations API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel, ConfigDict
from ..database import get_db
from ..models import Location, Item

router = APIRouter(prefix="/api/locations", tags=["locations"])


class LocationCreate(BaseModel):
    """Schema for creating a location"""
    name: str
    parent_id: Optional[int] = None
    description: Optional[str] = None
    capacity: Optional[int] = None
    location_type: Optional[str] = None


class LocationUpdate(BaseModel):
    """Schema for updating a location"""
    name: Optional[str] = None
    parent_id: Optional[int] = None
    description: Optional[str] = None
    capacity: Optional[int] = None
    location_type: Optional[str] = None


class LocationResponse(BaseModel):
    """Schema for location response"""
    id: int
    name: str
    description: str | None = None
    parent_id: int | None = None
    capacity: int | None = None
    current_count: int = 0
    location_type: str | None = None

    model_config = ConfigDict(from_attributes=True)


@router.get("", response_model=List[LocationResponse])
def list_locations(db: Session = Depends(get_db)):
    """
    Get all locations
    """
    return db.query(Location).all()


@router.get("/{location_id}", response_model=LocationResponse)
def get_location(location_id: int, db: Session = Depends(get_db)):
    """
    Get a specific location by ID
    """
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    return location


@router.post("", response_model=LocationResponse, status_code=201)
def create_location(location_data: LocationCreate, db: Session = Depends(get_db)):
    """
    Create a new location
    """
    # Validate parent exists if provided
    if location_data.parent_id:
        parent = db.query(Location).filter(Location.id == location_data.parent_id).first()
        if not parent:
            raise HTTPException(status_code=400, detail="Parent location not found")

    # Check for duplicate name at same level
    query = db.query(Location).filter(Location.name == location_data.name)
    if location_data.parent_id:
        query = query.filter(Location.parent_id == location_data.parent_id)
    else:
        query = query.filter(Location.parent_id.is_(None))

    existing = query.first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Location '{location_data.name}' already exists at this level"
        )

    # Create location
    location = Location(**location_data.model_dump())
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


@router.put("/{location_id}", response_model=LocationResponse)
def update_location(location_id: int, location_data: LocationUpdate, db: Session = Depends(get_db)):
    """
    Update an existing location
    """
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")

    # Validate parent exists if provided
    if location_data.parent_id is not None:
        # Prevent self-reference
        if location_data.parent_id == location_id:
            raise HTTPException(status_code=400, detail="Location cannot be its own parent")

        parent = db.query(Location).filter(Location.id == location_data.parent_id).first()
        if not parent:
            raise HTTPException(status_code=400, detail="Parent location not found")

    # Update fields
    update_dict = location_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(location, field, value)

    db.commit()
    db.refresh(location)
    return location


@router.delete("/{location_id}", status_code=204)
def delete_location(location_id: int, db: Session = Depends(get_db)):
    """
    Delete a location (only if not in use)
    """
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")

    # Check if location has items
    items_count = db.query(Item).filter(Item.location_id == location_id).count()
    if items_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete location: {items_count} item(s) are assigned to this location"
        )

    # Check if location has children
    children_count = db.query(Location).filter(Location.parent_id == location_id).count()
    if children_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete location: it has {children_count} sub-location(s)"
        )

    db.delete(location)
    db.commit()
    return None
