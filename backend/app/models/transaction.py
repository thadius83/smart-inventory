"""
Transaction model - Complete audit trail of all stock changes
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    item_id = Column(Integer, ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)

    # Transaction details
    transaction_type = Column(String(50), nullable=False, index=True)  # add, remove, adjust, reserve, release, transfer, dispose
    quantity_change = Column(Integer, nullable=False)  # Positive or negative
    quantity_before = Column(Integer, nullable=False)
    quantity_after = Column(Integer, nullable=False)

    # Context
    reason = Column(String(255))  # Why the change happened
    notes = Column(Text)
    reference_id = Column(Integer)  # Link to order_id or project_id
    reference_type = Column(String(50))  # order, project, manual

    # For transfers
    location_from_id = Column(Integer, ForeignKey("locations.id", ondelete="SET NULL"))
    location_to_id = Column(Integer, ForeignKey("locations.id", ondelete="SET NULL"))

    # Tracking
    user = Column(String(255))  # For future multi-user support
    created_at = Column(DateTime, server_default=func.now(), index=True)

    # Relationships
    item = relationship("Item", back_populates="transactions")
    location_from = relationship("Location", foreign_keys=[location_from_id])
    location_to = relationship("Location", foreign_keys=[location_to_id])

    def __repr__(self):
        return f"<Transaction(id={self.id}, item_id={self.item_id}, type='{self.transaction_type}', change={self.quantity_change})>"
