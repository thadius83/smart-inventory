"""
Settings API endpoints
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict
from ..database import get_db
from ..models.system_setting import SystemSetting
from ..schemas.system_setting import (
    SystemSettingCreate,
    SystemSettingUpdate,
    SystemSettingResponse,
    ModuleStatusResponse,
    SettingsGroupResponse
)
from ..services.settings_service import SettingsService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/settings", tags=["settings"])


def _enrich_with_source(setting: SystemSetting, db: Session) -> SystemSettingResponse:
    """Add source tracking and decrypt sensitive values"""
    service = SettingsService(db)
    decrypted_value, source = service.get_with_source(setting.key)

    # Create response with source field and decrypted value
    response = SystemSettingResponse.model_validate(setting)
    response.source = source
    # Use decrypted value for sensitive settings
    if setting.is_sensitive and decrypted_value is not None:
        response.value = str(decrypted_value)
    return response


@router.get("/", response_model=List[SystemSettingResponse])
def list_settings(
    category: str | None = None,
    db: Session = Depends(get_db)
):
    """
    List all settings, optionally filtered by category

    Includes source tracking (database/environment/default) for each setting

    Args:
        category: Filter by category (e.g., 'modules', 'ui')
        db: Database session

    Returns:
        List of settings with source information
    """
    logger.debug(f"Listing settings (category={category})")
    query = db.query(SystemSetting)

    if category:
        query = query.filter(SystemSetting.category == category)

    settings = query.all()
    logger.info(f"Found {len(settings)} settings")

    # Enrich each setting with source tracking
    return [_enrich_with_source(s, db) for s in settings]


@router.get("/by-category", response_model=List[SettingsGroupResponse])
def get_settings_grouped(db: Session = Depends(get_db)):
    """
    Get all settings grouped by category with source tracking

    Returns:
        List of category groups with their settings
    """
    logger.debug("Getting settings grouped by category")
    all_settings = db.query(SystemSetting).all()

    # Group by category
    groups: Dict[str, List[SystemSettingResponse]] = {}
    for setting in all_settings:
        cat = setting.category or 'uncategorized'
        if cat not in groups:
            groups[cat] = []
        # Enrich with source tracking
        enriched = _enrich_with_source(setting, db)
        groups[cat].append(enriched)

    result = [
        SettingsGroupResponse(category=cat, settings=settings)
        for cat, settings in groups.items()
    ]

    logger.info(f"Grouped {len(all_settings)} settings into {len(result)} categories")
    return result


@router.get("/{key}", response_model=SystemSettingResponse)
def get_setting(key: str, db: Session = Depends(get_db)):
    """
    Get a specific setting by key

    Includes source tracking to show where the value comes from

    Args:
        key: Setting key (e.g., 'module.projects.enabled')

    Returns:
        Setting details with source information
    """
    logger.debug(f"Getting setting: {key}")
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not setting:
        logger.warning(f"Setting not found: {key}")
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")
    return _enrich_with_source(setting, db)


@router.post("/", response_model=SystemSettingResponse)
def create_setting(
    setting_data: SystemSettingCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new setting

    Args:
        setting_data: Setting data

    Returns:
        Created setting
    """
    logger.info(f"Creating setting: {setting_data.key}")

    # Check if setting already exists
    existing = db.query(SystemSetting).filter(SystemSetting.key == setting_data.key).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Setting '{setting_data.key}' already exists")

    # Use service to create (handles caching)
    settings = SettingsService(db)
    setting = settings.set(
        key=setting_data.key,
        value=setting_data.value,
        value_type=setting_data.value_type,
        category=setting_data.category,
        description=setting_data.description
    )

    return _enrich_with_source(setting, db)


@router.put("/{key}", response_model=SystemSettingResponse)
def update_setting(
    key: str,
    setting_data: SystemSettingUpdate,
    db: Session = Depends(get_db)
):
    """
    Update an existing setting

    Args:
        key: Setting key
        setting_data: Updated data

    Returns:
        Updated setting
    """
    logger.info(f"Updating setting: {key}")

    # Check if setting exists
    existing = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not existing:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")

    # Update only provided fields
    if setting_data.value is not None:
        value = setting_data.value
        value_type = setting_data.value_type or existing.value_type
        category = setting_data.category or existing.category
        description = setting_data.description or existing.description
        is_sensitive = existing.is_sensitive  # Preserve existing is_sensitive flag

        settings = SettingsService(db)
        setting = settings.set(
            key=key,
            value=value,
            value_type=value_type,
            category=category,
            description=description,
            is_sensitive=is_sensitive
        )
        return _enrich_with_source(setting, db)

    return _enrich_with_source(existing, db)


