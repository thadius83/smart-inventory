"""
Bulk Operation Model for tracking batch operations with undo support
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON
from datetime import datetime
from ..database import Base


class BulkOperation(Base):
    """
    Tracks bulk operations performed on multiple items with undo capability

    Stores previous state as JSON to enable full undo functionality.
    Keeps last 10 operations per user (configurable).
    """
    __tablename__ = "bulk_operations"

    id = Column(Integer, primary_key=True, index=True)

    # Operation details
    operation_type = Column(String, nullable=False, index=True)
    # Types: 'move_location', 'add_tags', 'remove_tags', 'update_category', 'delete'

    user = Column(String, nullable=True)  # For future multi-user support
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Operation metadata
    item_count = Column(Integer, nullable=False)

    # Previous state for undo (JSON array)
    # Format depends on operation_type:
    # - move_location: [{item_id, location_id, storage_container}, ...]
    # - add_tags/remove_tags: [{item_id, tag_ids: [1,2,3]}, ...]
    # - update_category: [{item_id, category_id, ai_category, ai_subcategory}, ...]
    # - delete: [{item_id, deleted_at}, ...]
    previous_state = Column(JSON, nullable=False)

    # Operation parameters (JSON object)
    # What was requested: {location_id: 10, storage_container: "B7"}
    operation_params = Column(JSON, nullable=False)

    # Undo status
    is_undone = Column(Boolean, default=False, nullable=False, index=True)
    undone_at = Column(DateTime, nullable=True)

    # For stock operations: link to transactions via reference_id
    transaction_reference_id = Column(String, nullable=True, index=True)

    def __repr__(self):
        return f"<BulkOperation(id={self.id}, type={self.operation_type}, items={self.item_count}, undone={self.is_undone})>"
