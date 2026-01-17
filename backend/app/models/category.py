"""
Category model - Hierarchical product categories
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    description = Column(Text)
    icon = Column(String(50))
    color = Column(String(7))  # Hex color
    item_count = Column(Integer, default=0)  # Denormalized
    ai_keywords = Column(JSON)  # Keywords for AI categorization
    inventory_id = Column(Integer, ForeignKey("inventories.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    parent = relationship("Category", remote_side=[id], backref="children")
    items = relationship("Item", back_populates="category")
    inventory = relationship("Inventory", back_populates="categories")

    def __repr__(self):
        return f"<Category(id={self.id}, name='{self.name}')>"
