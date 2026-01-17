"""
Bulk Operations API Router
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import logging

from ..database import get_db
from ..services.bulk_operations_service import BulkOperationsService
from ..schemas.bulk_operations import (
    BulkMoveLocationRequest,
    BulkAddTagsRequest,
    BulkRemoveTagsRequest,
    BulkUpdateCategoryRequest,
    BulkRecategorizeRequest,
    BulkDeleteRequest,
    BulkChangeInventoryRequest,
    BulkOperationResult,
    BulkOperationSummary
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/items/bulk", tags=["bulk-operations"])


@router.post("/move-location", response_model=BulkOperationResult)
def bulk_move_location(
    request: BulkMoveLocationRequest,
    db: Session = Depends(get_db)
):
    """
    Move multiple items to a new location

    - **item_ids**: List of item IDs to move
    - **location_id**: Destination location ID
    - **storage_container**: Optional storage container name

    Returns bulk_operation_id for undo functionality.
    """
    service = BulkOperationsService(db)
    try:
        return service.move_location(
            item_ids=request.item_ids,
            location_id=request.location_id,
            storage_container=request.storage_container
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk move failed: {str(e)}")


@router.post("/add-tags", response_model=BulkOperationResult)
def bulk_add_tags(
    request: BulkAddTagsRequest,
    db: Session = Depends(get_db)
):
    """
    Add tags to multiple items

    - **item_ids**: List of item IDs
    - **tag_names**: List of tag names to add

    Tags are automatically normalized (lowercase, hyphenated).
    Returns bulk_operation_id for undo functionality.
    """
    service = BulkOperationsService(db)
    try:
        return service.add_tags(
            item_ids=request.item_ids,
            tag_names=request.tag_names
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk add tags failed: {str(e)}")


@router.post("/remove-tags", response_model=BulkOperationResult)
def bulk_remove_tags(
    request: BulkRemoveTagsRequest,
    db: Session = Depends(get_db)
):
    """
    Remove tags from multiple items

    - **item_ids**: List of item IDs
    - **tag_names**: List of tag names to remove

    Returns bulk_operation_id for undo functionality.
    """
    service = BulkOperationsService(db)
    try:
        return service.remove_tags(
            item_ids=request.item_ids,
            tag_names=request.tag_names
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk remove tags failed: {str(e)}")


@router.post("/update-category", response_model=BulkOperationResult)
def bulk_update_category(
    request: BulkUpdateCategoryRequest,
    db: Session = Depends(get_db)
):
    """
    Update category for multiple items

    - **item_ids**: List of item IDs
    - **category_id**: New category ID

    Clears AI categorization fields when manually updated.
    Returns bulk_operation_id for undo functionality.
    """
    service = BulkOperationsService(db)
    try:
        return service.update_category(
            item_ids=request.item_ids,
            category_id=request.category_id
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk update category failed: {str(e)}")


@router.post("/recategorize-preview")
def preview_bulk_recategorize(
    request: BulkRecategorizeRequest,
    db: Session = Depends(get_db)
):
    """
    Preview AI re-categorization suggestions without saving
    """
    from ..models.item import Item
    from ..services.ai_service import AIService

    # Validate at least one filter is provided
    if not request.item_ids and not request.category_id and not request.inventory_id:
        raise HTTPException(status_code=400, detail="Must specify item_ids, category_id, or inventory_id")

    # Determine which items to preview
    if request.item_ids:
        items = db.query(Item).filter(Item.id.in_(request.item_ids), Item.deleted_at.is_(None)).all()
    elif request.category_id:
        items = db.query(Item).filter(Item.category_id == request.category_id, Item.deleted_at.is_(None)).all()
    elif request.inventory_id:
        items = db.query(Item).filter(Item.inventory_id == request.inventory_id, Item.deleted_at.is_(None)).all()

    if not items:
        raise ValueError("No items found")

    # Limit preview to first 10 items for performance
    preview_items = items[:10]

    ai_service = AIService(db=db)
    suggestions = []

    for item in preview_items:
        result = ai_service.categorize_item(title=item.title, attributes="")
        if result.success:
            suggestions.append({
                "item_id": item.id,
                "item_title": item.title,
                "current_category": item.ai_category,
                "current_subcategory": item.ai_subcategory,
                "suggested_category": result.category,
                "suggested_subcategory": result.subcategory,
                "confidence": result.confidence
            })

    return {
        "total_items": len(items),
        "preview_count": len(suggestions),
        "suggestions": suggestions
    }


@router.post("/recategorize", response_model=BulkOperationResult)
def bulk_recategorize(
    request: BulkRecategorizeRequest,
    db: Session = Depends(get_db)
):
    """
    AI re-categorize multiple items

    - **item_ids**: Specific items to recategorize (optional)
    - **category_id**: All items in category (optional)
    - **inventory_id**: All items in inventory (optional)

    Returns bulk_operation_id for undo functionality.
    """
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"[RECATEGORIZE API] Received request: item_ids={request.item_ids}, suggestions={len(request.suggestions) if request.suggestions else 0}")

    service = BulkOperationsService(db)
    try:
        # Validate at least one filter is provided
        if not request.item_ids and not request.category_id and not request.inventory_id:
            raise HTTPException(status_code=400, detail="Must specify item_ids, category_id, or inventory_id")

        # Convert suggestions to dict format if provided
        suggestions_dict = None
        if request.suggestions:
            suggestions_dict = [
                {
                    'item_id': s.item_id,
                    'suggested_category': s.suggested_category,
                    'suggested_subcategory': s.suggested_subcategory,
                    'confidence': s.confidence
                }
                for s in request.suggestions
            ]

        return service.recategorize(
            item_ids=request.item_ids,
            category_id=request.category_id,
            inventory_id=request.inventory_id,
            suggestions=suggestions_dict
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk recategorize failed: {str(e)}")


@router.post("/delete", response_model=BulkOperationResult)
def bulk_delete(
    request: BulkDeleteRequest,
    db: Session = Depends(get_db)
):
    """
    Soft-delete multiple items

    - **item_ids**: List of item IDs to delete

    Sets deleted_at timestamp (soft delete).
    Returns bulk_operation_id for undo functionality.
    """
    service = BulkOperationsService(db)
    try:
        return service.delete_items(item_ids=request.item_ids)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk delete failed: {str(e)}")


@router.post("/change-inventory", response_model=BulkOperationResult)
def bulk_change_inventory(
    request: BulkChangeInventoryRequest,
    db: Session = Depends(get_db)
):
    """
    Move multiple items to a different inventory

    - **item_ids**: List of item IDs to move
    - **inventory_id**: Destination inventory ID

    Moves items between inventories (e.g., Workshop → Archive).
    Returns bulk_operation_id for undo functionality.
    """
    service = BulkOperationsService(db)
    try:
        return service.change_inventory(
            item_ids=request.item_ids,
            inventory_id=request.inventory_id
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk change inventory failed: {str(e)}")


@router.post("/undo/{bulk_operation_id}", response_model=BulkOperationResult)
def undo_bulk_operation(
    bulk_operation_id: int,
    db: Session = Depends(get_db)
):
    """
    Undo a bulk operation by restoring previous state

    - **bulk_operation_id**: ID of bulk operation to undo

    Restores all items to their state before the bulk operation.
    Can only undo operations that haven't been undone already.
    """
    service = BulkOperationsService(db)
    try:
        return service.undo_operation(bulk_operation_id=bulk_operation_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Undo failed: {str(e)}")


@router.get("/history", response_model=List[BulkOperationSummary])
def get_bulk_operations_history(
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """
    Get recent bulk operations for undo UI

    - **limit**: Maximum number of operations to return (default 10)

    Returns list of bulk operations, most recent first.
    Each includes can_undo flag to show if undo is still possible.
    """
    service = BulkOperationsService(db)
    try:
        return service.get_recent_operations(limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get history: {str(e)}")
