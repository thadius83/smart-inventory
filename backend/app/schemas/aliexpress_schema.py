"""Pydantic schemas for AliExpress bulk import"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ==============================================================================
# REQUEST SCHEMAS
# ==============================================================================

class AliExpressUploadRequest(BaseModel):
    """Request body for upload (used when not multipart/form-data)"""
    force_reprocess: bool = False
    enable_write_lock: bool = True


class ApprovedParentCategorySchema(BaseModel):
    """User-approved parent category to create during import"""
    name: str
    description: str = ""


class AliExpressExecuteRequest(BaseModel):
    """Request to execute final import"""
    selected_indices: Optional[List[int]] = None  # None = import all
    inventory_id: int = 1  # Default inventory (fallback)
    item_inventories: Optional[dict] = None  # Per-item inventory mapping {index: inventory_id}
    item_categories: Optional[dict] = None  # Per-item category mapping {index: category_id}
    conflict_resolutions: Optional[dict] = None  # {index: "skip"|"update"|"create_new"}
    approved_parents: Optional[List[ApprovedParentCategorySchema]] = None  # Approved parent categories to create


# ==============================================================================
# RESPONSE SCHEMAS
# ==============================================================================

class ImportJobStatus(BaseModel):
    """Job status response"""
    job_id: str
    status: str  # pending, processing, preview_ready, completed, failed
    current_stage: Optional[str] = None  # categorization, parsing, importing
    progress_percentage: float
    items_processed: int
    total_items: int
    items_skipped: int = 0

    # Result tracking (only populated when completed)
    items_imported: int = 0
    items_failed: int = 0

    # Timestamps
    created_at: datetime
    completed_at: Optional[datetime] = None

    # Error (if failed)
    error: Optional[str] = None

    # Configuration
    force_reprocess: bool
    system_locked: bool
    inventory_id: int = 1  # Target inventory

    class Config:
        from_attributes = True


class AliExpressUploadResponse(BaseModel):
    """Response after file upload"""
    success: bool
    job_id: str
    status: str
    total_items: int
    items_to_process: int
    items_skipped: int
    message: str


class AliExpressPreviewResponse(BaseModel):
    """Response containing preview data"""
    success: bool
    job_id: str
    preview_data: dict  # ImportPreview format (reuse from universal import)
    message: Optional[str] = None


class AliExpressExecuteResponse(BaseModel):
    """Response after executing import"""
    success: bool
    job_id: str
    items_imported: int
    items_failed: int
    imported_items: List[dict]  # List of imported item summaries
    message: str


# ==============================================================================
# INTERNAL SCHEMAS (for service layer)
# ==============================================================================

class IncrementalCheckResult(BaseModel):
    """Result of incremental SKU check"""
    items_to_process: List[dict]
    items_skipped: List[dict]
    skipped_count: int
    new_count: int
