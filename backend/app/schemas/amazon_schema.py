"""Pydantic schemas for Amazon import API"""
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime


class AmazonCSVUploadRequest(BaseModel):
    """Request schema for CSV upload"""
    csv_content: str
    inventory_id: int
    force_reprocess: bool = False


class AmazonItem(BaseModel):
    """Schema for Amazon item"""
    order_id: str
    order_url: str
    order_date: str
    quantity: int
    description: str
    item_url: str
    price: float
    subscribe_save: bool
    asin: str
    ai_category: Optional[str] = None
    ai_subcategory: Optional[str] = None
    ai_confidence: Optional[str] = None
    ai_tags: Optional[List[str]] = None
    image_url: Optional[str] = None
    sku: Optional[str] = None
    is_duplicate: bool = False
    inventory_id: Optional[int] = None
    selected: bool = True


class ParseResponse(BaseModel):
    """Response schema for CSV parsing"""
    success: bool
    items_to_process: List[Dict[str, Any]]
    items_skipped: List[Dict[str, Any]]
    skipped_count: int
    new_count: int
    orders: Dict[str, List[Dict[str, Any]]]
    job_id: Optional[str] = None


class CategorizeRequest(BaseModel):
    """Request schema for categorization"""
    items: List[Dict[str, Any]]
    job_id: str


class CategorizeResponse(BaseModel):
    """Response schema for categorization progress"""
    success: bool
    items: List[AmazonItem]
    error: Optional[str] = None


class PreviewRequest(BaseModel):
    """Request schema for preview generation"""
    items: List[Dict[str, Any]]
    inventory_id: int


class PreviewResponse(BaseModel):
    """Response schema for preview"""
    success: bool
    items: List[AmazonItem]
    duplicate_count: int
    new_count: int
    total_value: float


class ExecuteImportRequest(BaseModel):
    """Request schema for import execution"""
    items: List[Dict[str, Any]]


class ExecuteImportResponse(BaseModel):
    """Response schema for import execution"""
    success: bool
    items_created: int
    items_updated: int
    items_failed: int
    errors: List[str]
