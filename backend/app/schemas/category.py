"""
Pydantic schemas for Category API
"""
from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime


class CategoryBase(BaseModel):
    """Base category fields"""
    name: str
    parent_id: Optional[int] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None


class CategoryCreate(CategoryBase):
    """Schema for creating categories"""
    pass


class CategoryUpdate(BaseModel):
    """Schema for updating categories - all fields optional"""
    name: Optional[str] = None
    parent_id: Optional[int] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None


class CategoryResponse(CategoryBase):
    """Schema for returning categories"""
    id: int
    item_count: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CategoryTree(CategoryResponse):
    """Hierarchical category structure"""
    children: List['CategoryTree'] = []
