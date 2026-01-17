"""
Agent API Router - REST endpoints for MCP/Agent access

Exposes 28 tools via HTTP with API key authentication.
Used by Claude Code, ChatGPT, and other agents.
"""
from fastapi import APIRouter, Depends, HTTPException, Header, Query, Body
from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import os
import hashlib

from ..database import get_db
from ..services.agent_service import AgentService
from ..services.settings_service import SettingsService
from ..services.project_service import ProjectService
from ..schemas.project import ProjectCreate, ProjectUpdate, BOMItemCreate


# ========================================
# Authentication
# ========================================

class APIKeyAuth:
    """API key authentication with permission levels"""

    # Permission levels
    READ_ONLY = "read_only"
    STANDARD = "standard"
    ADMIN = "admin"

    @staticmethod
    def _hash_key(key: str) -> str:
        """Hash an API key using SHA256"""
        return hashlib.sha256(key.encode()).hexdigest()

    def get_permission_level(self, api_key: str, db: Session) -> Optional[str]:
        """
        Get permission level for API key

        Checks database first, then falls back to .env
        Uses SettingsService for automatic fallback chain
        """
        settings = SettingsService(db)

        # Get API keys (database → environment fallback)
        readonly_key = settings.get("AGENT_API_KEY_READONLY")
        standard_key = settings.get("AGENT_API_KEY_STANDARD")
        admin_key = settings.get("AGENT_API_KEY_ADMIN")

        # Build key → permission mapping
        keys = {}
        if readonly_key:
            keys[self._hash_key(readonly_key)] = self.READ_ONLY
        if standard_key:
            keys[self._hash_key(standard_key)] = self.STANDARD
        if admin_key:
            keys[self._hash_key(admin_key)] = self.ADMIN

        # Hash provided key and check
        hashed_key = self._hash_key(api_key)
        return keys.get(hashed_key)

    def require_auth(
        self,
        x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
        db: Session = Depends(get_db)
    ) -> str:
        """Dependency to require any valid API key"""
        if not x_api_key:
            raise HTTPException(
                status_code=401,
                detail="Missing X-API-Key header",
                headers={"WWW-Authenticate": "ApiKey"}
            )

        permission = self.get_permission_level(x_api_key, db)
        if not permission:
            raise HTTPException(
                status_code=401,
                detail="Invalid API key",
                headers={"WWW-Authenticate": "ApiKey"}
            )

        return permission

    def require_standard(
        self,
        permission: str = Depends(require_auth)
    ) -> str:
        """Dependency to require Standard or Admin access"""
        if permission not in [self.STANDARD, self.ADMIN]:
            raise HTTPException(
                status_code=403,
                detail="Requires Standard or Admin access"
            )
        return permission

    def require_admin(
        self,
        permission: str = Depends(require_auth)
    ) -> str:
        """Dependency to require Admin access"""
        if permission != self.ADMIN:
            raise HTTPException(
                status_code=403,
                detail="Requires Admin access"
            )
        return permission


auth = APIKeyAuth()

# Make dependencies available
def require_auth(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db)
) -> str:
    return auth.require_auth(x_api_key, db)

def require_standard(permission: str = Depends(require_auth)) -> str:
    return auth.require_standard(permission)

def require_admin(permission: str = Depends(require_auth)) -> str:
    return auth.require_admin(permission)


# ========================================
# Request/Response Models
# ========================================

class SearchRequest(BaseModel):
    query: str
    category_id: Optional[int] = None
    location_id: Optional[int] = None
    inventory_id: Optional[int] = None
    limit: int = 20

class StockOperationRequest(BaseModel):
    quantity: int
    reason: str
    notes: Optional[str] = None

class ReserveStockRequest(BaseModel):
    quantity: int
    project: str
    notes: Optional[str] = None

class MoveInventoryRequest(BaseModel):
    to_inventory_id: int
    reason: Optional[str] = None

