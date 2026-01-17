"""
Location model - Physical storage locations (hierarchical)
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("locations.id"), nullable=True)
    description = Column(Text)
    capacity = Column(Integer)  # Max items (optional)
    current_count = Column(Integer, default=0)  # Denormalized
    location_type = Column(String(50))  # room, shelf, bin, drawer, box
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    parent = relationship("Location", remote_side=[id], backref="children")
    items = relationship("Item", back_populates="location")

    def __repr__(self):
        return f"<Location(id={self.id}, name='{self.name}', type='{self.location_type}')>"
