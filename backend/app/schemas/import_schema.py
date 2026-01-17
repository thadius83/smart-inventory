# Project: InventorySystem
# File:    import_schema.py
# Date:    2026-01-02
# Summary: Pydantic schemas for Import API (preview + execute), including per-item order metadata.

"""
Pydantic schemas for Import API
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class ParseRequest(BaseModel):
    """Request to parse order text"""
    text: str = Field(..., min_length=10, description="Raw pasted order/invoice text")
    source: str = Field(default="manual", description="Source: email, pdf, manual, mouser, digikey, etc.")


class DuplicateMatchSchema(BaseModel):
    """Detected duplicate item"""
    existing_item_id: int
    existing_sku: str
    existing_title: str
    match_confidence: str  # exact, high, medium, low
    match_reason: str


class ImportPreviewItemSchema(BaseModel):
    """Preview of a single item to be imported"""
    title: str
    sku: Optional[str] = None
    quantity: int
    price_per_unit: float
    category: str
    subcategory: str
    attributes: Optional[str] = None

    # Avoid mutable default list
    tags: List[str] = Field(default_factory=list)

    suggested_location: Optional[str] = None

    # ✅ Per-item order metadata (required for multi-order grouping + import)
    order_id: Optional[str] = None
    supplier: Optional[str] = None
    product_url: Optional[str] = None
    image_url: Optional[str] = None
    product_id: Optional[str] = None
    order_date: Optional[str] = None

    duplicate: Optional[DuplicateMatchSchema] = None
    will_import: bool = True  # User can toggle this


class SuggestedParentCategorySchema(BaseModel):
    """AI-suggested parent category that doesn't exist yet"""
    name: str
    description: str
    items_count: int  # Number of items that would use this parent


class ImportPreviewSchema(BaseModel):
    """Preview of entire import"""
    order_info: Dict[str, Any]
    items: List[ImportPreviewItemSchema]
    total_items: int
    duplicate_count: int
    new_items_count: int
    suggested_new_parents: List[SuggestedParentCategorySchema] = Field(default_factory=list)
    success: bool
    error: Optional[str] = None
    error_type: Optional[str] = None  # token_limit_exceeded, validation_error, invalid_json, etc.
    diagnostics: Optional[Dict[str, Any]] = None  # {tokens_used, tokens_limit, duration, model, etc.}


class ApprovedParentCategorySchema(BaseModel):
    """User-approved parent category to create during import"""
    name: str
    description: str = ""


class ExecuteImportRequest(BaseModel):
    """Request to execute import"""
    order_info: Dict[str, Any]
    items: List[ImportPreviewItemSchema]
    selected_indices: Optional[List[int]] = None  # Which items to import (None = all non-duplicates)
    conflict_resolutions: Optional[Dict[int, str]] = None  # {item_index: "skip"|"update"|"create_new"}
    inventory_id: Optional[int] = None  # Destination inventory for imported items
    item_inventories: Optional[Dict[int, int]] = None  # {item_index: inventory_id} for per-item inventory assignment
    approved_parents: Optional[List[ApprovedParentCategorySchema]] = Field(default_factory=list)


class ImportedItemSchema(BaseModel):
    """Result of a single imported item"""
    id: int
    title: str
    sku: str


class FailedItemSchema(BaseModel):
    """Item that failed to import"""
    title: str
    error: str


class ExecuteImportResponse(BaseModel):
    """Response from execute import"""
    success: bool
    imported_count: int
    failed_count: int
    imported_items: List[ImportedItemSchema]
    failed_items: List[FailedItemSchema]
    order_id: Optional[int] = None