@router.delete("/{key}")
def delete_setting(
    key: str,
    db: Session = Depends(get_db)
):
    """
    Delete a setting

    Args:
        key: Setting key

    Returns:
        Success message
    """
    logger.info(f"Deleting setting: {key}")

    settings = SettingsService(db)
    if not settings.delete(key):
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")

    return {"success": True, "message": f"Setting '{key}' deleted"}


# Module-specific endpoints
@router.get("/modules/status", response_model=List[ModuleStatusResponse])
def get_modules_status(
    db: Session = Depends(get_db)
):
    """
    Get status of all modules

    Returns:
        List of modules with their enabled status
    """
    logger.debug("Getting all modules status")
    settings = SettingsService(db)
    modules_dict = settings.get_all_modules()

    # Get descriptions from database
    module_settings = db.query(SystemSetting).filter(
        SystemSetting.category == 'modules',
        SystemSetting.key.like('module.%.enabled')
    ).all()

    descriptions = {s.key: s.description for s in module_settings}

    result = [
        ModuleStatusResponse(
            module_name=name,
            enabled=enabled,
            description=descriptions.get(f'module.{name}.enabled')
        )
        for name, enabled in modules_dict.items()
    ]

    logger.info(f"Found {len(result)} modules")
    return result


@router.post("/modules/{module_name}/enable", response_model=SystemSettingResponse)
def enable_module(
    module_name: str,
    db: Session = Depends(get_db)
):
    """
    Enable a module

    Args:
        module_name: Module name (e.g., 'projects', 'agents')

    Returns:
        Updated setting
    """
    logger.info(f"Enabling module: {module_name}")
    settings = SettingsService(db)
    setting = settings.enable_module(module_name)
    return setting


@router.post("/modules/{module_name}/disable", response_model=SystemSettingResponse)
def disable_module(
    module_name: str,
    db: Session = Depends(get_db)
):
    """
    Disable a module

    Args:
        module_name: Module name (e.g., 'projects', 'agents')

    Returns:
        Updated setting
    """
    logger.info(f"Disabling module: {module_name}")
    settings = SettingsService(db)
    setting = settings.disable_module(module_name)
    return setting


@router.get("/modules/{module_name}/status", response_model=ModuleStatusResponse)
def get_module_status(
    module_name: str,
    db: Session = Depends(get_db)
):
    """
    Get status of a specific module

    Args:
        module_name: Module name (e.g., 'projects', 'agents')

    Returns:
        Module status
    """
    logger.debug(f"Getting module status: {module_name}")
    settings = SettingsService(db)
    enabled = settings.is_module_enabled(module_name)

    # Get description
    key = f'module.{module_name}.enabled'
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()

    return ModuleStatusResponse(
        module_name=module_name,
        enabled=enabled,
        description=setting.description if setting else None
    )


