"""
Pydantic schemas for Project and BOM Item API
"""
from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal


# ========================================
# Project Schemas
# ========================================

class ProjectBase(BaseModel):
    """Base project fields"""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    status: str = 'planning'
    estimated_cost: Optional[Decimal] = None
    notes: Optional[str] = None
    tags_text: Optional[str] = None


class ProjectCreate(ProjectBase):
    """Schema for creating a project"""
    pass


class ProjectUpdate(BaseModel):
    """Schema for updating a project"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[str] = None
    estimated_cost: Optional[Decimal] = None
    actual_cost: Optional[Decimal] = None
    notes: Optional[str] = None
    tags_text: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ProjectResponse(ProjectBase):
    """Schema for returning a project"""
    id: int
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    actual_cost: Optional[Decimal] = None
    bom_item_count: Optional[int] = None
    total_needed: Optional[int] = None
    total_allocated: Optional[int] = None
    total_used: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


# ========================================
# BOM Item Schemas
# ========================================

class BOMItemBase(BaseModel):
    """Base BOM item fields"""
    item_id: Optional[int] = None
    item_title: Optional[str] = Field(None, max_length=500)
    quantity_needed: int = Field(..., ge=1)
    estimated_cost_per_unit: Optional[Decimal] = None
    notes: Optional[str] = None
    is_optional: bool = False
    category: Optional[str] = Field(None, max_length=255)


class BOMItemCreate(BOMItemBase):
    """Schema for creating a BOM item"""
    pass


class BOMItemUpdate(BaseModel):
    """Schema for updating a BOM item"""
    item_id: Optional[int] = None
    item_title: Optional[str] = Field(None, max_length=500)
    quantity_needed: Optional[int] = Field(None, ge=1)
    quantity_allocated: Optional[int] = Field(None, ge=0)
    quantity_used: Optional[int] = Field(None, ge=0)
    estimated_cost_per_unit: Optional[Decimal] = None
    notes: Optional[str] = None
    is_optional: Optional[bool] = None
    category: Optional[str] = Field(None, max_length=255)


class BOMItemResponse(BOMItemBase):
    """Schema for returning a BOM item"""
    id: int
    project_id: int
    quantity_allocated: int
    quantity_used: int
    created_at: datetime

    # Enriched fields (from joined item)
    item_sku: Optional[str] = None
    item_category: Optional[str] = None
    item_location: Optional[str] = None
    item_quantity_available: Optional[int] = None
    item_cost_per_unit: Optional[Decimal] = None

    model_config = ConfigDict(from_attributes=True)


# ========================================
# Combined Schemas
# ========================================

class ProjectWithBOM(ProjectResponse):
    """Project with full BOM details"""
    bom_items: List[BOMItemResponse] = []


class ProjectSummary(BaseModel):
    """Lightweight project summary for lists"""
    id: int
    name: str
    status: str
    created_at: datetime
    bom_item_count: int
    estimated_cost: Optional[Decimal] = None
    actual_cost: Optional[Decimal] = None

    model_config = ConfigDict(from_attributes=True)


# ========================================
# Request/Response Models
# ========================================

class AllocateStockRequest(BaseModel):
    """Request to allocate stock to a BOM item"""
    bom_item_id: int
    quantity: int = Field(..., ge=1)


class AllocateStockResponse(BaseModel):
    """Response for stock allocation"""
    success: bool
    message: str
    bom_item: BOMItemResponse
    transaction_id: Optional[int] = None


class UseStockRequest(BaseModel):
    """Request to mark allocated stock as used"""
    quantity: int = Field(..., ge=1)


class UseStockResponse(BaseModel):
    """Response for stock usage"""
    success: bool
    message: str
    bom_item: BOMItemResponse
    transaction_id: Optional[int] = None
