"""
Items API endpoints - CRUD operations
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_
from typing import List, Optional
from datetime import datetime
import json
from ..database import get_db
from ..models import Item, Category, Location, Transaction, Order, OrderItem
from ..models.bom_item import BOMItem
from ..models.project import Project
from ..schemas.item import ItemCreate, ItemUpdate, ItemResponse, ItemList

router = APIRouter(prefix="/api/items", tags=["items"])


def deserialize_item_json_fields(item):
    """
    Deserialize JSON fields from SQLite TEXT to Python objects
    SQLite stores JSON as TEXT, need to manually parse
    """
    if item.images and isinstance(item.images, str):
        try:
            item.images = json.loads(item.images)
        except (json.JSONDecodeError, TypeError):
            item.images = []

    if item.specifications and isinstance(item.specifications, str):
        try:
            item.specifications = json.loads(item.specifications)
        except (json.JSONDecodeError, TypeError):
            item.specifications = {}

    return item


@router.get("", response_model=ItemList)
def list_items(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),  # Increased for stock operations
    search: Optional[str] = None,
    category_id: Optional[int] = None,
    include_subcategories: bool = Query(False),
    location_id: Optional[int] = None,
    inventory_id: Optional[int] = None,
    condition: Optional[str] = None,
    storage_container: Optional[str] = None,
    sort_by: str = Query("newest", pattern="^(newest|oldest|title_asc|title_desc|quantity_asc|quantity_desc)$"),
    db: Session = Depends(get_db)
):
    """
    List items with pagination and filters (excludes deleted items)

    Args:
        include_subcategories: If True and category_id is provided, includes items from all subcategories
    """
    query = db.query(Item).filter(Item.deleted_at.is_(None)).options(
        joinedload(Item.category),
        joinedload(Item.location),
        joinedload(Item.inventory)
    )

    # Apply filters
    if search:
        # Join to orders to enable searching by supplier name
        query = query.outerjoin(OrderItem).outerjoin(Order)

        # Build search filter - handle None values properly
        search_conditions = [Item.title.contains(search)]

        if Item.sku is not None:
            search_conditions.append(Item.sku.contains(search))

        # Search in Tag relationship AND legacy tags_text field
        from ..models.tag import Tag
        tag_search_conditions = []
        tag_search_conditions.append(Item.tags.any(Tag.name.contains(search)))
        if Item.tags_text is not None:
            tag_search_conditions.append(Item.tags_text.contains(search))
        search_conditions.append(or_(*tag_search_conditions))

        if Item.usage_notes is not None:
            search_conditions.append(Item.usage_notes.contains(search))
        if Item.ai_category is not None:
            search_conditions.append(Item.ai_category.contains(search))
        if Item.ai_subcategory is not None:
            search_conditions.append(Item.ai_subcategory.contains(search))

        # Search supplier name from orders
        if Order.supplier is not None:
            search_conditions.append(Order.supplier.contains(search))

        query = query.filter(or_(*search_conditions)).distinct()

    if category_id:
        if include_subcategories:
            # Get category and all its children
            category = db.query(Category).filter(Category.id == category_id).first()
            if category:
                # Get all subcategory IDs
                subcategories = db.query(Category).filter(
                    Category.parent_id == category_id
                ).all()
                subcategory_ids = [sc.id for sc in subcategories]

                # Filter by parent OR any subcategory
                category_ids = [category_id] + subcategory_ids
                query = query.filter(Item.category_id.in_(category_ids))
        else:
            # Exact match
            query = query.filter(Item.category_id == category_id)

    if location_id:
        query = query.filter(Item.location_id == location_id)

    if inventory_id:
        query = query.filter(Item.inventory_id == inventory_id)

    if condition:
        query = query.filter(Item.condition == condition)

    if storage_container:
        query = query.filter(Item.storage_container == storage_container)

    # Get total count
    total = query.count()

    # Apply sorting
    if sort_by == "newest":
        query = query.order_by(Item.date_added.desc())  # Most recent purchase first
    elif sort_by == "oldest":
        query = query.order_by(Item.date_added.asc())  # Oldest purchase first
    elif sort_by == "title_asc":
        query = query.order_by(Item.title.asc())
    elif sort_by == "title_desc":
        query = query.order_by(Item.title.desc())
    elif sort_by == "quantity_asc":
        query = query.order_by(Item.quantity_available.asc())
    elif sort_by == "quantity_desc":
        query = query.order_by(Item.quantity_available.desc())

    # Paginate
    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()

    # Deserialize JSON fields and enrich with category/location names
    for item in items:
        deserialize_item_json_fields(item)
        if item.category:
            # Build full category path (Parent > Subcategory)
            if item.category.parent_id:
                parent = db.query(Category).filter(Category.id == item.category.parent_id).first()
                if parent:
                    item.category_name = f"{parent.name} > {item.category.name}"
                else:
                    item.category_name = item.category.name
            else:
                item.category_name = item.category.name
        if item.location:
            item.location_name = item.location.name

    return ItemList(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(offset + page_size) < total
    )


@router.get("/deleted", response_model=ItemList)
def list_deleted_items(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """
    List deleted items (trash)
    """
    query = db.query(Item).filter(Item.deleted_at.isnot(None))

    # Get total count
    total = query.count()

    # Paginate
    offset = (page - 1) * page_size
    items = query.order_by(Item.deleted_at.desc()).offset(offset).limit(page_size).all()

    # Deserialize JSON fields and enrich with names
    for item in items:
        deserialize_item_json_fields(item)
        if item.category:
            # Build full category path (Parent > Subcategory)
            if item.category.parent_id:
                parent = db.query(Category).filter(Category.id == item.category.parent_id).first()
                if parent:
                    item.category_name = f"{parent.name} > {item.category.name}"
                else:
                    item.category_name = item.category.name
            else:
                item.category_name = item.category.name
        if item.location:
            item.location_name = item.location.name

    return ItemList(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(offset + page_size) < total
    )


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(item_id: int, db: Session = Depends(get_db)):
    """
    Get single item by ID (excludes deleted items)
    """
    item = db.query(Item).options(
        joinedload(Item.order_items).joinedload(OrderItem.order)
    ).filter(Item.id == item_id, Item.deleted_at.is_(None)).first()

    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Deserialize JSON fields and enrich with names
    deserialize_item_json_fields(item)
    if item.category:
        # Build full category path (Parent > Subcategory)
        if item.category.parent_id:
            parent = db.query(Category).filter(Category.id == item.category.parent_id).first()
            if parent:
                item.category_name = f"{parent.name} > {item.category.name}"
            else:
                item.category_name = item.category.name
        else:
            item.category_name = item.category.name
    if item.location:
        item.location_name = item.location.name

    return item


@router.get("/{item_id}/projects")
def get_item_projects(item_id: int, db: Session = Depends(get_db)):
    """
    Get all projects using this item in their BOM

    Returns active projects (excludes completed/cancelled) that have this item
    in their bill of materials, along with allocation and usage details.
    """
    # Verify item exists
    item = db.query(Item).filter(Item.id == item_id, Item.deleted_at.is_(None)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Get all BOM items referencing this inventory item
    bom_items = db.query(BOMItem).join(Project).filter(
        BOMItem.item_id == item_id,
        Project.status.in_(['planning', 'in_progress', 'on_hold'])  # Exclude completed/cancelled
    ).all()

    results = []
    for bom_item in bom_items:
        project = bom_item.project
        results.append({
            "project_id": project.id,
            "project_name": project.name,
            "project_status": project.status,
            "bom_item_id": bom_item.id,
            "quantity_needed": bom_item.quantity_needed,
            "quantity_allocated": bom_item.quantity_allocated,
            "quantity_used": bom_item.quantity_used,
            "is_optional": bom_item.is_optional,
            "notes": bom_item.notes
        })

    return {
        "item_id": item_id,
        "item_title": item.title,
        "item_sku": item.sku,
        "projects": results,
        "total_allocated": sum(r["quantity_allocated"] for r in results),
        "total_used": sum(r["quantity_used"] for r in results)
    }


@router.post("", response_model=ItemResponse, status_code=201)
def create_item(item_data: ItemCreate, db: Session = Depends(get_db)):
    """
    Create new item
    """
    # Check for duplicate SKU
    if item_data.sku:
        existing = db.query(Item).filter(Item.sku == item_data.sku).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Item with SKU '{item_data.sku}' already exists")

    # Create item
    item = Item(**item_data.model_dump())
    db.add(item)
    db.flush()  # Get item.id before creating transaction

    # Log initial stock as transaction if quantity > 0
    if item.quantity_total and item.quantity_total > 0:
        transaction = Transaction(
            item_id=item.id,
            transaction_type='add',
            quantity_change=item.quantity_total,
            quantity_before=0,
            quantity_after=item.quantity_available,
            reason='Initial stock',
            notes='Item created with initial quantity',
            created_at=datetime.now()
        )
        db.add(transaction)

    db.commit()
    db.refresh(item)

    return item


@router.put("/{item_id}", response_model=ItemResponse)
def update_item(item_id: int, item_data: ItemUpdate, db: Session = Depends(get_db)):
    """
    Update existing item - automatically creates transactions for quantity changes
    """
    item = db.query(Item).filter(Item.id == item_id).first()

    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Track quantity changes before update
    update_data = item_data.model_dump(exclude_unset=True)
    qty_available_before = item.quantity_available
    qty_total_before = item.quantity_total

    # Handle quantity_total changes - maintain invariant
    # quantity_total = quantity_available + quantity_reserved + quantity_used
    if 'quantity_total' in update_data and 'quantity_available' not in update_data:
        new_total = update_data['quantity_total']
        total_change = new_total - qty_total_before

        # Adjust quantity_available by the same amount to maintain invariant
        # But ensure it doesn't go negative
        new_available = max(0, qty_available_before + total_change)
        update_data['quantity_available'] = new_available

    # Update fields
    for field, value in update_data.items():
        setattr(item, field, value)

    # Create transaction if quantity changed
    if 'quantity_available' in update_data or 'quantity_total' in update_data:
        qty_change = item.quantity_available - qty_available_before

        if qty_change != 0:
            transaction = Transaction(
                item_id=item.id,
                transaction_type='adjust',
                quantity_change=qty_change,  # Actual change (positive or negative)
                quantity_before=qty_available_before,
                quantity_after=item.quantity_available,
                reason='Manual quantity adjustment',
                notes=f'Updated quantity_available from {qty_available_before} to {item.quantity_available}' +
                      (f' (quantity_total changed from {qty_total_before} to {item.quantity_total})' if qty_total_before != item.quantity_total else ''),
                created_at=datetime.now()
            )
            db.add(transaction)

    db.commit()
    db.refresh(item)

    # Deserialize JSON fields
    deserialize_item_json_fields(item)

    return item


@router.get("/{item_id}/recategorize-preview")
def preview_recategorize_item(item_id: int, db: Session = Depends(get_db)):
    """
    Preview AI re-categorization without saving
    """
    from ..services.ai_service import AIService

    item = db.query(Item).filter(Item.id == item_id, Item.deleted_at.is_(None)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Get AI categorization (no save)
    ai_service = AIService(db=db)
    result = ai_service.categorize_item(
        title=item.title,
        attributes=""
    )

    if not result.success:
        raise HTTPException(status_code=500, detail=result.error or "AI categorization failed")

    return {
        "category": result.category,
        "subcategory": result.subcategory,
        "confidence": result.confidence
    }


@router.post("/{item_id}/recategorize")
def recategorize_item(item_id: int, db: Session = Depends(get_db)):
    """
    Re-categorize item using AI (saves changes)
    """
    from ..services.ai_service import AIService
    from ..services.category_service import CategoryService

    item = db.query(Item).filter(Item.id == item_id, Item.deleted_at.is_(None)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Get AI categorization
    ai_service = AIService(db=db)
    result = ai_service.categorize_item(
        title=item.title,
        attributes=""
    )

    if not result.success:
        raise HTTPException(status_code=500, detail=result.error or "AI categorization failed")

    # Get or create category
    cat_service = CategoryService(db)
    category, was_created = cat_service.get_or_create_subcategory(
        parent_category_name=result.category,
        subcategory_name=result.subcategory
    )

    # Update item
    item.category_id = category.id
    item.ai_category = result.category
    item.ai_subcategory = result.subcategory
    item.ai_confidence = result.confidence

    # Create transaction record
    transaction = Transaction(
        item_id=item.id,
        transaction_type='adjust',
        quantity_change=0,
        quantity_before=item.quantity_available,
        quantity_after=item.quantity_available,
        reason='AI re-categorization',
        notes=f'Re-categorized to {result.category} > {result.subcategory}',
        created_at=datetime.now()
    )
    db.add(transaction)

    db.commit()
    db.refresh(item)

    return {
        "category": result.category,
        "subcategory": result.subcategory,
        "confidence": result.confidence,
        "category_id": category.id,
        "new_category_created": was_created
    }


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db)):
    """
    Soft delete item (moves to trash)
    """
    item = db.query(Item).filter(Item.id == item_id, Item.deleted_at.is_(None)).first()

    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    # Log soft delete as transaction, zeroing available quantity
    delete_transaction = Transaction(
        item_id=item.id,
        transaction_type='delete',
        quantity_change=0,  # Do not alter stored quantities; mark delete event
        quantity_before=item.quantity_available,
        quantity_after=item.quantity_available,
        reason='Item deleted (soft)',
        notes='Moved to trash - can be restored',
        created_at=datetime.now()
    )
    db.add(delete_transaction)

    # Soft delete - set deleted_at timestamp
    item.deleted_at = datetime.now()
    db.commit()

    return None


@router.post("/{item_id}/restore", response_model=ItemResponse)
def restore_item(item_id: int, db: Session = Depends(get_db)):
    """
    Restore deleted item from trash
    """
    item = db.query(Item).filter(Item.id == item_id, Item.deleted_at.isnot(None)).first()

    if not item:
        raise HTTPException(status_code=404, detail="Deleted item not found")

    # Log restore as transaction
    transaction = Transaction(
        item_id=item.id,
        transaction_type='adjust',
        quantity_change=0,  # No quantity change for restore
        quantity_before=item.quantity_available,
        quantity_after=item.quantity_available,
        reason='Item restored',
        notes='Restored from trash',
        created_at=datetime.now()
    )
    db.add(transaction)

    # Restore - clear deleted_at timestamp
    item.deleted_at = None
    db.commit()
    db.refresh(item)

    # Deserialize JSON fields
    deserialize_item_json_fields(item)
    if item.category:
        item.category_name = item.category.name
    if item.location:
        item.location_name = item.location.name

    return item


@router.delete("/{item_id}/permanent", status_code=204)
def permanently_delete_item(item_id: int, db: Session = Depends(get_db)):
    """
    Permanently delete item from database (hard delete)
    Only works on items already in trash (soft-deleted)
    """
    item = db.query(Item).filter(Item.id == item_id, Item.deleted_at.isnot(None)).first()

    if not item:
        raise HTTPException(status_code=404, detail="Deleted item not found in trash")

    # Hard delete - actually remove from database
    # Cascading deletes will handle transactions and order_items
    db.delete(item)
    db.commit()

    return None


@router.get("/search", response_model=List[ItemResponse])
def search_items(
    q: str = Query(..., min_length=2),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Search items by keyword (excludes deleted items)
    """
    items = db.query(Item).filter(
        Item.deleted_at.is_(None)
    ).filter(
        Item.title.contains(q) |
        (Item.sku.contains(q) if Item.sku else False)
    ).limit(limit).all()

    return items