@router.post("/seed-from-env")
def seed_from_env(db: Session = Depends(get_db)):
    """
    Seed database with settings from .env file

    Copies common .env variables into database so they can be managed via UI.
    Bootstrap settings (DATABASE_URL, SETTINGS_ENCRYPTION_KEY) are excluded.

    Returns:
        Summary of seeded settings
    """
    import os

    logger.info("Seeding settings from .env")
    settings_service = SettingsService(db)

    # Define settings to import from .env
    # Format: (env_key, category, description, is_sensitive, value_type, default_value)
    env_mappings = [
        # AI Provider
        ('OPENAI_PROVIDER', 'ai', 'AI provider (azure, openai, ollama)', False, 'string', 'azure'),

        # Azure OpenAI
        ('AZURE_OPENAI_ENDPOINT', 'ai', 'Azure OpenAI endpoint URL', False, 'string', ''),
        ('AZURE_OPENAI_API_KEY', 'ai', 'Azure OpenAI API key', True, 'string', ''),
        ('AZURE_OPENAI_DEPLOYMENT', 'ai', 'Azure OpenAI deployment name', False, 'string', ''),
        ('AZURE_OPENAI_API_VERSION', 'ai', 'Azure OpenAI API version', False, 'string', '2024-12-01-preview'),

        # Standard OpenAI
        ('OPENAI_API_KEY', 'ai', 'OpenAI API key', True, 'string', ''),
        ('OPENAI_MODEL', 'ai', 'OpenAI model name', False, 'string', 'gpt-4o-mini'),

        # Ollama
        ('OLLAMA_BASE_URL', 'ai', 'Ollama base URL', False, 'string', 'http://localhost:11434/v1'),
        ('OLLAMA_MODEL', 'ai', 'Ollama model name', False, 'string', 'llama3:8b'),

        # AI Configuration
        ('AI_MAX_RETRIES', 'ai', 'Max AI request retries', False, 'integer', '3'),
        ('AI_RETRY_DELAY', 'ai', 'Delay between retries (seconds)', False, 'integer', '2'),
        ('AI_BATCH_SIZE', 'ai', 'Batch size for AI requests', False, 'integer', '10'),
        ('AI_REQUEST_TIMEOUT', 'ai', 'AI request timeout (seconds)', False, 'integer', '30'),
        ('AI_MAX_TOKENS_CATEGORIZATION', 'ai', 'Max tokens for categorization', False, 'integer', '500'),
        ('AI_MAX_TOKENS_ORDER_PARSING', 'ai', 'Max tokens for order parsing', False, 'integer', '16000'),
        ('AI_MAX_TOKENS_ITEM_PARSING', 'ai', 'Max tokens for item parsing', False, 'integer', '500'),
        ('AI_TEMPERATURE', 'ai', 'AI temperature (0.0-2.0)', False, 'float', '0.0'),

        # Agent API Keys
        ('AGENT_API_KEY_READONLY', 'agent', 'Agent API key - Read-only access', True, 'string', ''),
        ('AGENT_API_KEY_STANDARD', 'agent', 'Agent API key - Standard access', True, 'string', ''),
        ('AGENT_API_KEY_ADMIN', 'agent', 'Agent API key - Admin access', True, 'string', ''),
    ]

    created = []
    skipped = []
    updated = []

    for env_key, category, description, is_sensitive, value_type, default_value in env_mappings:
        # Check if already exists
        existing = db.query(SystemSetting).filter(SystemSetting.key == env_key).first()
        if existing:
            skipped.append(env_key)
            logger.debug(f"Skipped {env_key} - already exists")
            continue

        # Get value from environment, or use default
        env_value = os.getenv(env_key)
        if env_value is None:
            # Use default value and mark as created from default
            final_value = default_value
            logger.info(f"Creating {env_key} with default value (not in .env)")
        else:
            final_value = env_value
            logger.info(f"Seeded {env_key} from .env")

        # Create setting using service (handles encryption)
        # Only create if there's a value (skip empty API keys)
        if final_value or not is_sensitive:
            settings_service.set(
                key=env_key,
                value=final_value,
                value_type=value_type,
                category=category,
                description=description,
                is_sensitive=is_sensitive
            )
            created.append(env_key)

    return {
        "success": True,
        "created": created,
        "skipped": skipped,
        "message": f"Created {len(created)} settings, skipped {len(skipped)} (already exist)"
    }


@router.post("/ai/test-connection")
def test_ai_connection(db: Session = Depends(get_db)):
    """
    Test AI provider connection using database settings

    Returns connection test results with provider info and diagnostics
    """
    import time
    from ..services.ai_service import AIService

    logger.info("Testing AI connection with database config")
    start_time = time.time()

    try:
        ai_service = AIService(db)
        success = ai_service.test_connection()
        response_time = int((time.time() - start_time) * 1000)

        return {
            "success": success,
            "provider": ai_service.provider.value,
            "model": ai_service.model,
            "response_time_ms": response_time,
            "message": "Connection successful" if success else "Connection failed"
        }
    except Exception as e:
        response_time = int((time.time() - start_time) * 1000)
        logger.error(f"AI connection test failed: {e}")
        return {
            "success": False,
            "provider": None,
            "model": None,
            "response_time_ms": response_time,
            "error": str(e),
            "message": f"Connection test failed: {str(e)}"
        }
