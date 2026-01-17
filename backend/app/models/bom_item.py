"""
BOM Item model for Bill of Materials tracking
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, DECIMAL, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship
from ..database import Base


class BOMItem(Base):
    """BOM Item model - represents a part/item needed for a project"""
    __tablename__ = "bom_items"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    item_id = Column(Integer, ForeignKey('items.id', ondelete='SET NULL'), nullable=True, index=True)
    item_title = Column(String(500), nullable=True)
    quantity_needed = Column(Integer, nullable=False)
    quantity_allocated = Column(Integer, default=0, nullable=False)
    quantity_used = Column(Integer, default=0, nullable=False)
    estimated_cost_per_unit = Column(DECIMAL(10, 2), nullable=True)
    notes = Column(Text, nullable=True)
    is_optional = Column(Boolean, default=False, nullable=False)
    category = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="bom_items")
    item = relationship("Item")

    def __repr__(self):
        item_ref = self.item_title or f"Item#{self.item_id}"
        return f"<BOMItem {self.id}: {item_ref} x{self.quantity_needed} for Project#{self.project_id}>"