@router.post("/{source_id}/merge", response_model=ItemResponse)
def merge_items(
    source_id: int,
    target_id: int = Body(..., embed=True),
    db: Session = Depends(get_db)
):
    """
    Merge source item into target item:
    - Transfers all transactions to target
    - Transfers all order items to target
    - Transfers all BOM items to target
    - Adds source quantities to target
    - Soft-deletes source item
    """
    # Validate items exist and are not deleted
    source = db.query(Item).filter(Item.id == source_id, Item.deleted_at.is_(None)).first()
    target = db.query(Item).filter(Item.id == target_id, Item.deleted_at.is_(None)).first()

    if not source:
        raise HTTPException(status_code=404, detail=f"Source item {source_id} not found")
    if not target:
        raise HTTPException(status_code=404, detail=f"Target item {target_id} not found")
    if source_id == target_id:
        raise HTTPException(status_code=400, detail="Cannot merge item into itself")

    # Collect stats for response
    txn_count = db.query(Transaction).filter(Transaction.item_id == source_id).count()
    order_count = db.query(OrderItem).filter(OrderItem.item_id == source_id).count()
    bom_count = db.query(BOMItem).filter(BOMItem.item_id == source_id).count()

    # Update all transactions to point to target
    db.query(Transaction).filter(Transaction.item_id == source_id).update(
        {"item_id": target_id},
        synchronize_session=False
    )

    # Update all order_items to point to target
    db.query(OrderItem).filter(OrderItem.item_id == source_id).update(
        {"item_id": target_id},
        synchronize_session=False
    )

    # Update all BOM items to point to target
    db.query(BOMItem).filter(BOMItem.item_id == source_id).update(
        {"item_id": target_id},
        synchronize_session=False
    )

    # Merge quantities
    target.quantity_available += source.quantity_available
    target.quantity_total += source.quantity_total
    target.quantity_used += source.quantity_used
    target.quantity_reserved += source.quantity_reserved

    # Create audit transaction for the merge
    merge_transaction = Transaction(
        item_id=target_id,
        transaction_type='adjust',
        quantity_change=source.quantity_total,
        quantity_before=target.quantity_total - source.quantity_total,
        quantity_after=target.quantity_total,
        reason='item_merge',
        notes=f'Merged item #{source_id} ({source.sku or "no SKU"}: {source.title}) into this item. '
              f'Transferred {txn_count} transactions, {order_count} order items, {bom_count} BOM items. '
              f'Added {source.quantity_total} total ({source.quantity_available} available, '
              f'{source.quantity_reserved} reserved, {source.quantity_used} used).',
        created_at=datetime.now()
    )
    db.add(merge_transaction)

    # Soft delete source item
    source.deleted_at = datetime.now()

    db.commit()
    db.refresh(target)

    # Deserialize JSON fields
    deserialize_item_json_fields(target)
    if target.category:
        target.category_name = target.category.name
    if target.location:
        target.location_name = target.location.name

    return target
