"""
Order models - Purchase orders and order-item relationships
"""
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    order_number = Column(String(255), index=True)  # Supplier's order number
    source = Column(String(50), nullable=False, index=True)  # aliexpress, mouser, digikey, amazon, email, pdf, manual
    supplier = Column(String(255), index=True)  # Store/supplier name
    order_date = Column(DateTime, index=True)
    delivery_date = Column(DateTime)
    total_cost = Column(Float)
    currency = Column(String(3), default="AUD")
    shipping_cost = Column(Float)
    tax = Column(Float)
    status = Column(String(50), default="delivered")  # ordered, shipped, delivered, completed
    tracking_number = Column(String(255))
    notes = Column(Text)
    raw_data = Column(JSON)  # Original parsed data
    source_file_path = Column(String(500))  # Relative path to uploaded PDF
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    order_items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Order(id={self.id}, number='{self.order_number}', source='{self.source}')>"


class OrderItem(Base):
    """Junction table linking orders to items"""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    item_id = Column(Integer, ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_ordered = Column(Integer, nullable=False)
    quantity_received = Column(Integer)  # May differ from ordered
    price_per_unit = Column(Float)
    line_total = Column(Float)
    product_attributes = Column(Text)  # Color, size, variant info
    notes = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    order = relationship("Order", back_populates="order_items")
    item = relationship("Item", back_populates="order_items")

    def __repr__(self):
        return f"<OrderItem(order_id={self.order_id}, item_id={self.item_id}, qty={self.quantity_ordered})>"
