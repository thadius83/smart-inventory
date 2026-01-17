"""
Inventory model - Root-level inventory systems (Electronics, Tools, etc.)
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Inventory(Base):
    __tablename__ = "inventories"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    description = Column(Text)
    icon = Column(String(50))
    color = Column(String(7))  # Hex color
    is_default = Column(Boolean, default=False)
    ai_keywords = Column(JSON)  # Keywords for AI inventory detection
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    items = relationship("Item", back_populates="inventory")
    categories = relationship("Category", back_populates="inventory")

    def __repr__(self):
        return f"<Inventory(id={self.id}, name='{self.name}')>"
