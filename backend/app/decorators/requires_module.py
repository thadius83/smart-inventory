"""
Module access control decorator
"""
import logging
from functools import wraps
from typing import Callable
from fastapi import HTTPException, Depends
from sqlalchemy.orm import Session
from ..database import get_db
from ..services.settings_service import SettingsService

logger = logging.getLogger(__name__)


def requires_module(module_name: str):
    """
    Decorator to check if a module is enabled before allowing access

    Usage:
        @router.get("/api/projects")
        @requires_module("projects")
        async def list_projects(db: Session = Depends(get_db)):
            ...

    Args:
        module_name: Module name (e.g., 'projects', 'agents')

    Raises:
        HTTPException: 403 if module is not enabled
    """
    def decorator(func: Callable):
        @wraps(func)
        async def async_wrapper(*args, db: Session = Depends(get_db), **kwargs):
            settings = SettingsService(db)
            if not settings.is_module_enabled(module_name):
                logger.warning(f"Access denied: Module '{module_name}' is not enabled")
                raise HTTPException(
                    status_code=403,
                    detail=f"Module '{module_name}' is not enabled. Enable it in Admin > Settings."
                )
            logger.debug(f"Module access granted: {module_name}")
            return await func(*args, db=db, **kwargs)

        @wraps(func)
        def sync_wrapper(*args, db: Session = Depends(get_db), **kwargs):
            settings = SettingsService(db)
            if not settings.is_module_enabled(module_name):
                logger.warning(f"Access denied: Module '{module_name}' is not enabled")
                raise HTTPException(
                    status_code=403,
                    detail=f"Module '{module_name}' is not enabled. Enable it in Admin > Settings."
                )
            logger.debug(f"Module access granted: {module_name}")
            return func(*args, db=db, **kwargs)

        # Return appropriate wrapper based on whether func is async
        import inspect
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator
