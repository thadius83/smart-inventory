"""
Pydantic schemas for Item API
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator, field_serializer
from typing import Optional, List, Any
from datetime import datetime
import json


class OrderSchema(BaseModel):
    """Schema for order in order_items"""
    id: int
    order_number: str
    supplier: Optional[str] = None
    order_date: Optional[datetime] = None
    source_file_path: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class OrderItemSchema(BaseModel):
    """Schema for order item in item response"""
    id: int
    order_id: int
    quantity_ordered: int
    quantity_received: int
    price_per_unit: float
    order: Optional[OrderSchema] = None
    
    model_config = ConfigDict(from_attributes=True)


class ItemBase(BaseModel):
    """Base item fields"""
    title: str
    sku: Optional[str] = None
    barcode: Optional[str] = None
    product_url: Optional[str] = None
    category_id: Optional[int] = None
    inventory_id: Optional[int] = None
    quantity_total: int = 0
    quantity_available: int = 0
    location_id: Optional[int] = None
    location_notes: Optional[str] = None
    storage_container: Optional[str] = None
    cost_per_unit: Optional[float] = None
    currency: str = "AUD"
    condition: str = "new"
    tags: Optional[str] = None
    usage_notes: Optional[str] = None
    comments: Optional[str] = None


class ItemCreate(ItemBase):
    """Schema for creating new items"""
    specifications: Optional[dict] = None
    images: Optional[List[dict]] = None
    ai_category: Optional[str] = None
    ai_subcategory: Optional[str] = None
    ai_confidence: Optional[str] = None


class ItemUpdate(BaseModel):
    """Schema for updating items (all fields optional)"""
    title: Optional[str] = None
    sku: Optional[str] = None
    category_id: Optional[int] = None
    inventory_id: Optional[int] = None
    quantity_total: Optional[int] = None
    quantity_available: Optional[int] = None
    location_id: Optional[int] = None
    location_notes: Optional[str] = None
    storage_container: Optional[str] = None
    cost_per_unit: Optional[float] = None
    condition: Optional[str] = None
    tags: Optional[str] = None
    usage_notes: Optional[str] = None
    comments: Optional[str] = None
    specifications: Optional[dict] = None


class ItemResponse(ItemBase):
    """Schema for returning items from API"""
    id: int
    ai_category: Optional[str] = None
    ai_subcategory: Optional[str] = None
    ai_confidence: Optional[str] = None
    quantity_used: int = 0
    quantity_reserved: int = 0
    specifications: Optional[dict] = None
    images: Optional[List[dict]] = None
    date_added: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    order_items: Optional[List[OrderItemSchema]] = None  # Order history

    # Computed fields
    category_name: Optional[str] = None
    location_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator('images', mode='before')
    @classmethod
    def parse_images(cls, v):
        """Parse images from JSON string if needed"""
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return None
        return v

    @field_validator('specifications', mode='before')
    @classmethod
    def parse_specifications(cls, v):
        """Parse specifications from JSON string if needed"""
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return None
        return v

    @field_validator('tags', mode='before')
    @classmethod
    def parse_tags(cls, v):
        """Convert Tag objects to comma-separated string"""
        if v is None:
            return None
        if isinstance(v, str):
            return v
        # Handle list of Tag objects from relationship
        try:
            # Check if it's a list-like object with Tag objects
            if hasattr(v, '__iter__') and not isinstance(v, str):
                return ','.join([tag.name for tag in v])
        except (AttributeError, TypeError):
            pass
        return v


class ItemList(BaseModel):
    """Paginated list of items"""
    items: List[ItemResponse]
    total: int
    page: int = 1
    page_size: int = 50
    has_more: bool