class RecordUsageRequest(BaseModel):
    quantity: int
    project: str
    notes: Optional[str] = None
    user: Optional[str] = None
    temporary: bool = False

class UndoUsageRequest(BaseModel):
    transaction_id: int
    reason: Optional[str] = None

class FindSimilarRequest(BaseModel):
    query: Optional[str] = None
    item_id: Optional[int] = None
    category_id: Optional[int] = None
    limit: int = 10

class BuildBOMRequest(BaseModel):
    project_description: str
    required_parts: Optional[List[str]] = None
    allow_substitutions: bool = True
    inventory_id: Optional[int] = None

class ParseOrderRequest(BaseModel):
    text: str
    source: Optional[str] = None

class ExecuteImportRequest(BaseModel):
    preview_data: Dict[str, Any]
    selected_indices: Optional[List[int]] = None
    conflict_resolutions: Optional[Dict[int, str]] = None
    inventory_id: Optional[int] = None

class CreateCategoryRequest(BaseModel):
    name: str
    parent_id: Optional[int] = None
    description: Optional[str] = None

class CreateLocationRequest(BaseModel):
    name: str
    parent_id: Optional[int] = None
    description: Optional[str] = None

class ModifyItemRequest(BaseModel):
    title: Optional[str] = None
    sku: Optional[str] = None
    cost_per_unit: Optional[float] = None
    category_id: Optional[int] = None
    location_id: Optional[int] = None
    low_stock_threshold: Optional[int] = None


# ========================================
# Router
# ========================================

router = APIRouter(prefix="/api/agent", tags=["agent"])


# ========================================
# 1. SEARCH & DISCOVERY (Read-Only Access)
# ========================================

