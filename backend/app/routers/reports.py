"""
Reports API Router
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
import csv
import io
from fastapi.responses import StreamingResponse
from ..database import get_db
from ..services.report_service import ReportService
from ..models.bom_item import BOMItem
from ..models.project import Project
from ..models.item import Item

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/most-frequent")
def get_most_frequent_items(
    limit: int = Query(20, ge=1, le=100),
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get most frequently used items"""
    service = ReportService(db)
    items = service.most_frequent_items(limit=limit, inventory_id=inventory_id)
    return {"success": True, "data": items}


@router.get("/dead-stock")
def get_dead_stock_items(
    months: int = Query(6, ge=1, le=24),
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get items not used in X months"""
    service = ReportService(db)
    items = service.dead_stock_items(months=months, inventory_id=inventory_id)
    return {"success": True, "data": items}


@router.get("/unclassified")
def get_unclassified_items(
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get items missing category or location"""
    service = ReportService(db)
    items = service.unclassified_items(inventory_id=inventory_id)
    return {"success": True, "data": items}


@router.get("/purchases-by-period")
def get_purchases_by_period(
    period: str = Query('month', pattern='^(month|quarter)$'),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get purchase statistics by month or quarter"""
    service = ReportService(db)

    start = datetime.fromisoformat(start_date) if start_date else None
    end = datetime.fromisoformat(end_date) if end_date else None

    data = service.purchases_by_period(period=period, start_date=start, end_date=end)
    return {"success": True, "data": data}


@router.get("/age-distribution")
def get_age_distribution(
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get age distribution of inventory items"""
    service = ReportService(db)
    data = service.age_distribution(inventory_id=inventory_id)
    return {"success": True, "data": data}


@router.get("/low-stock")
def get_low_stock_reorder(
    threshold: int = Query(10, ge=1, le=100),
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get items below reorder threshold"""
    service = ReportService(db)
    items = service.low_stock_reorder(threshold=threshold, inventory_id=inventory_id)
    return {"success": True, "data": items}


@router.get("/low-stock/csv")
def export_low_stock_csv(
    threshold: int = Query(10, ge=1, le=100),
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Export low-stock items as CSV"""
    service = ReportService(db)
    items = service.low_stock_reorder(threshold=threshold, inventory_id=inventory_id)

    output = io.StringIO()
    fieldnames = [
        "sku", "title", "category", "location",
        "quantity_available", "quantity_total", "quantity_reserved",
        "last_transaction_at", "reorder_urgency"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for item in items:
        writer.writerow(item)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=low_stock.csv"}
    )


@router.get("/reorder")
def get_reorder_list(
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    Get items that are out of stock but have usage/reservations (need reorder)
    """
    service = ReportService(db)
    items = service.reorder_list(inventory_id=inventory_id)
    return {"success": True, "data": items}


@router.get("/reorder/csv")
def export_reorder_csv(
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Export reorder list as CSV"""
    service = ReportService(db)
    items = service.reorder_list(inventory_id=inventory_id)

    output = io.StringIO()
    fieldnames = [
        "sku", "title", "category", "location",
        "quantity_available", "quantity_total", "quantity_reserved",
        "last_transaction_at", "reorder_urgency"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for item in items:
        writer.writerow(item)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=reorder.csv"}
    )


@router.get("/inventory-value")
def get_inventory_value(
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get total inventory value and breakdown by category"""
    service = ReportService(db)
    data = service.inventory_value(inventory_id=inventory_id)
    return {"success": True, "data": data}


@router.get("/project-costs")
def get_project_costs(
    inventory_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get cost per project based on usage"""
    service = ReportService(db)
    projects = service.project_costs(inventory_id=inventory_id)
    return {"success": True, "data": projects}


@router.get("/price-changes")
def get_price_changes(
    min_change_percent: float = Query(10.0, ge=0, le=100),
    db: Session = Depends(get_db)
):
    """Get items where price changed significantly between orders"""
    service = ReportService(db)
    changes = service.price_changes(min_change_percent=min_change_percent)
    return {"success": True, "data": changes}


@router.get("/potential-duplicates")
def get_potential_duplicates(
    similarity_threshold: float = Query(0.8, ge=0, le=1.0),
    db: Session = Depends(get_db)
):
    """Find potential duplicate items based on title similarity"""
    service = ReportService(db)
    duplicates = service.potential_duplicates(similarity_threshold=similarity_threshold)
    return {"success": True, "data": duplicates}


@router.get("/backorders")
def get_backorders(db: Session = Depends(get_db)):
    """
    Get all items with backorder status (allocated to projects but insufficient stock)

    Returns items where BOM allocation exceeds available inventory
    """
    # Query BOM items with their projects and inventory items
    bom_items = db.query(BOMItem).join(
        Project, BOMItem.project_id == Project.id
    ).join(
        Item, BOMItem.item_id == Item.id
    ).filter(
        BOMItem.item_id.isnot(None),  # Only inventory items, not wishlist
        BOMItem.quantity_allocated > 0  # Has allocations
    ).all()

    backorders = []
    for bom_item in bom_items:
        item = bom_item.item
        project = bom_item.project

        # Calculate how much more stock is needed
        # Backorder scenarios:
        # 1. Item has zero available stock (allocated items may be backordered)
        # 2. Project needs more than currently allocated + available

        # Total inventory that could be used for this project
        total_usable = item.quantity_available + item.quantity_reserved

        # How much more we need beyond what's allocated
        allocation_shortage = max(0, bom_item.quantity_needed - bom_item.quantity_allocated)

        # How much we need to order to fulfill current allocation + future needs
        total_needed_to_order = max(0, bom_item.quantity_needed - total_usable)

        # Backordered if: allocated more than physically reserved, OR need more than total inventory
        is_backorder = (bom_item.quantity_allocated > item.quantity_reserved) or total_needed_to_order > 0

        if is_backorder:
            backorders.append({
                "bom_item_id": bom_item.id,
                "item_id": item.id,
                "item_sku": item.sku,
                "item_title": item.title,
                "item_category": item.category.name if item.category else None,
                "item_location": item.location.name if item.location else None,
                "project_id": project.id,
                "project_name": project.name,
                "project_status": project.status,
                "quantity_needed": bom_item.quantity_needed,
                "quantity_allocated": bom_item.quantity_allocated,
                "quantity_in_stock": item.quantity_available,
                "quantity_reserved": item.quantity_reserved,
                "quantity_total": item.quantity_total,
                "backorder_quantity": total_needed_to_order if total_needed_to_order > 0 else allocation_shortage,
                "allocation_shortage": allocation_shortage,
                "notes": bom_item.notes,
            })

    return {
        "success": True,
        "data": backorders,
        "total_backorders": len(backorders)
    }


@router.get("/backorders/csv")
def export_backorders_csv(db: Session = Depends(get_db)):
    """Export backorder report as CSV"""
    result = get_backorders(db)

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        "project_name", "project_status", "item_sku", "item_title",
        "item_category", "item_location", "quantity_needed",
        "quantity_allocated", "quantity_in_stock", "quantity_reserved",
        "quantity_total", "backorder_quantity", "allocation_shortage", "notes"
    ])

    writer.writeheader()
    for item in result["data"]:
        writer.writerow({
            "project_name": item["project_name"],
            "project_status": item["project_status"],
            "item_sku": item["item_sku"],
            "item_title": item["item_title"],
            "item_category": item["item_category"] or "",
            "item_location": item["item_location"] or "",
            "quantity_needed": item["quantity_needed"],
            "quantity_allocated": item["quantity_allocated"],
            "quantity_in_stock": item["quantity_in_stock"],
            "quantity_reserved": item["quantity_reserved"],
            "quantity_total": item["quantity_total"],
            "backorder_quantity": item["backorder_quantity"],
            "allocation_shortage": item["allocation_shortage"],
            "notes": item["notes"] or "",
        })

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=backorders.csv"}
    )
