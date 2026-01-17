"""
Write Lock Middleware - Prevents write operations during bulk imports

This middleware blocks all write operations (POST, PUT, DELETE, PATCH) when
an active AliExpress import job has system_locked=True, ensuring data integrity
during large batch operations.
"""
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Callable

from ..database import SessionLocal
from ..models.import_job import ImportJob


class WriteLockMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce write lock during bulk import operations.

    When an ImportJob has system_locked=True and status='processing', all write
    operations to the API are blocked with a 503 Service Unavailable response.

    Exceptions:
    - Read operations (GET, HEAD, OPTIONS) are always allowed
    - Admin endpoints (for managing the import itself) are allowed
    - Health check endpoints are allowed
    """

    WRITE_METHODS = {"POST", "PUT", "DELETE", "PATCH"}

    # Paths that should bypass the write lock
    ALLOWED_PATHS = {
        "/api/admin/aliexpress/status",
        "/api/admin/aliexpress/cancel",
        "/api/admin/aliexpress/preview",
        "/api/admin/aliexpress/list",
        "/api/admin/aliexpress/unlock",
        "/api/admin/amazon/status",
        "/api/admin/amazon/cancel",
        "/api/admin/amazon/preview",
        "/api/admin/amazon/unlock",
        "/health",
        "/docs",
        "/openapi.json",
        "/redoc",
    }

    async def dispatch(self, request: Request, call_next: Callable):
        """
        Process the request and check for write lock.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/route handler

        Returns:
            Response from next handler or 503 error if locked
        """
        # Allow read operations
        if request.method not in self.WRITE_METHODS:
            return await call_next(request)

        # Allow whitelisted paths
        if any(request.url.path.startswith(path) for path in self.ALLOWED_PATHS):
            return await call_next(request)

        # Check for active write lock
        db: Session = SessionLocal()
        try:
            locked_job = db.query(ImportJob).filter(
                ImportJob.system_locked == True,
                ImportJob.status.in_(["processing", "pending"])
            ).first()

            if locked_job:
                return JSONResponse(
                    status_code=503,
                    content={
                        "detail": "System is locked during bulk import operation. Please wait for the import to complete.",
                        "error_type": "system_locked",
                        "job_id": locked_job.job_id,
                        "job_status": locked_job.status,
                        "progress": locked_job.progress_percentage
                    }
                )
        finally:
            db.close()

        # No lock found, proceed with request
        return await call_next(request)
