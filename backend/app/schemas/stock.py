from pydantic import BaseModel, Field
from typing import Optional


class StockOperationBase(BaseModel):
    """Base schema for stock operations requiring quantity."""
    quantity: int = Field(..., gt=0, description="Quantity for operation")
    reason: Optional[str] = Field(None, max_length=255, description="Optional reason")
    notes: Optional[str] = Field(None, description="Additional notes")


class StockAddRequest(StockOperationBase):
    """Request schema for adding stock."""
    pass


class StockRemoveRequest(StockOperationBase):
    """Request schema for removing stock (usage)."""
    pass


class StockAdjustRequest(BaseModel):
    """Request schema for adjusting stock (can be positive or negative)."""
    quantity_change: int = Field(..., description="Quantity change (positive or negative)")
    reason: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None)


class StockReserveRequest(StockOperationBase):
    """Request schema for reserving stock."""
    project_id: Optional[int] = Field(None, description="Project reference")


class StockReleaseRequest(StockOperationBase):
    """Request schema for releasing reserved stock."""
    pass


class StockTransferRequest(BaseModel):
    """Request schema for transferring item to different location."""
    to_location_id: int = Field(..., description="Target location ID")
    reason: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = Field(None)


class StockOperationResponse(BaseModel):
    """Response schema for stock operations."""
    success: bool
    message: str
    item: dict  # ItemResponse
    transaction: dict  # TransactionResponse
    warnings: list[dict] = []

    class Config:
        from_attributes = True


class ValidationResponse(BaseModel):
    """Response schema for validation."""
    valid: bool
    warnings: list[dict] = []
