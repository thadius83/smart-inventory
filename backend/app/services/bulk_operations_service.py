"""
Bulk Operations Service - Batch operations on multiple items with undo support
"""
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from datetime import datetime
import re
import logging

from ..models import Item, BulkOperation, Tag, Transaction
from ..schemas.bulk_operations import BulkOperationResult, FailedItem, BulkOperationSummary

logger = logging.getLogger(__name__)


class BulkOperationsService:
    """
    Service for performing bulk operations on multiple items with full undo capability

    All operations follow the pattern:
    1. Validate all items exist
    2. Capture previous state (for undo)
    3. Create BulkOperation record
    4. Perform operation on each item
    5. Commit transaction
    6. Return result with bulk_operation_id for undo
    """

    def __init__(self, db: Session):
        self.db = db

    def _validate_items(self, item_ids: List[int]) -> List[Item]:
        """
        Validate that all items exist and are not deleted

        Args:
            item_ids: List of item IDs to validate

        Returns:
            List of Item objects

        Raises:
            ValueError: If any items not found or deleted
        """
        items = self.db.query(Item).filter(
            Item.id.in_(item_ids),
            Item.deleted_at.is_(None)
        ).all()

        if len(items) != len(item_ids):
            found_ids = {item.id for item in items}
            missing_ids = set(item_ids) - found_ids
            raise ValueError(f"Items not found or deleted: {missing_ids}")

        return items

    def _normalize_tag(self, tag: str) -> str:
        """Normalize tag name (lowercase, hyphenated, no special chars)"""
        tag = tag.lower().strip()
        tag = re.sub(r'[^\w\s-]', '', tag)
        tag = re.sub(r'[\s_]+', '-', tag)
        return tag

    # =========================================================================
    # BULK OPERATION: MOVE LOCATION
    # =========================================================================

    def move_location(
        self,
        item_ids: List[int],
        location_id: int,
        storage_container: Optional[str] = None
    ) -> BulkOperationResult:
        """
        Move multiple items to a new location with undo support

        Args:
            item_ids: List of item IDs to move
            location_id: Destination location ID
            storage_container: Optional storage container name

        Returns:
            BulkOperationResult with success/failed counts and bulk_operation_id for undo
        """
        # 1. Validate all items exist
        items = self._validate_items(item_ids)

        # 2. Capture previous state for undo
        previous_state = [
            {
                "item_id": item.id,
                "location_id": item.location_id,
                "storage_container": item.storage_container
            }
            for item in items
        ]

        # 3. Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="move_location",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={
                "location_id": location_id,
                "storage_container": storage_container
            }
        )
        self.db.add(bulk_op)
        self.db.flush()  # Get bulk_op.id

        # 4. Update items and create audit trail transactions
        success_count = 0
        failed_items = []

        for item in items:
            try:
                # Capture old values for transaction
                old_location_id = item.location_id
                old_storage_container = item.storage_container

                # Update item
                item.location_id = location_id
                item.storage_container = storage_container

                # Create transaction for audit trail
                transaction = Transaction(
                    item_id=item.id,
                    transaction_type='transfer',
                    quantity_change=0,  # No stock change, just location
                    quantity_before=item.quantity_available,
                    quantity_after=item.quantity_available,
                    location_from_id=old_location_id,
                    location_to_id=location_id,
                    reason='Bulk location move',
                    notes=f"Bulk operation #{bulk_op.id}: Moved to {storage_container or 'location'}"
                )
                self.db.add(transaction)

                success_count += 1
            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # 5. Commit
        self.db.commit()

        # 6. Return result
        message = f"Moved {success_count} items to location"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # BULK OPERATION: ADD TAGS
    # =========================================================================

    def add_tags(self, item_ids: List[int], tag_names: List[str]) -> BulkOperationResult:
        """
        Add tags to multiple items with undo support

        Args:
            item_ids: List of item IDs
            tag_names: List of tag names to add

        Returns:
            BulkOperationResult with success/failed counts and bulk_operation_id for undo
        """
        # 1. Validate all items exist
        items = self._validate_items(item_ids)

        # 2. Normalize and get/create tags
        normalized_tags = [self._normalize_tag(name) for name in tag_names]
        tags_to_add = []

        for tag_name in normalized_tags:
            if not tag_name:
                continue

            # Get or create Tag
            tag = self.db.query(Tag).filter(Tag.name == tag_name).first()
            if not tag:
                tag = Tag(name=tag_name, usage_count=0)
                self.db.add(tag)
                self.db.flush()

            tags_to_add.append(tag)

        # 3. Capture previous state (current tag IDs for each item)
        previous_state = [
            {
                "item_id": item.id,
                "tag_ids": [tag.id for tag in item.tags] if item.tags else []
            }
            for item in items
        ]

        # 4. Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="add_tags",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={"tag_names": tag_names}
        )
        self.db.add(bulk_op)
        self.db.flush()

        # 5. Add tags to items and create audit trail
        success_count = 0
        failed_items = []

        for item in items:
            try:
                # Add tags
                tags_added = []
                for tag in tags_to_add:
                    if tag not in item.tags:
                        item.tags.append(tag)
                        tag.usage_count += 1
                        tags_added.append(tag.name)

                # Create transaction for audit trail
                if tags_added:
                    transaction = Transaction(
                        item_id=item.id,
                        transaction_type='adjust',
                        quantity_change=0,
                        quantity_before=item.quantity_available,
                        quantity_after=item.quantity_available,
                        reason='Bulk tag addition',
                        notes=f"Bulk operation #{bulk_op.id}: Added tags: {', '.join(tags_added)}"
                    )
                    self.db.add(transaction)

                success_count += 1
            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # 6. Commit
        self.db.commit()

        # 7. Return result
        message = f"Added {len(tags_to_add)} tags to {success_count} items"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # BULK OPERATION: REMOVE TAGS
    # =========================================================================

    def remove_tags(self, item_ids: List[int], tag_names: List[str]) -> BulkOperationResult:
        """
        Remove tags from multiple items with undo support

        Args:
            item_ids: List of item IDs
            tag_names: List of tag names to remove

        Returns:
            BulkOperationResult with success/failed counts and bulk_operation_id for undo
        """
        # 1. Validate all items exist
        items = self._validate_items(item_ids)

        # 2. Normalize and find tags to remove
        normalized_tags = [self._normalize_tag(name) for name in tag_names]
        tags_to_remove = self.db.query(Tag).filter(Tag.name.in_(normalized_tags)).all()

        # 3. Capture previous state
        previous_state = [
            {
                "item_id": item.id,
                "tag_ids": [tag.id for tag in item.tags] if item.tags else []
            }
            for item in items
        ]

        # 4. Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="remove_tags",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={"tag_names": tag_names}
        )
        self.db.add(bulk_op)
        self.db.flush()

        # 5. Remove tags from items and create audit trail
        success_count = 0
        failed_items = []

        for item in items:
            try:
                # Remove tags
                tags_removed = []
                for tag in tags_to_remove:
                    if tag in item.tags:
                        item.tags.remove(tag)
                        tag.usage_count = max(0, tag.usage_count - 1)
                        tags_removed.append(tag.name)

                # Create transaction for audit trail
                if tags_removed:
                    transaction = Transaction(
                        item_id=item.id,
                        transaction_type='adjust',
                        quantity_change=0,
                        quantity_before=item.quantity_available,
                        quantity_after=item.quantity_available,
                        reason='Bulk tag removal',
                        notes=f"Bulk operation #{bulk_op.id}: Removed tags: {', '.join(tags_removed)}"
                    )
                    self.db.add(transaction)

                success_count += 1
            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # 6. Commit
        self.db.commit()

        # 7. Return result
        message = f"Removed {len(tags_to_remove)} tags from {success_count} items"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # BULK OPERATION: UPDATE CATEGORY
    # =========================================================================

    def update_category(self, item_ids: List[int], category_id: int) -> BulkOperationResult:
        """
        Update category for multiple items with undo support

        Args:
            item_ids: List of item IDs
            category_id: New category ID

        Returns:
            BulkOperationResult with success/failed counts and bulk_operation_id for undo
        """
        # 1. Validate all items exist
        items = self._validate_items(item_ids)

        # 2. Capture previous state
        previous_state = [
            {
                "item_id": item.id,
                "category_id": item.category_id,
                "ai_category": item.ai_category,
                "ai_subcategory": item.ai_subcategory
            }
            for item in items
        ]

        # 3. Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="update_category",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={"category_id": category_id}
        )
        self.db.add(bulk_op)
        self.db.flush()

        # 4. Update items
        success_count = 0
        failed_items = []

        for item in items:
            try:
                item.category_id = category_id
                # Clear AI categorization when manually updated
                item.ai_category = None
                item.ai_subcategory = None
                item.ai_confidence = None
                success_count += 1
            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # 5. Commit
        self.db.commit()

        # 6. Return result
        message = f"Updated category for {success_count} items"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # BULK OPERATION: RECATEGORIZE
    # =========================================================================

    def recategorize(
        self,
        item_ids: Optional[List[int]] = None,
        category_id: Optional[int] = None,
        inventory_id: Optional[int] = None,
        suggestions: Optional[List[Dict[str, Any]]] = None
    ) -> BulkOperationResult:
        """
        AI re-categorize items with undo support

        Args:
            item_ids: Specific items to recategorize
            category_id: All items in this category
            inventory_id: All items in this inventory

        Returns:
            BulkOperationResult with success/failed counts
        """
        from ..models.item import Item
        from ..services.ai_service import AIService
        from ..services.category_service import CategoryService

        # Determine which items to recategorize
        if item_ids:
            items = self._validate_items(item_ids)
        elif category_id:
            items = self.db.query(Item).filter(
                Item.category_id == category_id,
                Item.deleted_at.is_(None)
            ).all()
        elif inventory_id:
            items = self.db.query(Item).filter(
                Item.inventory_id == inventory_id,
                Item.deleted_at.is_(None)
            ).all()
        else:
            raise ValueError("Must specify item_ids, category_id, or inventory_id")

        if not items:
            raise ValueError("No items found to recategorize")

        # Capture previous state
        previous_state = [
            {
                "item_id": item.id,
                "category_id": item.category_id,
                "ai_category": item.ai_category,
                "ai_subcategory": item.ai_subcategory,
                "ai_confidence": item.ai_confidence
            }
            for item in items
        ]

        # Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="recategorize",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={
                "item_ids": item_ids,
                "category_id": category_id,
                "inventory_id": inventory_id
            }
        )
        self.db.add(bulk_op)
        self.db.flush()

        # Initialize services
        ai_service = AIService(db=self.db)
        cat_service = CategoryService(self.db)

        # Build suggestions map if provided (to avoid re-running AI)
        suggestions_map = {}
        if suggestions:
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"[RECATEGORIZE] Received {len(suggestions)} suggestions")
            for sugg in suggestions:
                suggestions_map[sugg['item_id']] = {
                    'category': sugg['suggested_category'],
                    'subcategory': sugg['suggested_subcategory'],
                    'confidence': sugg.get('confidence', 0.0)
                }
            logger.info(f"[RECATEGORIZE] Built suggestions_map with {len(suggestions_map)} entries")
            logger.info(f"[RECATEGORIZE] Processing {len(items)} items")
            logger.info(f"[RECATEGORIZE] Item IDs: {[item.id for item in items]}")
            logger.info(f"[RECATEGORIZE] Suggestions map keys: {list(suggestions_map.keys())}")

        # Recategorize items
        success_count = 0
        failed_items = []

        for item in items:
            try:
                # Use preview suggestion if available, otherwise call AI
                if item.id in suggestions_map:
                    # Use pre-computed suggestion from preview
                    sugg = suggestions_map[item.id]
                    suggested_category = sugg['category']
                    suggested_subcategory = sugg['subcategory']
                    confidence = sugg['confidence']
                else:
                    # Fallback to AI call (for backward compatibility or missing suggestions)
                    result = ai_service.categorize_item(
                        title=item.title,
                        attributes=""
                    )

                    if not result.success:
                        failed_items.append(FailedItem(
                            item_id=item.id,
                            error=result.error or "AI categorization failed"
                        ))
                        continue

                    suggested_category = result.category
                    suggested_subcategory = result.subcategory
                    confidence = result.confidence

                # Get or create category
                category, was_created = cat_service.get_or_create_subcategory(
                    parent_category_name=suggested_category,
                    subcategory_name=suggested_subcategory
                )

                # Update item
                old_category_id = item.category_id
                item.category_id = category.id
                item.ai_category = suggested_category
                item.ai_subcategory = suggested_subcategory
                item.ai_confidence = confidence

                # Create transaction record
                transaction = Transaction(
                    item_id=item.id,
                    transaction_type='adjust',
                    quantity_change=0,
                    quantity_before=item.quantity_available,
                    quantity_after=item.quantity_available,
                    reason='AI re-categorization',
                    notes=f'Re-categorized to {suggested_category} > {suggested_subcategory} (bulk operation #{bulk_op.id})',
                    reference_id=bulk_op.id,
                    reference_type='bulk_operation'
                )
                self.db.add(transaction)

                success_count += 1

            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # Commit
        self.db.commit()

        # Return result
        message = f"Re-categorized {success_count} of {len(items)} items"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # BULK OPERATION: DELETE
    # =========================================================================

    def delete_items(self, item_ids: List[int]) -> BulkOperationResult:
        """
        Soft-delete multiple items with undo support

        Args:
            item_ids: List of item IDs to delete

        Returns:
            BulkOperationResult with success/failed counts and bulk_operation_id for undo
        """
        # 1. Validate all items exist (will only get non-deleted items)
        items = self._validate_items(item_ids)

        # 2. Capture previous state
        previous_state = [
            {
                "item_id": item.id,
                "deleted_at": None  # All items are currently not deleted
            }
            for item in items
        ]

        # 3. Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="delete",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={}
        )
        self.db.add(bulk_op)
        self.db.flush()

        # 4. Soft-delete items
        success_count = 0
        failed_items = []

        for item in items:
            try:
                item.deleted_at = datetime.utcnow()
                success_count += 1
            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # 5. Commit
        self.db.commit()

        # 6. Return result
        message = f"Deleted {success_count} items"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # BULK OPERATION: CHANGE INVENTORY
    # =========================================================================

    def change_inventory(
        self,
        item_ids: List[int],
        inventory_id: int
    ) -> BulkOperationResult:
        """
        Move multiple items to a different inventory with undo support

        Args:
            item_ids: List of item IDs to move
            inventory_id: Destination inventory ID

        Returns:
            BulkOperationResult with success/failed counts and bulk_operation_id for undo
        """
        # 1. Validate all items exist
        items = self._validate_items(item_ids)

        # 2. Capture previous state for undo
        previous_state = [
            {
                "item_id": item.id,
                "inventory_id": item.inventory_id
            }
            for item in items
        ]

        # 3. Create BulkOperation record
        bulk_op = BulkOperation(
            operation_type="change_inventory",
            item_count=len(items),
            previous_state=previous_state,
            operation_params={"inventory_id": inventory_id}
        )
        self.db.add(bulk_op)
        self.db.flush()  # Get bulk_op.id

        # 4. Update items and create audit trail transactions
        success_count = 0
        failed_items = []

        for item in items:
            try:
                # Capture old value for transaction
                old_inventory_id = item.inventory_id

                # Update item
                item.inventory_id = inventory_id

                # Create transaction for audit trail
                transaction = Transaction(
                    item_id=item.id,
                    transaction_type='adjust',
                    quantity_change=0,  # No stock change, just inventory transfer
                    quantity_before=item.quantity_available,
                    quantity_after=item.quantity_available,
                    reason='Bulk inventory change',
                    notes=f"Bulk operation #{bulk_op.id}: Moved from inventory {old_inventory_id} to {inventory_id}"
                )
                self.db.add(transaction)

                success_count += 1
            except Exception as e:
                failed_items.append(FailedItem(item_id=item.id, error=str(e)))

        # 5. Commit
        self.db.commit()

        # 6. Return result
        message = f"Moved {success_count} items to inventory"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # UNDO OPERATION
    # =========================================================================

    def undo_operation(self, bulk_operation_id: int) -> BulkOperationResult:
        """
        Undo a bulk operation by restoring previous state

        Args:
            bulk_operation_id: ID of bulk operation to undo

        Returns:
            BulkOperationResult with undo success/failed counts

        Raises:
            ValueError: If bulk operation not found or already undone
        """
        # 1. Get bulk operation
        bulk_op = self.db.query(BulkOperation).filter(
            BulkOperation.id == bulk_operation_id,
            BulkOperation.is_undone == False
        ).first()

        if not bulk_op:
            raise ValueError("Bulk operation not found or already undone")

        # 2. Restore previous state for each item
        success_count = 0
        failed_items = []

        for prev_state in bulk_op.previous_state:
            try:
                item = self.db.query(Item).filter(Item.id == prev_state["item_id"]).first()

                if not item:
                    failed_items.append(FailedItem(
                        item_id=prev_state["item_id"],
                        error="Item not found"
                    ))
                    continue

                # Restore fields based on operation type
                if bulk_op.operation_type == "move_location":
                    item.location_id = prev_state["location_id"]
                    item.storage_container = prev_state.get("storage_container")

                elif bulk_op.operation_type == "add_tags" or bulk_op.operation_type == "remove_tags":
                    # Restore exact tag relationships
                    tag_ids = prev_state["tag_ids"]
                    item.tags = [self.db.query(Tag).get(tid) for tid in tag_ids if self.db.query(Tag).get(tid)]

                elif bulk_op.operation_type == "update_category":
                    item.category_id = prev_state["category_id"]
                    item.ai_category = prev_state.get("ai_category")
                    item.ai_subcategory = prev_state.get("ai_subcategory")

                elif bulk_op.operation_type == "change_inventory":
                    item.inventory_id = prev_state["inventory_id"]

                elif bulk_op.operation_type == "delete":
                    item.deleted_at = prev_state["deleted_at"]

                success_count += 1

            except Exception as e:
                failed_items.append(FailedItem(
                    item_id=prev_state["item_id"],
                    error=str(e)
                ))

        # 3. Mark bulk operation as undone
        bulk_op.is_undone = True
        bulk_op.undone_at = datetime.utcnow()

        # 4. Commit
        self.db.commit()

        # 5. Return result
        message = f"Undid {bulk_op.operation_type} operation for {success_count} items"
        if failed_items:
            message += f", {len(failed_items)} failed"

        return BulkOperationResult(
            bulk_operation_id=bulk_op.id,
            success_count=success_count,
            failed_count=len(failed_items),
            failed_items=failed_items,
            message=message
        )

    # =========================================================================
    # HISTORY
    # =========================================================================

    def get_recent_operations(self, limit: int = 10) -> List[BulkOperationSummary]:
        """
        Get recent bulk operations for undo UI

        Args:
            limit: Maximum number of operations to return (default 10)

        Returns:
            List of BulkOperationSummary objects
        """
        operations = self.db.query(BulkOperation).order_by(
            BulkOperation.created_at.desc()
        ).limit(limit).all()

        return [
            BulkOperationSummary(
                id=op.id,
                operation_type=op.operation_type,
                item_count=op.item_count,
                created_at=op.created_at,
                is_undone=op.is_undone,
                can_undo=not op.is_undone,  # Can undo if not already undone
                operation_params=op.operation_params
            )
            for op in operations
        ]
