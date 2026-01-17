"""ImportJob model for tracking bulk import operations"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text
from datetime import datetime
from ..database import Base


class ImportJob(Base):
    __tablename__ = "import_jobs"

    # Primary identifiers
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(50), unique=True, index=True, nullable=False)  # UUID

    # Metadata
    source = Column(String(50), nullable=False)  # "aliexpress", "amazon", etc.
    filename = Column(String(255), nullable=False)
    total_items = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    # Status tracking
    status = Column(String(20), default="pending", nullable=False)
    # Status values: "pending", "processing", "preview_ready", "completed", "failed"

    current_stage = Column(String(50), nullable=True)
    # Stage values: "categorization", "parsing", "importing"

    items_processed = Column(Integer, default=0)
    progress_percentage = Column(Float, default=0.0)

    # Result tracking
    items_imported = Column(Integer, default=0)
    items_skipped = Column(Integer, default=0)
    items_failed = Column(Integer, default=0)

    # Error handling
    error = Column(Text, nullable=True)

    # File paths (relative to data directory)
    checkpoint_file = Column(String(500), nullable=True)
    preview_file = Column(String(500), nullable=True)

    # Configuration flags
    force_reprocess = Column(Boolean, default=False)  # Override existing items
    system_locked = Column(Boolean, default=False)    # Write-lock enabled during processing
    inventory_id = Column(Integer, default=1)         # Target inventory for import