@router.get("/search")
def search_items(
    q: str = Query(..., min_length=1, description="Search query"),
    category_id: Optional[int] = Query(None),
    location_id: Optional[int] = Query(None),
    inventory_id: Optional[int] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Search items by keyword with filters"""
    service = AgentService(db)
    result = service.search_items(
        query=q,
        category_id=category_id,
        location_id=location_id,
        inventory_id=inventory_id,
        limit=limit
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.get("/items/{id_or_sku}")
def get_item(
    id_or_sku: str,
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get full item details by ID or SKU"""
    service = AgentService(db)
    result = service.get_item(id_or_sku)
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.get("/items/{item_id}/stock")
def check_stock(
    item_id: int,
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Check current stock levels"""
    service = AgentService(db)
    result = service.check_stock(item_id)
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.post("/items/similar")
def find_similar(
    request: FindSimilarRequest,
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Find similar items using fuzzy matching"""
    service = AgentService(db)
    result = service.find_similar(
        query=request.query,
        item_id=request.item_id,
        category_id=request.category_id,
        limit=request.limit
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.post("/projects/build-bom")
def build_project_bom(
    request: BuildBOMRequest,
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Build Bill of Materials from inventory"""
    service = AgentService(db)
    result = service.build_project_bom(
        project_description=request.project_description,
        required_parts=request.required_parts,
        allow_substitutions=request.allow_substitutions,
        inventory_id=request.inventory_id
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.get("/inventories")
def list_inventories(
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """List all inventories with item counts and values"""
    service = AgentService(db)
    result = service.list_inventories()
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


# ========================================
# 2. STOCK OPERATIONS (Standard Access)
# ========================================

@router.post("/items/{item_id}/stock/add")
def add_stock(
    item_id: int,
    request: StockOperationRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Add stock to item"""
    service = AgentService(db)
    result = service.add_stock(
        item_id=item_id,
        quantity=request.quantity,
        reason=request.reason,
        notes=request.notes
    )
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.post("/items/{item_id}/stock/remove")
def remove_stock(
    item_id: int,
    request: StockOperationRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Remove stock from item"""
    service = AgentService(db)
    result = service.remove_stock(
        item_id=item_id,
        quantity=request.quantity,
        reason=request.reason,
        notes=request.notes
    )
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.post("/items/{item_id}/stock/reserve")
def reserve_stock(
    item_id: int,
    request: ReserveStockRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Reserve stock for a project"""
    service = AgentService(db)
    result = service.reserve_stock(
        item_id=item_id,
        quantity=request.quantity,
        project=request.project,
        notes=request.notes
    )
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.post("/items/{item_id}/move")
def move_item_to_inventory(
    item_id: int,
    request: MoveInventoryRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Move item to different inventory"""
    service = AgentService(db)
    result = service.move_item_to_inventory(
        item_id=item_id,
        to_inventory_id=request.to_inventory_id,
        reason=request.reason
    )
    if not result.success:
        status_code = 404 if result.error_type in ['ITEM_NOT_FOUND', 'INVENTORY_NOT_FOUND'] else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


# ========================================
# 3. USAGE TRACKING (Standard Access)
# ========================================

@router.post("/items/{item_id}/usage")
def record_usage(
    item_id: int,
    request: RecordUsageRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Record item usage for a project"""
    service = AgentService(db)
    result = service.record_usage(
        item_id=item_id,
        quantity=request.quantity,
        project=request.project,
        notes=request.notes,
        user=request.user,
        temporary=request.temporary
    )
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.post("/usage/undo")
def undo_usage(
    request: UndoUsageRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Undo a usage transaction"""
    service = AgentService(db)
    result = service.undo_usage(
        transaction_id=request.transaction_id,
        reason=request.reason
    )
    if not result.success:
        status_code = 404 if result.error_type in ['TRANSACTION_NOT_FOUND', 'ITEM_NOT_FOUND'] else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


@router.get("/projects/{project_name}/parts")
def get_project_parts(
    project_name: str,
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get all items used in a project"""
    service = AgentService(db)
    result = service.get_project_parts(project_name)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.get("/projects")
def list_projects(
    status: Optional[str] = Query(None),
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """List all projects"""
    service = ProjectService(db)
    projects = service.get_all_projects(status=status, skip=0, limit=100)
    return {"success": True, "projects": [p.__dict__ for p in projects]}


@router.post("/projects")
def create_project(
    project: ProjectCreate,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Create new project"""
    service = ProjectService(db)
    new_project = service.create_project(project)
    return {"success": True, "project": new_project.__dict__}


@router.get("/projects/{project_id}")
def get_project_by_id(
    project_id: int,
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get project by ID"""
    service = ProjectService(db)
    project = service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    return {"success": True, "project": project.__dict__}


@router.patch("/projects/{project_id}")
def update_project(
    project_id: int,
    updates: ProjectUpdate,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Update project"""
    service = ProjectService(db)
    updated = service.update_project(project_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    return {"success": True, "project": updated.__dict__}


@router.delete("/projects/{project_id}")
def delete_project(
    project_id: int,
    permission: str = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Delete project (admin only)"""
    service = ProjectService(db)
    success = service.delete_project(project_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    return {"success": True, "message": f"Project {project_id} deleted"}


@router.post("/projects/{project_id}/bom")
def add_bom_item(
    project_id: int,
    bom_item: BOMItemCreate,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Add item to project BOM"""
    service = ProjectService(db)
    project = service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    try:
        item = service.add_bom_item(project_id, bom_item)
        return {"success": True, "bom_item": {
            "id": item.id,
            "project_id": item.project_id,
            "item_id": item.item_id,
            "item_title": item.item_title,
            "quantity_needed": item.quantity_needed,
            "quantity_allocated": item.quantity_allocated,
            "quantity_used": item.quantity_used,
            "notes": item.notes
        }}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/projects/{project_id}/bom/{bom_item_id}")
def remove_bom_item(
    project_id: int,
    bom_item_id: int,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Remove item from project BOM"""
    service = ProjectService(db)
    success = service.delete_bom_item(bom_item_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"BOM item {bom_item_id} not found")
    return {"success": True, "message": f"BOM item {bom_item_id} removed"}


@router.post("/projects/{project_id}/bom/{bom_item_id}/allocate")
def allocate_bom_stock(
    project_id: int,
    bom_item_id: int,
    quantity: int = Body(..., embed=True),
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Allocate stock to a BOM item"""
    service = ProjectService(db)
    try:
        result = service.allocate_stock(bom_item_id, quantity)
        return {"success": True, **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/projects/{project_id}/bom/{bom_item_id}/use")
def use_bom_stock(
    project_id: int,
    bom_item_id: int,
    quantity: int = Body(..., embed=True),
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Mark allocated stock as used"""
    service = ProjectService(db)
    try:
        result = service.use_stock(bom_item_id, quantity)
        return {"success": True, **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/items/{item_id}/usage-history")
def get_item_usage_history(
    item_id: int,
    limit: int = Query(20, ge=1, le=100),
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get list of projects/transactions where item was used"""
    service = AgentService(db)
    result = service.get_item_usage_history(item_id, limit)
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()


# ========================================
# 4. IMPORT OPERATIONS (Standard Access)
# ========================================

@router.post("/import/parse")
def parse_order(
    request: ParseOrderRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Parse order text and preview import"""
    service = AgentService(db)
    result = service.parse_order(
        text=request.text,
        source=request.source
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.post("/import/execute")
def execute_import(
    request: ExecuteImportRequest,
    permission: str = Depends(require_standard),
    db: Session = Depends(get_db)
):
    """Execute import after user confirmation"""
    service = AgentService(db)
    result = service.execute_import(
        preview_data=request.preview_data,
        selected_indices=request.selected_indices,
        conflict_resolutions=request.conflict_resolutions,
        inventory_id=request.inventory_id
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


# ========================================
# 5. ANALYSIS & REPORTING (Read-Only Access)
# ========================================

@router.get("/reports/low-stock")
def get_low_stock(
    threshold: Optional[int] = Query(None, description="Stock threshold (optional)"),
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get items below stock threshold"""
    service = AgentService(db)
    result = service.get_low_stock(threshold)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.get("/reports/inventory-value")
def get_inventory_value(
    category_id: Optional[int] = Query(None),
    location_id: Optional[int] = Query(None),
    inventory_id: Optional[int] = Query(None),
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Calculate total inventory value"""
    service = AgentService(db)
    result = service.get_inventory_value(
        category_id=category_id,
        location_id=location_id,
        inventory_id=inventory_id
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.get("/reports/recent-activity")
def get_recent_activity(
    days: int = Query(7, ge=1, le=90, description="Number of days to look back"),
    limit: int = Query(50, ge=1, le=200),
    permission: str = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get recent transactions"""
    service = AgentService(db)
    result = service.get_recent_activity(days, limit)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


# ========================================
# 6. ADMIN OPERATIONS (Admin Access)
# ========================================

@router.post("/categories")
def create_category(
    request: CreateCategoryRequest,
    permission: str = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Create new category"""
    service = AgentService(db)
    result = service.create_category(
        name=request.name,
        parent_id=request.parent_id,
        description=request.description
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.post("/locations")
def create_location(
    request: CreateLocationRequest,
    permission: str = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Create new location"""
    service = AgentService(db)
    result = service.create_location(
        name=request.name,
        parent_id=request.parent_id,
        description=request.description
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return result.to_dict()


@router.patch("/items/{item_id}")
def modify_item(
    item_id: int,
    request: ModifyItemRequest,
    permission: str = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Modify item properties"""
    service = AgentService(db)
    result = service.modify_item(
        item_id=item_id,
        title=request.title,
        sku=request.sku,
        cost_per_unit=request.cost_per_unit,
        category_id=request.category_id,
        location_id=request.location_id,
        low_stock_threshold=request.low_stock_threshold
    )
    if not result.success:
        status_code = 404 if result.error_type == 'ITEM_NOT_FOUND' else 400
        raise HTTPException(status_code=status_code, detail=result.error)
    return result.to_dict()
