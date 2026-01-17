"""
Item model - Core inventory items with comprehensive tracking
"""
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base
from .tag import item_tags  # Import junction table for many-to-many tags


class Item(Base):
    __tablename__ = "items"

    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)

    # Identification
    title = Column(String(500), nullable=False, index=True)
    sku = Column(String(255), unique=True, nullable=True, index=True)
    barcode = Column(String(255))
    product_url = Column(Text)

    # Categorization
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    ai_category = Column(String(255))
    ai_subcategory = Column(String(255))
    ai_confidence = Column(String(10))

    # Inventory quantities
    quantity_total = Column(Integer, default=0)
    quantity_available = Column(Integer, default=0, index=True)
    quantity_used = Column(Integer, default=0)  # Cumulative
    quantity_reserved = Column(Integer, default=0)
    low_stock_threshold = Column(Integer)

    # Location
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True)
    location_notes = Column(Text)
    storage_container = Column(String(100), nullable=True, index=True)  # Box/bin/drawer identifier

    # Inventory (root system)
    inventory_id = Column(Integer, ForeignKey("inventories.id", ondelete="SET NULL"), nullable=True, index=True)

    # Specifications (flexible JSON)
    specifications = Column(JSON)
    dimensions_length = Column(Float)  # mm
    dimensions_width = Column(Float)  # mm
    dimensions_height = Column(Float)  # mm
    weight = Column(Float)  # grams
    datasheet_url = Column(Text)

    # Usage & Notes
    usage_notes = Column(Text)
    comments = Column(Text)
    condition = Column(String(50), default="new", index=True)  # new, used, faulty, disposed, lost

    # Cost & Source
    cost_per_unit = Column(Float)
    currency = Column(String(3), default="AUD")
    last_purchase_price = Column(Float)

    # Media
    images = Column(JSON)  # Array of image objects

    # Tags for search and filtering
    tags_text = Column(Text, nullable=True, index=True)  # DEPRECATED: Legacy comma-separated storage ("smd,connector,5v")

    # Timestamps
    date_added = Column(DateTime, server_default=func.now())
    last_used_date = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime, nullable=True, default=None, index=True)  # Soft delete

    # Relationships
    category = relationship("Category", back_populates="items")
    location = relationship("Location", back_populates="items")
    inventory = relationship("Inventory", back_populates="items")
    transactions = relationship("Transaction", back_populates="item", cascade="all, delete-orphan")
    order_items = relationship("OrderItem", back_populates="item", cascade="all, delete-orphan")
    tags = relationship("Tag", secondary=item_tags, back_populates="items")

    def __repr__(self):
        return f"<Item(id={self.id}, title='{self.title[:50]}', qty={self.quantity_available})>"
