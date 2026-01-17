from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any
from datetime import datetime

from ..models.item import Item
from ..models.transaction import Transaction


class StockService:
    """Service for managing stock operations with transaction-first approach.

    All stock operations create transaction records FIRST, then update item quantities.
    Transactions are the source of truth for all inventory changes.
    """

    def __init__(self, db: Session):
        self.db = db

    def _create_transaction(
        self,
        item: Item,
        transaction_type: str,
        quantity_change: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None,
        location_from_id: Optional[int] = None,
        location_to_id: Optional[int] = None,
        reference_id: Optional[int] = None,
        reference_type: Optional[str] = None
    ) -> Transaction:
        """Create transaction record before updating item quantities.

        This ensures complete audit trail for all inventory changes.
        """
        transaction = Transaction(
            item_id=item.id,
            transaction_type=transaction_type,
            quantity_change=quantity_change,
            quantity_before=item.quantity_available,
            quantity_after=item.quantity_available + quantity_change,
            reason=reason,
            notes=notes,
            location_from_id=location_from_id,
            location_to_id=location_to_id,
            reference_id=reference_id,
            reference_type=reference_type,
            created_at=datetime.now()
        )
        self.db.add(transaction)
        return transaction

    def validate_operation(
        self,
        item: Item,
        operation: str,
        quantity: int
    ) -> Dict[str, Any]:
        """Return warnings/errors for operation validation.

        All operations are allowed, but warnings are provided to user.
        """
        warnings = []

        # Check for negative stock
        if operation == 'remove' and item.quantity_available - quantity < 0:
            warnings.append({
                'type': 'negative_stock',
                'message': f'This will result in negative stock ({item.quantity_available - quantity})',
                'severity': 'warning'
            })

        # Check for large change
        if quantity > 50:
            warnings.append({
                'type': 'large_change',
                'message': f'Large quantity change ({quantity} units)',
                'severity': 'warning'
            })

        # Check for low stock threshold
        if operation == 'remove' and item.low_stock_threshold:
            if item.quantity_available - quantity < item.low_stock_threshold:
                warnings.append({
                    'type': 'low_stock',
                    'message': f'This will bring stock below threshold ({item.low_stock_threshold})',
                    'severity': 'warning'
                })

        return {
            'valid': True,  # Always valid per user requirements
            'warnings': warnings
        }

    def add_stock(
        self,
        item_id: int,
        quantity: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Item:
        """Add stock to item (purchase, restock).

        Increases both quantity_available and quantity_total.
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        # Create transaction first
        self._create_transaction(
            item=item,
            transaction_type='add',
            quantity_change=quantity,
            reason=reason or 'Stock added',
            notes=notes
        )

        # Update item quantities
        item.quantity_available += quantity
        item.quantity_total += quantity

        self.db.commit()
        self.db.refresh(item)
        return item

    def remove_stock(
        self,
        item_id: int,
        quantity: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Item:
        """Remove stock from item (usage, consumption).

        Decreases quantity_available and increases quantity_used.
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        # Create transaction first (negative quantity change)
        self._create_transaction(
            item=item,
            transaction_type='remove',
            quantity_change=-quantity,
            reason=reason or 'Stock removed',
            notes=notes
        )

        # Update item quantities
        item.quantity_available -= quantity
        item.quantity_used += quantity

        self.db.commit()
        self.db.refresh(item)
        return item

    def adjust_stock(
        self,
        item_id: int,
        quantity_change: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Item:
        """Adjust stock (correction, count adjustment).

        Can be positive or negative. Adjusts both quantity_available and quantity_total.
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        # Create transaction first
        self._create_transaction(
            item=item,
            transaction_type='adjust',
            quantity_change=quantity_change,
            reason=reason or 'Stock adjustment',
            notes=notes
        )

        # Update item quantities
        item.quantity_available += quantity_change
        item.quantity_total += quantity_change

        self.db.commit()
        self.db.refresh(item)
        return item

    def reserve_stock(
        self,
        item_id: int,
        quantity: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None,
        project_id: Optional[int] = None
    ) -> Item:
        """Reserve stock for a project.

        Moves quantity from available to reserved (no change to total).
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        # Create transaction first - log the decrease in available stock
        reserve_notes = f"Reserved {quantity} units"
        if notes:
            reserve_notes += f" | {notes}"

        self._create_transaction(
            item=item,
            transaction_type='reserve',
            quantity_change=-quantity,  # Available decreases
            reason=reason or 'Stock reserved',
            notes=reserve_notes,
            reference_id=project_id,
            reference_type='project' if project_id else None
        )

        # Move from available to reserved
        item.quantity_available -= quantity
        item.quantity_reserved += quantity

        self.db.commit()
        self.db.refresh(item)
        return item

    def release_stock(
        self,
        item_id: int,
        quantity: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Item:
        """Release reserved stock back to available.

        Moves quantity from reserved to available (no change to total).
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        # Create transaction first - log the increase in available stock
        release_notes = f"Released {quantity} units"
        if notes:
            release_notes += f" | {notes}"

        self._create_transaction(
            item=item,
            transaction_type='release',
            quantity_change=+quantity,  # Available increases
            reason=reason or 'Reservation released',
            notes=release_notes
        )

        # Move from reserved to available
        item.quantity_reserved -= quantity
        item.quantity_available += quantity

        self.db.commit()
        self.db.refresh(item)
        return item

    def transfer_stock(
        self,
        item_id: int,
        to_location_id: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Item:
        """Transfer item to different location.

        Updates location_id and creates transaction record.
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        from_location_id = item.location_id

        # Create transaction first
        self._create_transaction(
            item=item,
            transaction_type='transfer',
            quantity_change=0,
            reason=reason or 'Location transfer',
            notes=notes,
            location_from_id=from_location_id,
            location_to_id=to_location_id
        )

        # Update location
        item.location_id = to_location_id

        self.db.commit()
        self.db.refresh(item)
        return item

    def move_to_inventory(
        self,
        item_id: int,
        to_inventory_id: int,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Item:
        """Move item to different inventory.

        Updates inventory_id and creates transaction record.
        """
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise ValueError(f"Item {item_id} not found")

        from_inventory_id = item.inventory_id

        # Create transaction first
        move_notes = f"Moved from inventory {from_inventory_id} to {to_inventory_id}"
        if notes:
            move_notes += f" | {notes}"

        self._create_transaction(
            item=item,
            transaction_type='adjust',
            quantity_change=0,
            reason=reason or 'Inventory transfer',
            notes=move_notes
        )

        # Update inventory
        item.inventory_id = to_inventory_id

        self.db.commit()
        self.db.refresh(item)
        return item

    def get_transaction_history(
        self,
        item_id: int,
        limit: int = 50,
        offset: int = 0
    ) -> List[Transaction]:
        """Get transaction history for item.

        Returns most recent transactions first.
        """
        return self.db.query(Transaction)\
            .filter(Transaction.item_id == item_id)\
            .order_by(Transaction.created_at.desc())\
            .limit(limit)\
            .offset(offset)\
            .all()
