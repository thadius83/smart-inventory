"""
Categories API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from pydantic import BaseModel
from ..database import get_db
from ..models import Category, Item
from ..schemas.category import CategoryCreate, CategoryUpdate, CategoryResponse

router = APIRouter(prefix="/api/categories", tags=["categories"])


class CategoryStatsResponse(BaseModel):
    """Category with item count"""
    id: int
    name: str
    description: str | None
    parent_id: int | None
    item_count: int


@router.get("/stats", response_model=List[CategoryStatsResponse])
def get_category_stats(parent_only: bool = False, parent_id: int | None = None, db: Session = Depends(get_db)):
    """
    Get categories with item counts
    - parent_only: If True, only return parent categories with counts including subcategories
    - parent_id: If set, only return categories with this parent_id (for subcategories)
    """
    if parent_only:
        # For parent categories, count items in category AND all subcategories
        from sqlalchemy.orm import aliased

        parent_cat = aliased(Category)
        sub_cat = aliased(Category)

        # Get parent categories
        parents = db.query(parent_cat).filter(parent_cat.parent_id.is_(None)).all()

        result = []
        for parent in parents:
            # Count items directly in parent category
            direct_count = db.query(func.count(Item.id)).filter(
                Item.category_id == parent.id,
                Item.deleted_at.is_(None)
            ).scalar()

            # Count items in all subcategories
            subcategory_ids = db.query(sub_cat.id).filter(sub_cat.parent_id == parent.id).all()
            subcategory_ids = [sid[0] for sid in subcategory_ids]

            sub_count = 0
            if subcategory_ids:
                sub_count = db.query(func.count(Item.id)).filter(
                    Item.category_id.in_(subcategory_ids),
                    Item.deleted_at.is_(None)
                ).scalar()

            total_count = direct_count + sub_count

            result.append(CategoryStatsResponse(
                id=parent.id,
                name=parent.name,
                description=parent.description,
                parent_id=parent.parent_id,
                item_count=total_count
            ))

        return result

    # Default behavior for subcategories or all categories
    query = db.query(
        Category.id,
        Category.name,
        Category.description,
        Category.parent_id,
        func.count(Item.id).label('item_count')
    ).outerjoin(
        Item, (Item.category_id == Category.id) & (Item.deleted_at.is_(None))
    )

    if parent_id is not None:
        query = query.filter(Category.parent_id == parent_id)

    categories = query.group_by(Category.id).all()

    return [
        CategoryStatsResponse(
            id=cat.id,
            name=cat.name,
            description=cat.description,
            parent_id=cat.parent_id,
            item_count=cat.item_count
        )
        for cat in categories
    ]


@router.get("", response_model=List[CategoryResponse])
def list_categories(inventory_id: int | None = None, db: Session = Depends(get_db)):
    """
    List all categories

    Args:
        inventory_id: Optional filter - only return categories that have items in this inventory
                     (includes parent categories for proper hierarchy display)
    """
    if inventory_id is not None:
        # Get distinct category IDs that have items in this inventory
        category_ids = db.query(Item.category_id).filter(
            Item.inventory_id == inventory_id,
            Item.deleted_at.is_(None),
            Item.category_id.isnot(None)
        ).distinct().all()

        category_ids_set = {cid[0] for cid in category_ids}

        if not category_ids_set:
            return []

        # Get the actual category objects
        categories_with_items = db.query(Category).filter(Category.id.in_(category_ids_set)).all()

        # Also get parent categories (for hierarchical display)
        parent_ids = {cat.parent_id for cat in categories_with_items if cat.parent_id is not None}

        if parent_ids:
            parent_categories = db.query(Category).filter(Category.id.in_(parent_ids)).all()
            # Combine both sets
            all_categories = categories_with_items + parent_categories
        else:
            all_categories = categories_with_items

        return all_categories
    else:
        categories = db.query(Category).all()

    return categories


@router.get("/{category_id}", response_model=CategoryResponse)
def get_category(category_id: int, db: Session = Depends(get_db)):
    """
    Get single category
    """
    category = db.query(Category).filter(Category.id == category_id).first()

    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    return category


@router.post("", response_model=CategoryResponse, status_code=201)
def create_category(category_data: CategoryCreate, db: Session = Depends(get_db)):
    """
    Create new category
    """
    # Check for duplicate name
    existing = db.query(Category).filter(Category.name == category_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Category '{category_data.name}' already exists")

    category = Category(**category_data.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)

    return category


@router.put("/{category_id}", response_model=CategoryResponse)
def update_category(category_id: int, category_data: CategoryUpdate, db: Session = Depends(get_db)):
    """
    Update existing category
    """
    category = db.query(Category).filter(Category.id == category_id).first()

    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    # Check for duplicate name if name is being changed
    if category_data.name and category_data.name != category.name:
        existing = db.query(Category).filter(Category.name == category_data.name).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Category '{category_data.name}' already exists")

    # Update only provided fields
    update_data = category_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(category, field, value)

    db.commit()
    db.refresh(category)

    return category


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    """
    Delete category
    Prevents deletion if category has items or subcategories
    """
    category = db.query(Category).filter(Category.id == category_id).first()

    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    # Check if category has items
    item_count = db.query(func.count(Item.id)).filter(
        Item.category_id == category_id,
        Item.deleted_at.is_(None)
    ).scalar()

    if item_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete category: {item_count} item(s) still assigned to this category"
        )

    # Check if category has subcategories
    subcategory_count = db.query(func.count(Category.id)).filter(
        Category.parent_id == category_id
    ).scalar()

    if subcategory_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete category: {subcategory_count} subcategory(ies) exist under this category"
        )

    db.delete(category)
    db.commit()

    return None
