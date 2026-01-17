"""
Pydantic schemas for Bulk Operations API
"""
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime


class BulkMoveLocationRequest(BaseModel):
    """Request to move multiple items to a new location"""
    item_ids: List[int] = Field(..., min_length=1, description="List of item IDs to move")
    location_id: int = Field(..., description="Destination location ID")
    storage_container: Optional[str] = Field(None, description="Storage container (optional)")


class BulkAddTagsRequest(BaseModel):
    """Request to add tags to multiple items"""
    item_ids: List[int] = Field(..., min_length=1, description="List of item IDs")
    tag_names: List[str] = Field(..., min_length=1, description="Tags to add")


class BulkRemoveTagsRequest(BaseModel):
    """Request to remove tags from multiple items"""
    item_ids: List[int] = Field(..., min_length=1, description="List of item IDs")
    tag_names: List[str] = Field(..., min_length=1, description="Tags to remove")


class BulkUpdateCategoryRequest(BaseModel):
    """Request to update category for multiple items"""
    item_ids: List[int] = Field(..., min_length=1, description="List of item IDs")
    category_id: int = Field(..., description="New category ID")


class RecategorizeSuggestion(BaseModel):
    """AI categorization suggestion for a single item"""
    item_id: int
    suggested_category: str
    suggested_subcategory: str
    confidence: Optional[float] = None


class BulkRecategorizeRequest(BaseModel):
    """Request to AI re-categorize multiple items"""
    item_ids: Optional[List[int]] = Field(None, description="Specific items to recategorize")
    category_id: Optional[int] = Field(None, description="All items in this category")
    inventory_id: Optional[int] = Field(None, description="All items in this inventory")
    suggestions: Optional[List[RecategorizeSuggestion]] = Field(None, description="Pre-computed AI suggestions from preview")


class BulkDeleteRequest(BaseModel):
    """Request to soft-delete multiple items"""
    item_ids: List[int] = Field(..., min_length=1, description="List of item IDs to delete")


class BulkChangeInventoryRequest(BaseModel):
    """Request to move multiple items to a different inventory"""
    item_ids: List[int] = Field(..., min_length=1, description="List of item IDs to move")
    inventory_id: int = Field(..., description="Destination inventory ID")


class FailedItem(BaseModel):
    """Information about a failed item in bulk operation"""
    item_id: int
    error: str


class BulkOperationResult(BaseModel):
    """Result of a bulk operation"""
    bulk_operation_id: int = Field(..., description="ID of bulk operation record (for undo)")
    success_count: int = Field(..., description="Number of items successfully updated")
    failed_count: int = Field(..., description="Number of items that failed")
    failed_items: List[FailedItem] = Field(default=[], description="Details of failed items")
    message: str = Field(..., description="Human-readable result message")


class BulkOperationSummary(BaseModel):
    """Summary of a bulk operation for history/undo UI"""
    id: int
    operation_type: str = Field(..., description="Type of operation performed")
    item_count: int = Field(..., description="Number of items affected")
    created_at: datetime
    is_undone: bool = Field(..., description="Whether this operation has been undone")
    can_undo: bool = Field(..., description="Whether this operation can still be undone")
    operation_params: Dict[str, Any] = Field(..., description="Parameters of the operation")

    class Config:
        from_attributes = True
