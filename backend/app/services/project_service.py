"""
Project Service - Business logic for projects and BOM management
"""
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc, func
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

from ..models.project import Project
from ..models.bom_item import BOMItem
from ..models.item import Item
from ..models.transaction import Transaction
from ..schemas.project import ProjectCreate, ProjectUpdate, BOMItemCreate, BOMItemUpdate

logger = logging.getLogger(__name__)


class ProjectService:
    """Service for managing projects and BOMs"""

    def __init__(self, db: Session):
        self.db = db

    # ========================================
    # Project CRUD
    # ========================================

    def get_all_projects(
        self,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Project]:
        """Get all projects with optional status filter"""
        query = self.db.query(Project)

        if status:
            query = query.filter(Project.status == status)

        query = query.order_by(desc(Project.created_at))
        return query.offset(skip).limit(limit).all()

    def get_project(self, project_id: int) -> Optional[Project]:
        """Get project by ID with BOM items"""
        return self.db.query(Project).options(
            joinedload(Project.bom_items).joinedload(BOMItem.item).joinedload(Item.location)
        ).filter(Project.id == project_id).first()

    def get_project_by_name(self, name: str) -> Optional[Project]:
        """Get project by name"""
        return self.db.query(Project).filter(Project.name == name).first()

    def create_project(self, project_data: ProjectCreate) -> Project:
        """Create a new project"""
        logger.info(f"Creating project: {project_data.name}")

        # Check for duplicate name
        existing = self.get_project_by_name(project_data.name)
        if existing:
            raise ValueError(f"Project with name '{project_data.name}' already exists")

        project = Project(**project_data.model_dump())
        self.db.add(project)
        self.db.commit()
        self.db.refresh(project)

        logger.info(f"Created project: {project.id} - {project.name}")
        return project

    def update_project(self, project_id: int, project_data: ProjectUpdate) -> Project:
        """Update an existing project"""
        logger.info(f"Updating project: {project_id}")

        project = self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        # Update only provided fields
        update_data = project_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(project, field, value)

        self.db.commit()
        self.db.refresh(project)

        logger.info(f"Updated project: {project.id}")
        return project

    def delete_project(self, project_id: int) -> bool:
        """Delete a project (cascades to BOM items)"""
        logger.info(f"Deleting project: {project_id}")

        project = self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        self.db.delete(project)
        self.db.commit()

        logger.info(f"Deleted project: {project_id}")
        return True

    # ========================================
    # BOM Item CRUD
    # ========================================

    def get_bom_items(self, project_id: int) -> List[BOMItem]:
        """Get all BOM items for a project"""
        return self.db.query(BOMItem).filter(
            BOMItem.project_id == project_id
        ).all()

    def get_bom_item(self, bom_item_id: int) -> Optional[BOMItem]:
        """Get a specific BOM item"""
        return self.db.query(BOMItem).filter(BOMItem.id == bom_item_id).first()

    def add_bom_item(self, project_id: int, bom_data: BOMItemCreate) -> BOMItem:
        """Add an item to project BOM"""
        logger.info(f"Adding BOM item to project {project_id}")

        # Verify project exists
        project = self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        # Verify item exists if item_id provided
        if bom_data.item_id:
            item = self.db.query(Item).filter(Item.id == bom_data.item_id).first()
            if not item:
                raise ValueError(f"Item {bom_data.item_id} not found")

        bom_item = BOMItem(
            project_id=project_id,
            **bom_data.model_dump()
        )
        self.db.add(bom_item)
        self.db.commit()
        self.db.refresh(bom_item)

        logger.info(f"Added BOM item: {bom_item.id}")
        return bom_item

    def update_bom_item(self, bom_item_id: int, bom_data: BOMItemUpdate) -> BOMItem:
        """Update a BOM item"""
        logger.info(f"Updating BOM item: {bom_item_id}")

        bom_item = self.get_bom_item(bom_item_id)
        if not bom_item:
            raise ValueError(f"BOM item {bom_item_id} not found")

        # Update only provided fields
        update_data = bom_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(bom_item, field, value)

        self.db.commit()
        self.db.refresh(bom_item)

        logger.info(f"Updated BOM item: {bom_item.id}")
        return bom_item

    def delete_bom_item(self, bom_item_id: int) -> bool:
        """Remove an item from BOM"""
        logger.info(f"Deleting BOM item: {bom_item_id}")

        bom_item = self.get_bom_item(bom_item_id)
        if not bom_item:
            raise ValueError(f"BOM item {bom_item_id} not found")

        self.db.delete(bom_item)
        self.db.commit()

        logger.info(f"Deleted BOM item: {bom_item_id}")
        return True

    # ========================================
    # Stock Allocation
    # ========================================

    def allocate_stock(self, bom_item_id: int, quantity: int) -> Dict[str, Any]:
        """
        Allocate stock to a BOM item

        This reserves inventory for the project by:
        1. Checking item availability
        2. Updating quantity_allocated on BOM item
        3. Updating item quantities (available/reserved)
        4. Creating a transaction record for audit trail
        """
        logger.info(f"Allocating {quantity} units to BOM item {bom_item_id}")

        bom_item = self.get_bom_item(bom_item_id)
        if not bom_item:
            raise ValueError(f"BOM item {bom_item_id} not found")

        if not bom_item.item_id:
            raise ValueError("Cannot allocate stock for wishlist items (no item_id)")

        item = self.db.query(Item).filter(Item.id == bom_item.item_id).first()
        if not item:
            raise ValueError(f"Item {bom_item.item_id} not found")

        # Get project for reference
        project = self.get_project(bom_item.project_id)

        # Check availability - allocate what we can
        actual_allocated = min(quantity, item.quantity_available)
        shortage = quantity - actual_allocated

        # Create transaction FIRST (transaction-first design)
        # Only create transaction for what we actually reserved
        if actual_allocated > 0:
            transaction = Transaction(
                item_id=item.id,
                transaction_type='reserve',
                quantity_change=-actual_allocated,  # Negative because removing from available
                quantity_before=item.quantity_available,
                quantity_after=item.quantity_available - actual_allocated,
                reason='project_allocation',
                notes=f"Allocated {actual_allocated} to project: {project.name} (BOM item #{bom_item_id}){f' - Shortage: {shortage} units' if shortage > 0 else ''}",
                reference_id=bom_item.project_id,
                reference_type='project'
            )
            self.db.add(transaction)

        # Update allocation - track full requested amount even if we don't have stock
        bom_item.quantity_allocated += quantity
        item.quantity_available -= actual_allocated
        item.quantity_reserved += actual_allocated

        self.db.commit()
        self.db.refresh(bom_item)

        if shortage > 0:
            logger.warning(f"Allocated {actual_allocated}/{quantity} units - {shortage} unit shortage")
            message = f"Allocated {actual_allocated} units. Shortage: {shortage} units (order needed)"
        else:
            logger.info(f"Allocated {quantity} units successfully")
            message = f"Allocated {quantity} units"

        return {
            "success": True,
            "message": message,
            "bom_item": bom_item,
            "item_quantity_available": item.quantity_available,
            "shortage": shortage,
            "actual_allocated": actual_allocated,
            "transaction_id": transaction.id if actual_allocated > 0 else None
        }

    def deallocate_stock(self, bom_item_id: int, quantity: int) -> Dict[str, Any]:
        """
        Release allocated stock back to inventory

        Returns reserved stock to available pool and creates transaction record
        CRITICAL: Only returns what was physically reserved, not theoretical allocations
        """
        logger.info(f"Deallocating {quantity} units from BOM item {bom_item_id}")

        bom_item = self.get_bom_item(bom_item_id)
        if not bom_item:
            raise ValueError(f"BOM item {bom_item_id} not found")

        if not bom_item.item_id:
            raise ValueError("Cannot deallocate stock for wishlist items")

        # Clamp requested quantity to allocated to avoid hard failure on user input
        if quantity > bom_item.quantity_allocated:
            logger.warning(
                f"Requested deallocate {quantity} > allocated {bom_item.quantity_allocated}, clamping to allocated."
            )
            quantity = bom_item.quantity_allocated

        item = self.db.query(Item).filter(Item.id == bom_item.item_id).first()
        if not item:
            raise ValueError(f"Item {bom_item.item_id} not found")

        # Get project for reference
        project = self.get_project(bom_item.project_id)

        # CRITICAL FIX: Calculate how much was actually physically reserved
        # quantity_allocated may be higher than quantity_reserved due to over-allocation
        # We can only return what was actually reserved
        actual_reserved_for_this_bom = min(bom_item.quantity_allocated, item.quantity_reserved)
        actual_to_deallocate = min(quantity, actual_reserved_for_this_bom)

        # Create transaction ONLY for what we're actually returning (transaction-first design)
        if actual_to_deallocate > 0:
            transaction = Transaction(
                item_id=item.id,
                transaction_type='release',
                quantity_change=actual_to_deallocate,  # Only what was actually reserved
                quantity_before=item.quantity_available,
                quantity_after=item.quantity_available + actual_to_deallocate,
                reason='project_deallocation',
                notes=f"Released {actual_to_deallocate} from project: {project.name} (BOM item #{bom_item_id})"
                     + (f" - {quantity - actual_to_deallocate} were backordered" if actual_to_deallocate < quantity else ""),
                reference_id=bom_item.project_id,
                reference_type='project'
            )
            self.db.add(transaction)
            transaction_id = transaction.id
        else:
            transaction_id = None

        # Update allocation (theoretical - reduce by requested amount)
        bom_item.quantity_allocated -= quantity
        # Update physical stock (only return what was actually reserved)
        item.quantity_reserved -= actual_to_deallocate
        item.quantity_available += actual_to_deallocate

        self.db.commit()
        self.db.refresh(bom_item)

        logger.info(f"Deallocated {actual_to_deallocate}/{quantity} units (backordered: {quantity - actual_to_deallocate})")
        return {
            "success": True,
            "message": f"Deallocated {actual_to_deallocate} units" +
                      (f" ({quantity - actual_to_deallocate} were backordered)" if actual_to_deallocate < quantity else ""),
            "bom_item": bom_item,
            "item_quantity_available": item.quantity_available,
            "actual_deallocated": actual_to_deallocate,
            "transaction_id": transaction_id
        }

    def use_stock(self, bom_item_id: int, quantity: int) -> Dict[str, Any]:
        """
        Mark allocated stock as used/consumed for a project

        This records actual usage of components by:
        1. Decreasing quantity_allocated on BOM item
        2. Increasing quantity_used on BOM item
        3. Decreasing item.quantity_reserved
        4. Increasing item.quantity_used
        5. Creating a transaction record with type 'consume'

        CRITICAL: Can only use what was physically reserved, not theoretical allocations
        """
        logger.info(f"Recording usage of {quantity} units from BOM item {bom_item_id}")

        bom_item = self.get_bom_item(bom_item_id)
        if not bom_item:
            raise ValueError(f"BOM item {bom_item_id} not found")

        if not bom_item.item_id:
            raise ValueError("Cannot record usage for wishlist items (no item_id)")

        if quantity > bom_item.quantity_allocated:
            raise ValueError(
                f"Cannot use {quantity} units. "
                f"Only {bom_item.quantity_allocated} allocated"
            )

        item = self.db.query(Item).filter(Item.id == bom_item.item_id).first()
        if not item:
            raise ValueError(f"Item {bom_item.item_id} not found")

        # Get project for reference
        project = self.get_project(bom_item.project_id)

        # CRITICAL: Calculate how much was actually physically reserved
        # Similar to deallocation - can only use what was physically reserved
        actual_reserved_for_this_bom = min(bom_item.quantity_allocated, item.quantity_reserved)
        actual_to_use = min(quantity, actual_reserved_for_this_bom)

        # Create transaction FIRST for actual usage (transaction-first design)
        if actual_to_use > 0:
            transaction = Transaction(
                item_id=item.id,
                transaction_type='consume',
                quantity_change=-actual_to_use,  # Removing from reserved
                quantity_before=item.quantity_reserved,  # Before was reserved quantity
                quantity_after=item.quantity_reserved - actual_to_use,
                reason='project_usage',
                notes=f"Used {actual_to_use} for project: {project.name} (BOM item #{bom_item_id})"
                     + (f" - {quantity - actual_to_use} were backordered" if actual_to_use < quantity else ""),
                reference_id=bom_item.project_id,
                reference_type='project'
            )
            self.db.add(transaction)
            transaction_id = transaction.id
        else:
            transaction_id = None

        # Update BOM item quantities
        bom_item.quantity_allocated -= quantity  # Reduce allocation
        bom_item.quantity_used += quantity  # Track usage

        # Update item quantities
        item.quantity_reserved -= actual_to_use  # Remove from reserved
        item.quantity_used += actual_to_use  # Add to used

        self.db.commit()
        self.db.refresh(bom_item)

        logger.info(f"Recorded usage of {actual_to_use}/{quantity} units (backordered: {quantity - actual_to_use})")
        return {
            "success": True,
            "message": f"Recorded usage of {actual_to_use} units" +
                      (f" ({quantity - actual_to_use} were backordered)" if actual_to_use < quantity else ""),
            "bom_item": bom_item,
            "item_quantity_reserved": item.quantity_reserved,
            "item_quantity_used": item.quantity_used,
            "actual_used": actual_to_use,
            "transaction_id": transaction_id
        }

    # ========================================
    # Project Statistics
    # ========================================

    def get_project_stats(self, project_id: int) -> Dict[str, Any]:
        """Calculate project statistics"""
        project = self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        bom_items = self.get_bom_items(project_id)

        stats = {
            "bom_item_count": len(bom_items),
            "total_needed": sum(item.quantity_needed for item in bom_items),
            "total_allocated": sum(item.quantity_allocated for item in bom_items),
            "total_used": sum(item.quantity_used for item in bom_items),
            "estimated_cost": project.estimated_cost or 0,
            "actual_cost": project.actual_cost or 0,
        }

        return stats

    def get_shopping_list(self, project_id: int) -> Dict[str, Any]:
        """
        Generate shopping list for a project

        Returns items that are needed but not fully allocated (shortage > 0).
        Only includes items with an item_id (not wishlist items).
        """
        project = self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        bom_items = self.get_bom_items(project_id)

        shopping_items = []
        for bom_item in bom_items:
            # Skip wishlist items (no item_id)
            if not bom_item.item_id:
                continue

            # Calculate unallocated shortage
            unallocated = bom_item.quantity_needed - bom_item.quantity_allocated
            if unallocated > 0:
                item = self.db.query(Item).filter(Item.id == bom_item.item_id).first()

                # Only add to shopping list if shortage exceeds available inventory
                # (i.e., we actually need to ORDER more, not just allocate from stock)
                to_order = unallocated - item.quantity_available
                if to_order > 0:
                    shopping_items.append({
                        "bom_item_id": bom_item.id,
                        "item_id": item.id,
                        "sku": item.sku,
                        "title": item.title,
                        "quantity_needed": bom_item.quantity_needed,
                        "quantity_allocated": bom_item.quantity_allocated,
                        "quantity_available": item.quantity_available,
                        "shortage": to_order,  # How much we need to buy
                        "cost_per_unit": item.cost_per_unit,
                        "estimated_cost": to_order * item.cost_per_unit,
                        "category": item.category.name if item.category else None,
                        "location": item.location.name if item.location else None,
                        "notes": bom_item.notes
                    })

        total_cost = sum(item["estimated_cost"] for item in shopping_items)

        return {
            "project_id": project.id,
            "project_name": project.name,
            "items": shopping_items,
            "total_items": len(shopping_items),
            "total_cost": total_cost
        }

    def export_shopping_list(self, project_id: int, format: str = "txt") -> tuple[str, str]:
        """
        Export shopping list in TXT or CSV format

        Returns: (content, filename)
        """
        shopping_list = self.get_shopping_list(project_id)
        project_name = shopping_list["project_name"].replace(" ", "_")
        timestamp = datetime.now().strftime("%Y%m%d")

        if format == "csv":
            import csv
            import io

            output = io.StringIO()
            writer = csv.writer(output)

            # Header
            writer.writerow([
                "SKU", "Item", "Category", "Location",
                "Needed", "Allocated", "Shortage",
                "Cost/Unit", "Total Cost", "Notes"
            ])

            # Data rows
            for item in shopping_list["items"]:
                writer.writerow([
                    item["sku"],
                    item["title"],
                    item["category"] or "",
                    item["location"] or "",
                    item["quantity_needed"],
                    item["quantity_allocated"],
                    item["shortage"],
                    f"${item['cost_per_unit']:.2f}",
                    f"${item['estimated_cost']:.2f}",
                    item["notes"] or ""
                ])

            # Total row
            writer.writerow([])
            writer.writerow(["", "", "", "", "", "", "TOTAL:", "", f"${shopping_list['total_cost']:.2f}", ""])

            filename = f"shopping_list_{project_name}_{timestamp}.csv"
            return output.getvalue(), filename

        else:  # txt format
            lines = []
            lines.append(f"SHOPPING LIST - {shopping_list['project_name']}")
            lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
            lines.append("=" * 80)
            lines.append("")

            if not shopping_list["items"]:
                lines.append("No items needed - project fully allocated!")
            else:
                for idx, item in enumerate(shopping_list["items"], 1):
                    lines.append(f"{idx}. {item['title']}")
                    lines.append(f"   SKU: {item['sku']}")
                    if item['category']:
                        lines.append(f"   Category: {item['category']}")
                    if item['location']:
                        lines.append(f"   Location: {item['location']}")
                    lines.append(f"   Quantity to Buy: {item['shortage']} (need {item['quantity_needed']}, have {item['quantity_allocated']})")
                    lines.append(f"   Cost: ${item['cost_per_unit']:.2f} each = ${item['estimated_cost']:.2f} total")
                    if item['notes']:
                        lines.append(f"   Notes: {item['notes']}")
                    lines.append("")

                lines.append("=" * 80)
                lines.append(f"TOTAL COST: ${shopping_list['total_cost']:.2f}")
                lines.append(f"TOTAL ITEMS: {shopping_list['total_items']}")

            filename = f"shopping_list_{project_name}_{timestamp}.txt"
            return "\n".join(lines), filename
