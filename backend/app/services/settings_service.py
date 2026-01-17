"""
Settings Service - Manages system settings with in-memory caching
"""
import json
import logging
import os
from typing import Any, Optional, Dict, Tuple
from sqlalchemy.orm import Session
from cryptography.fernet import Fernet
from ..models.system_setting import SystemSetting

logger = logging.getLogger(__name__)


class SettingsService:
    """
    Service for managing system settings with caching

    Features:
    - In-memory cache for fast access
    - Type conversion (string → boolean, integer, json)
    - Module enable/disable checking
    - Cache invalidation on updates
    - Encryption for sensitive settings
    - Fallback chain: Database → Environment → Default
    """

    # Bootstrap settings that must always come from environment
    # These are needed to start the application
    BOOTSTRAP_SETTINGS = [
        'DATABASE_URL',
        'SETTINGS_ENCRYPTION_KEY',
        'CORS_ORIGINS',
    ]

    def __init__(self, db: Session):
        self.db = db
        self._cache: Dict[str, Any] = {}
        self._cache_loaded = False

        # Get encryption key from environment
        encryption_key = os.getenv('SETTINGS_ENCRYPTION_KEY')
        if encryption_key:
            try:
                self._fernet = Fernet(encryption_key.encode())
            except Exception as e:
                logger.warning(f"Invalid encryption key, encryption disabled: {e}")
                self._fernet = None
        else:
            logger.warning("SETTINGS_ENCRYPTION_KEY not set, sensitive settings will not be encrypted")
            self._fernet = None

    def _load_cache(self):
        """Load all settings into memory cache"""
        if self._cache_loaded:
            logger.debug("Settings cache already loaded")
            return

        settings = self.db.query(SystemSetting).all()
        logger.debug(f"Loading {len(settings)} settings into cache")
        for setting in settings:
            self._cache[setting.key] = self._convert_value(setting.value, setting.value_type)
        self._cache_loaded = True
        logger.info(f"Settings cache loaded with {len(self._cache)} entries")

    def _convert_value(self, value: Optional[str], value_type: str) -> Any:
        """Convert string value to proper Python type"""
        if value is None:
            return None

        if value_type == 'boolean':
            return value.lower() in ('true', '1', 'yes', 'on')
        elif value_type == 'integer':
            try:
                return int(value)
            except (ValueError, TypeError):
                return 0
        elif value_type == 'json':
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return None
        else:  # string
            return value

    def _encrypt_value(self, value: str) -> str:
        """Encrypt a sensitive value"""
        if not self._fernet:
            logger.warning("Encryption not available, storing value in plaintext")
            return value

        try:
            encrypted = self._fernet.encrypt(value.encode())
            return encrypted.decode()
        except Exception as e:
            logger.error(f"Failed to encrypt value: {e}")
            return value

    def _decrypt_value(self, encrypted_value: str) -> str:
        """Decrypt a sensitive value"""
        if not self._fernet:
            # If no encryption key, assume it's plaintext
            return encrypted_value

        try:
            decrypted = self._fernet.decrypt(encrypted_value.encode())
            return decrypted.decode()
        except Exception as e:
            logger.warning(f"Failed to decrypt value (may be plaintext): {e}")
            return encrypted_value

    def _get_from_env(self, key: str) -> Optional[str]:
        """Get setting from environment variable"""
        # Convert setting key to environment variable format
        # e.g., 'ai.azure.endpoint' → 'AI_AZURE_ENDPOINT'
        env_key = key.upper().replace('.', '_')
        value = os.getenv(env_key)
        if value:
            logger.debug(f"Found {key} in environment as {env_key}")
        return value

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get setting value with type conversion

        Fallback chain: Bootstrap → Database → Environment → Default

        Args:
            key: Setting key (e.g., 'module.projects.enabled')
            default: Default value if setting doesn't exist

        Returns:
            Setting value converted to proper type, or default if not found
        """
        value, source = self.get_with_source(key, default)
        logger.debug(f"Settings.get('{key}') -> {value} (source: {source})")
        return value

    def get_with_source(self, key: str, default: Any = None) -> Tuple[Any, str]:
        """
        Get setting value with source tracking

        Args:
            key: Setting key
            default: Default value if not found

        Returns:
            Tuple of (value, source) where source is 'database', 'environment', or 'default'
        """
        # Bootstrap settings ALWAYS from environment
        if key in self.BOOTSTRAP_SETTINGS:
            env_value = os.getenv(key)
            return (env_value if env_value is not None else default, 'environment')

        # Try database first
        setting = self.db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if setting:
            value = setting.value
            # Decrypt if sensitive
            if setting.is_sensitive and value:
                value = self._decrypt_value(value)
            # Convert type
            converted = self._convert_value(value, setting.value_type)
            return (converted, 'database')

        # Fallback to environment
        env_value = self._get_from_env(key)
        if env_value is not None:
            return (env_value, 'environment')

        # Use default
        return (default, 'default')

    def set(self, key: str, value: Any, value_type: str = 'string',
            is_sensitive: bool = False, category: Optional[str] = None,
            description: Optional[str] = None) -> SystemSetting:
        """
        Set or update a setting value

        Args:
            key: Setting key
            value: Value to set (will be converted to string)
            value_type: Type of value (string, boolean, integer, json)
            is_sensitive: Whether this is sensitive data (will be encrypted)
            category: Optional category for organization
            description: Optional human-readable description

        Returns:
            Updated or created SystemSetting instance
        """
        # Convert value to string for storage
        if value_type == 'boolean':
            str_value = 'true' if value else 'false'
        elif value_type == 'json':
            str_value = json.dumps(value)
        else:
            str_value = str(value)

        # Encrypt if sensitive
        if is_sensitive and str_value:
            str_value = self._encrypt_value(str_value)

        # Check if setting exists
        setting = self.db.query(SystemSetting).filter(SystemSetting.key == key).first()

        if setting:
            # Update existing
            setting.value = str_value
            if value_type:
                setting.value_type = value_type
            setting.is_sensitive = is_sensitive
            if category:
                setting.category = category
            if description:
                setting.description = description
        else:
            # Create new
            setting = SystemSetting(
                key=key,
                value=str_value,
                value_type=value_type,
                is_sensitive=is_sensitive,
                category=category,
                description=description
            )
            self.db.add(setting)

        self.db.commit()
        self.db.refresh(setting)

        # Update cache (store decrypted value)
        cache_value = value if is_sensitive else self._convert_value(str_value, value_type)
        self._cache[key] = cache_value

        logger.info(f"Setting updated: {key} (type: {value_type}, sensitive: {is_sensitive})")

        return setting

    def delete(self, key: str) -> bool:
        """
        Delete a setting

        Args:
            key: Setting key to delete

        Returns:
            True if deleted, False if not found
        """
        setting = self.db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if setting:
            self.db.delete(setting)
            self.db.commit()

            # Remove from cache
            if key in self._cache:
                del self._cache[key]

            logger.info(f"Setting deleted: {key}")
            return True
        logger.warning(f"Attempted to delete non-existent setting: {key}")
        return False

    def is_module_enabled(self, module_name: str) -> bool:
        """
        Check if a module is enabled

        Args:
            module_name: Module name (e.g., 'projects', 'agents')

        Returns:
            True if module is enabled, False otherwise
        """
        key = f'module.{module_name}.enabled'
        return self.get(key, False)

    def enable_module(self, module_name: str, description: Optional[str] = None) -> SystemSetting:
        """
        Enable a module

        Args:
            module_name: Module name (e.g., 'projects', 'agents')
            description: Optional description

        Returns:
            Updated SystemSetting instance
        """
        logger.info(f"Enabling module: {module_name}")
        key = f'module.{module_name}.enabled'
        return self.set(key, True, 'boolean', category='modules', description=description)

    def disable_module(self, module_name: str) -> SystemSetting:
        """
        Disable a module

        Args:
            module_name: Module name (e.g., 'projects', 'agents')

        Returns:
            Updated SystemSetting instance
        """
        logger.info(f"Disabling module: {module_name}")
        key = f'module.{module_name}.enabled'
        return self.set(key, False, 'boolean', category='modules')

    def get_all_by_category(self, category: str) -> list[SystemSetting]:
        """
        Get all settings in a category

        Args:
            category: Category name (e.g., 'modules', 'ui')

        Returns:
            List of SystemSetting instances
        """
        return self.db.query(SystemSetting).filter(SystemSetting.category == category).all()

    def get_all_modules(self) -> Dict[str, bool]:
        """
        Get status of all modules

        Returns:
            Dict mapping module names to enabled status
        """
        modules = self.get_all_by_category('modules')
        result = {}
        for module in modules:
            if module.key.startswith('module.') and module.key.endswith('.enabled'):
                # Extract module name from 'module.{name}.enabled'
                module_name = module.key[7:-8]  # Remove 'module.' prefix and '.enabled' suffix
                result[module_name] = self._convert_value(module.value, module.value_type)
        return result

    def clear_cache(self):
        """Clear the in-memory cache (useful for testing)"""
        self._cache = {}
        self._cache_loaded = False


# Dependency injection helper (not used directly - see routers for pattern)
# Instead of using this, routers should create SettingsService(db) directly
