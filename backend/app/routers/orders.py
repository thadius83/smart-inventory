"""
Orders API endpoints - View and search orders
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pathlib import Path
from ..database import get_db
from ..models import Order, OrderItem
from pydantic import BaseModel

router = APIRouter(prefix="/api/orders", tags=["orders"])


class OrderItemResponse(BaseModel):
    item_id: int
    item_title: Optional[str] = None
    quantity_ordered: int
    quantity_received: int
    price_per_unit: float
    
    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
    id: int
    order_number: str
    source: Optional[str] = None
    supplier: Optional[str] = None
    order_date: Optional[datetime] = None
    total_cost: Optional[float] = None
    currency: str
    status: str
    created_at: datetime
    items: List[OrderItemResponse] = []
    
    class Config:
        from_attributes = True


class OrderListResponse(BaseModel):
    orders: List[OrderResponse]
    total: int
    page: int
    page_size: int


@router.get("", response_model=OrderListResponse)
def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    supplier: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List orders with pagination and search"""
    query = db.query(Order)
    
    # Search by order number or supplier
    if search:
        from sqlalchemy import or_
        query = query.filter(or_(
            Order.order_number.contains(search),
            Order.supplier.contains(search) if Order.supplier is not None else False
        ))
    
    if supplier:
        query = query.filter(Order.supplier == supplier)
    
    # Order by date descending (most recent first)
    query = query.order_by(Order.order_date.desc())
    
    total = query.count()
    offset = (page - 1) * page_size
    orders = query.offset(offset).limit(page_size).all()
    
    # Enrich with order items
    for order in orders:
        order_items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
        for oi in order_items:
            if oi.item:
                oi.item_title = oi.item.title
        order.items = order_items
    
    return OrderListResponse(
        orders=orders,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/recent", response_model=List[OrderResponse])
def recent_orders(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """Get recently added orders"""
    orders = db.query(Order).order_by(Order.created_at.desc()).limit(limit).all()
    
    # Enrich with order items
    for order in orders:
        order_items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
        for oi in order_items:
            if oi.item:
                oi.item_title = oi.item.title
        order.items = order_items
    
    return orders


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db)):
    """Get order by ID with all items"""
    order = db.query(Order).filter(Order.id == order_id).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Enrich with order items
    order_items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    for oi in order_items:
        if oi.item:
            oi.item_title = oi.item.title
    order.items = order_items

    return order


@router.get("/{order_id}/pdf")
def get_order_pdf(order_id: int, db: Session = Depends(get_db)):
    """Serve the source PDF file for an order"""
    order = db.query(Order).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if not order.source_file_path:
        raise HTTPException(status_code=404, detail="No PDF file associated with this order")

    # Construct absolute path
    file_path = Path(__file__).parent.parent.parent / order.source_file_path

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="PDF file not found on server")

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=f"order_{order.order_number}.pdf" if order.order_number else f"order_{order_id}.pdf"
    )
