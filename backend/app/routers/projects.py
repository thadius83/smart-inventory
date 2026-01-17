"""
Projects API Router - REST endpoints for project and BOM management
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import logging
import io

from ..database import get_db
from ..services.project_service import ProjectService
from ..schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectWithBOM,
    ProjectSummary,
    BOMItemCreate,
    BOMItemUpdate,
    BOMItemResponse,
    AllocateStockRequest,
    AllocateStockResponse,
    UseStockRequest,
    UseStockResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/projects", tags=["projects"])


# ========================================
# Project CRUD
# ========================================

@router.get("/", response_model=List[ProjectResponse])
def list_projects(
    status: Optional[str] = Query(None, description="Filter by status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    """
    List all projects

    Supports filtering by status and pagination.
    """
    logger.debug(f"Listing projects (status={status}, skip={skip}, limit={limit})")
    service = ProjectService(db)
    projects = service.get_all_projects(status=status, skip=skip, limit=limit)

    # Enrich with stats
    result = []
    for project in projects:
        stats = service.get_project_stats(project.id)
        project_dict = project.__dict__.copy()
        project_dict.update(stats)
        result.append(ProjectResponse(**project_dict))

    return result


@router.get("/{project_id}", response_model=ProjectWithBOM)
def get_project(
    project_id: int,
    db: Session = Depends(get_db)
):
    """
    Get project details with full BOM

    Returns project with all BOM items and enriched data.
    """
    logger.debug(f"Getting project: {project_id}")
    service = ProjectService(db)
    project = service.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")

    # Enrich with stats
    stats = service.get_project_stats(project_id)
    project_dict = project.__dict__.copy()
    project_dict.update(stats)

    # Enrich BOM items
    bom_items_enriched = []
    for bom_item in project.bom_items:
        bom_dict = bom_item.__dict__.copy()
        if bom_item.item:
            bom_dict['item_title'] = bom_item.item.title
            bom_dict['item_sku'] = bom_item.item.sku
            bom_dict['item_category'] = bom_item.item.category.name if bom_item.item.category else None
            bom_dict['item_location'] = bom_item.item.location.name if bom_item.item.location else None
            bom_dict['item_quantity_available'] = bom_item.item.quantity_available
            bom_dict['item_quantity_reserved'] = bom_item.item.quantity_reserved
            bom_dict['item_cost_per_unit'] = bom_item.item.cost_per_unit
        bom_items_enriched.append(BOMItemResponse(**bom_dict))

    project_dict['bom_items'] = bom_items_enriched
    return ProjectWithBOM(**project_dict)


@router.post("/", response_model=ProjectResponse, status_code=201)
def create_project(
    project: ProjectCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new project

    Creates a project with initial status 'planning'.
    """
    logger.info(f"Creating project: {project.name}")
    service = ProjectService(db)

    try:
        new_project = service.create_project(project)
        stats = service.get_project_stats(new_project.id)
        project_dict = new_project.__dict__.copy()
        project_dict.update(stats)
        return ProjectResponse(**project_dict)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project: ProjectUpdate,
    db: Session = Depends(get_db)
):
    """
    Update a project

    Updates only the fields provided in the request.
    """
    logger.info(f"Updating project: {project_id}")
    service = ProjectService(db)

    try:
        updated_project = service.update_project(project_id, project)
        stats = service.get_project_stats(project_id)
        project_dict = updated_project.__dict__.copy()
        project_dict.update(stats)
        return ProjectResponse(**project_dict)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a project

    Cascades to all BOM items.
    """
    logger.info(f"Deleting project: {project_id}")
    service = ProjectService(db)

    try:
        service.delete_project(project_id)
        return {"success": True, "message": f"Project {project_id} deleted"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ========================================
# BOM Management
# ========================================

@router.post("/{project_id}/bom", response_model=BOMItemResponse, status_code=201)
def add_bom_item(
    project_id: int,
    bom_item: BOMItemCreate,
    db: Session = Depends(get_db)
):
    """
    Add an item to project BOM

    Can add existing inventory items or wishlist items.
    """
    logger.info(f"Adding BOM item to project {project_id}")
    service = ProjectService(db)

    try:
        new_bom_item = service.add_bom_item(project_id, bom_item)
        bom_dict = new_bom_item.__dict__.copy()
        if new_bom_item.item:
            bom_dict['item_sku'] = new_bom_item.item.sku
            bom_dict['item_category'] = new_bom_item.item.category.name if new_bom_item.item.category else None
            bom_dict['item_quantity_available'] = new_bom_item.item.quantity_available
            bom_dict['item_cost_per_unit'] = new_bom_item.item.cost_per_unit
        return BOMItemResponse(**bom_dict)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/bom/{bom_item_id}", response_model=BOMItemResponse)
def update_bom_item(
    bom_item_id: int,
    bom_item: BOMItemUpdate,
    db: Session = Depends(get_db)
):
    """
    Update a BOM item

    Updates only the fields provided in the request.
    """
    logger.info(f"Updating BOM item: {bom_item_id}")
    service = ProjectService(db)

    try:
        updated_bom_item = service.update_bom_item(bom_item_id, bom_item)
        bom_dict = updated_bom_item.__dict__.copy()
        if updated_bom_item.item:
            bom_dict['item_sku'] = updated_bom_item.item.sku
            bom_dict['item_category'] = updated_bom_item.item.category.name if updated_bom_item.item.category else None
            bom_dict['item_quantity_available'] = updated_bom_item.item.quantity_available
            bom_dict['item_cost_per_unit'] = updated_bom_item.item.cost_per_unit
        return BOMItemResponse(**bom_dict)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/bom/{bom_item_id}")
def delete_bom_item(
    bom_item_id: int,
    db: Session = Depends(get_db)
):
    """
    Remove an item from BOM

    Deletes the BOM item entry.
    """
    logger.info(f"Deleting BOM item: {bom_item_id}")
    service = ProjectService(db)

    try:
        service.delete_bom_item(bom_item_id)
        return {"success": True, "message": f"BOM item {bom_item_id} deleted"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ========================================
# Stock Allocation
# ========================================

@router.post("/bom/{bom_item_id}/allocate", response_model=AllocateStockResponse)
def allocate_stock(
    bom_item_id: int,
    request: AllocateStockRequest,
    db: Session = Depends(get_db)
):
    """
    Allocate stock to a BOM item

    Reserves inventory for the project.
    """
    logger.info(f"Allocating {request.quantity} units to BOM item {bom_item_id}")
    service = ProjectService(db)

    try:
        result = service.allocate_stock(bom_item_id, request.quantity)
        bom_dict = result['bom_item'].__dict__.copy()
        if result['bom_item'].item:
            bom_dict['item_sku'] = result['bom_item'].item.sku
            bom_dict['item_category'] = result['bom_item'].item.category.name if result['bom_item'].item.category else None
            bom_dict['item_quantity_available'] = result['item_quantity_available']
            bom_dict['item_cost_per_unit'] = result['bom_item'].item.cost_per_unit

        return AllocateStockResponse(
            success=True,
            message=result['message'],
            bom_item=BOMItemResponse(**bom_dict)
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bom/{bom_item_id}/deallocate")
def deallocate_stock(
    bom_item_id: int,
    request: AllocateStockRequest,
    db: Session = Depends(get_db)
):
    """
    Release allocated stock

    Returns reserved stock to available inventory.
    """
    logger.info(f"Deallocating {request.quantity} units from BOM item {bom_item_id}")
    service = ProjectService(db)

    try:
        result = service.deallocate_stock(bom_item_id, request.quantity)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bom/{bom_item_id}/use", response_model=UseStockResponse)
def use_stock(
    bom_item_id: int,
    request: UseStockRequest,
    db: Session = Depends(get_db)
):
    """
    Mark allocated stock as used/consumed

    Decreases allocated quantity and increases used quantity,
    creating a 'consume' transaction for audit trail.
    """
    logger.info(f"Using {request.quantity} units from BOM item {bom_item_id}")
    service = ProjectService(db)

    try:
        result = service.use_stock(bom_item_id, request.quantity)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{project_id}/shopping-list")
def get_shopping_list(
    project_id: int,
    db: Session = Depends(get_db)
):
    """
    Get shopping list for a project

    Returns BOM items that need ordering (shortage > 0).
    Includes shortage calculations and estimated costs.
    """
    logger.debug(f"Getting shopping list for project {project_id}")
    service = ProjectService(db)

    try:
        return service.get_shopping_list(project_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{project_id}/shopping-list/export")
def export_shopping_list(
    project_id: int,
    format: str = Query("txt", pattern="^(txt|csv)$"),
    db: Session = Depends(get_db)
):
    """
    Export shopping list as TXT or CSV file

    Query params:
    - format: 'txt' for checklist or 'csv' for spreadsheet
    """
    logger.debug(f"Exporting shopping list for project {project_id} as {format}")
    service = ProjectService(db)

    try:
        content, filename = service.export_shopping_list(project_id, format)

        # Return as downloadable file
        media_type = "text/plain" if format == "txt" else "text/csv"
        return StreamingResponse(
            io.BytesIO(content.encode('utf-8')),
            media_type=media_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
