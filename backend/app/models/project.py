"""
Project model for tracking projects and their BOMs
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, DECIMAL, func
from sqlalchemy.orm import relationship
from ..database import Base


class Project(Base):
    """Project model - represents a project with its BOM"""
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    status = Column(String(20), default='planning', nullable=False, index=True)
    quantity = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    estimated_cost = Column(DECIMAL(10, 2), nullable=True)
    actual_cost = Column(DECIMAL(10, 2), nullable=True)
    notes = Column(Text, nullable=True)
    tags_text = Column(Text, nullable=True)

    # Relationships
    bom_items = relationship("BOMItem", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Project {self.id}: {self.name} ({self.status})>"
