"""
Pydantic schemas for Inventory API
"""
from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime


class InventoryBase(BaseModel):
    """Base inventory fields"""
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None


class InventoryCreate(InventoryBase):
    """Schema for creating inventories"""
    ai_keywords: Optional[list[str]] = None


class InventoryUpdate(BaseModel):
    """Schema for updating inventories - all fields optional"""
    name: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    ai_keywords: Optional[list[str]] = None


class InventoryResponse(InventoryBase):
    """Schema for returning inventories"""
    id: int
    is_default: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InventoryStatsResponse(InventoryResponse):
    """Inventory with statistics"""
    item_count: int = 0
    category_count: int = 0
    total_value: float = 0.0
