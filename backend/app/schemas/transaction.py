from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Union


class TransactionResponse(BaseModel):
    """Response schema for transaction records."""
    id: int
    item_id: int
    item_title: Optional[str] = None
    item_sku: Optional[str] = None
    transaction_type: str
    quantity_change: int
    quantity_before: int
    quantity_after: int
    reason: Optional[str]
    notes: Optional[str]
    reference_id: Optional[Union[int, str]]  # allow numeric or string references
    reference_type: Optional[str]
    location_from_id: Optional[int]
    location_to_id: Optional[int]
    user: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
