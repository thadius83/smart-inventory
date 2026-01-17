"""
SystemSetting model - Feature flags and system configuration
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean
from sqlalchemy.sql import func
from ..database import Base


class SystemSetting(Base):
    __tablename__ = "system_settings"

    # Primary key
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)

    # Setting key (unique identifier)
    key = Column(String(100), nullable=False, unique=True, index=True)

    # Setting value (stored as text, converted based on value_type)
    # If is_sensitive=True, this is encrypted
    value = Column(Text, nullable=True)

    # Type of value (for proper conversion)
    value_type = Column(String(20), default='string', nullable=False)  # string, boolean, integer, json

    # Whether this setting contains sensitive data (API keys, passwords)
    # Sensitive values are encrypted in the database
    is_sensitive = Column(Boolean, default=False, nullable=False)

    # Categorization for organization
    category = Column(String(50), nullable=True, index=True)

    # Human-readable description
    description = Column(Text, nullable=True)

    # Audit timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self):
        return f"<SystemSetting(key='{self.key}', sensitive={self.is_sensitive}, type='{self.value_type}')>"
