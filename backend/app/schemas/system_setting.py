"""
Pydantic schemas for SystemSetting API
"""
from pydantic import BaseModel, ConfigDict, field_validator
from typing import Optional
from datetime import datetime


class SystemSettingBase(BaseModel):
    """Base system setting fields"""
    key: str
    value: Optional[str] = None
    value_type: str = 'string'  # string, boolean, integer, json
    is_sensitive: bool = False
    category: Optional[str] = None
    description: Optional[str] = None

    @field_validator('value_type')
    @classmethod
    def validate_value_type(cls, v):
        """Validate value_type is one of the allowed types"""
        allowed_types = ['string', 'boolean', 'integer', 'float', 'json']
        if v not in allowed_types:
            raise ValueError(f'value_type must be one of: {", ".join(allowed_types)}')
        return v


class SystemSettingCreate(SystemSettingBase):
    """Schema for creating settings"""
    pass


class SystemSettingUpdate(BaseModel):
    """Schema for updating settings - all fields optional except key"""
    value: Optional[str] = None
    value_type: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None

    @field_validator('value_type')
    @classmethod
    def validate_value_type(cls, v):
        """Validate value_type is one of the allowed types"""
        if v is not None:
            allowed_types = ['string', 'boolean', 'integer', 'float', 'json']
            if v not in allowed_types:
                raise ValueError(f'value_type must be one of: {", ".join(allowed_types)}')
        return v


class SystemSettingResponse(SystemSettingBase):
    """Schema for returning settings"""
    id: int
    created_at: datetime
    updated_at: datetime
    source: Optional[str] = None  # 'database', 'environment', 'default'

    model_config = ConfigDict(from_attributes=True)


class ModuleStatusResponse(BaseModel):
    """Schema for module enabled/disabled status"""
    module_name: str
    enabled: bool
    description: Optional[str] = None


class SettingsGroupResponse(BaseModel):
    """Schema for grouped settings by category"""
    category: str
    settings: list[SystemSettingResponse]
