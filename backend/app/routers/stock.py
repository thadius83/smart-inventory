from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models.item import Item
from ..models.transaction import Transaction
from ..services.stock_service import StockService
from ..schemas.stock import (
    StockAddRequest,
    StockRemoveRequest,
    StockAdjustRequest,
    StockReserveRequest,
    StockReleaseRequest,
    StockTransferRequest,
    StockOperationResponse
)
from ..schemas.item import ItemResponse
from ..schemas.transaction import TransactionResponse


router = APIRouter(prefix="/api/stock", tags=["stock"])


@router.get("/transactions/recent", response_model=List[TransactionResponse])
def get_recent_transactions(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    """Get recent transactions across all items"""
    transactions = db.query(Transaction).order_by(
        Transaction.created_at.desc()
    ).limit(limit).all()
    
    # Enrich with item details
    result = []
    for tx in transactions:
        tx_data = TransactionResponse.from_orm(tx)
        if tx.item:
            tx_data.item_title = tx.item.title
            tx_data.item_sku = tx.item.sku
        result.append(tx_data)
    
    return result


def get_stock_service(db: Session = Depends(get_db)) -> StockService:
    """Dependency injection for StockService."""
    return StockService(db)


@router.post("/{item_id}/add", response_model=StockOperationResponse)
def add_stock(
    item_id: int,
    request: StockAddRequest,
    service: StockService = Depends(get_stock_service)
):
    """Add stock to item (purchase, restock).

    Increases both quantity_available and quantity_total.
    """
    try:
        # Get item first for validation
        item = service.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail=f"Item {item_id} not found")

        # Validate operation
        validation = service.validate_operation(item, 'add', request.quantity)

        # Perform operation
        item = service.add_stock(
            item_id=item_id,
            quantity=request.quantity,
            reason=request.reason,
            notes=request.notes
        )

        # Get latest transaction
        transactions = service.get_transaction_history(item_id, limit=1)

        return StockOperationResponse(
            success=True,
            message=f"Added {request.quantity} units",
            item=ItemResponse.from_orm(item).dict(),
            transaction=TransactionResponse.from_orm(transactions[0]).dict(),
            warnings=validation['warnings']
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.post("/{item_id}/remove", response_model=StockOperationResponse)
def remove_stock(
    item_id: int,
    request: StockRemoveRequest,
    service: StockService = Depends(get_stock_service)
):
    """Remove stock from item (usage, consumption).

    Decreases quantity_available and increases quantity_used.
    """
    try:
        # Get item first for validation
        item = service.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail=f"Item {item_id} not found")

        # Validate operation
        validation = service.validate_operation(item, 'remove', request.quantity)

        # Perform operation
        item = service.remove_stock(
            item_id=item_id,
            quantity=request.quantity,
            reason=request.reason,
            notes=request.notes
        )

        # Get latest transaction
        transactions = service.get_transaction_history(item_id, limit=1)

        return StockOperationResponse(
            success=True,
            message=f"Removed {request.quantity} units",
            item=ItemResponse.from_orm(item).dict(),
            transaction=TransactionResponse.from_orm(transactions[0]).dict(),
            warnings=validation['warnings']
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.post("/{item_id}/adjust", response_model=StockOperationResponse)
def adjust_stock(
    item_id: int,
    request: StockAdjustRequest,
    service: StockService = Depends(get_stock_service)
):
    """Adjust stock (correction, count adjustment).

    Can be positive or negative. Adjusts both quantity_available and quantity_total.
    """
    try:
        # Get item first for validation
        item = service.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail=f"Item {item_id} not found")

        # Validate operation
        operation = 'remove' if request.quantity_change < 0 else 'add'
        validation = service.validate_operation(item, operation, abs(request.quantity_change))

        # Perform operation
        item = service.adjust_stock(
            item_id=item_id,
            quantity_change=request.quantity_change,
            reason=request.reason,
            notes=request.notes
        )

        # Get latest transaction
        transactions = service.get_transaction_history(item_id, limit=1)

        return StockOperationResponse(
            success=True,
            message=f"Adjusted by {request.quantity_change:+d} units",
            item=ItemResponse.from_orm(item).dict(),
            transaction=TransactionResponse.from_orm(transactions[0]).dict(),
            warnings=validation['warnings']
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.post("/{item_id}/reserve", response_model=StockOperationResponse)
def reserve_stock(
    item_id: int,
    request: StockReserveRequest,
    service: StockService = Depends(get_stock_service)
):
    """Reserve stock for a project.

    Moves quantity from available to reserved (no change to total).
    """
    try:
        # Get item first for validation
        item = service.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail=f"Item {item_id} not found")

        # Validate operation
        validation = service.validate_operation(item, 'reserve', request.quantity)

        # Perform operation
        item = service.reserve_stock(
            item_id=item_id,
            quantity=request.quantity,
            reason=request.reason,
            notes=request.notes,
            project_id=request.project_id
        )

        # Get latest transaction
        transactions = service.get_transaction_history(item_id, limit=1)

        return StockOperationResponse(
            success=True,
            message=f"Reserved {request.quantity} units",
            item=ItemResponse.from_orm(item).dict(),
            transaction=TransactionResponse.from_orm(transactions[0]).dict(),
            warnings=validation['warnings']
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.post("/{item_id}/release", response_model=StockOperationResponse)
def release_stock(
    item_id: int,
    request: StockReleaseRequest,
    service: StockService = Depends(get_stock_service)
):
    """Release reserved stock back to available.

    Moves quantity from reserved to available (no change to total).
    """
    try:
        # Perform operation
        item = service.release_stock(
            item_id=item_id,
            quantity=request.quantity,
            reason=request.reason,
            notes=request.notes
        )

        # Get latest transaction
        transactions = service.get_transaction_history(item_id, limit=1)

        return StockOperationResponse(
            success=True,
            message=f"Released {request.quantity} units",
            item=ItemResponse.from_orm(item).dict(),
            transaction=TransactionResponse.from_orm(transactions[0]).dict(),
            warnings=[]
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.post("/{item_id}/transfer", response_model=StockOperationResponse)
def transfer_stock(
    item_id: int,
    request: StockTransferRequest,
    service: StockService = Depends(get_stock_service)
):
    """Transfer item to different location.

    Updates location_id and creates transaction record.
    """
    try:
        # Perform operation
        item = service.transfer_stock(
            item_id=item_id,
            to_location_id=request.to_location_id,
            reason=request.reason,
            notes=request.notes
        )

        # Get latest transaction
        transactions = service.get_transaction_history(item_id, limit=1)

        return StockOperationResponse(
            success=True,
            message=f"Transferred to location {request.to_location_id}",
            item=ItemResponse.from_orm(item).dict(),
            transaction=TransactionResponse.from_orm(transactions[0]).dict(),
            warnings=[]
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.get("/{item_id}/history", response_model=List[TransactionResponse])
def get_transaction_history(
    item_id: int,
    limit: int = 50,
    offset: int = 0,
    service: StockService = Depends(get_stock_service)
):
    """Get transaction history for item.

    Returns most recent transactions first.
    """
    try:
        transactions = service.get_transaction_history(item_id, limit, offset)
        return [TransactionResponse.from_orm(t) for t in transactions]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
