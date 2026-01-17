"""
Frontend Authentication Middleware

Validates that requests come from the legitimate frontend by checking
a shared API key in the X-Frontend-Key header.
"""
import os
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Callable


class FrontendAuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware to authenticate frontend requests using a shared API key.

    Requests must include the X-Frontend-Key header with the correct value
    matching FRONTEND_API_KEY environment variable.

    Exceptions (no auth required):
    - Public documentation endpoints (/docs, /redoc, /openapi.json)
    - Health check endpoint (/health)
    - Root endpoint (/)
    - Static file serving (/uploads/*)
    - Agent API endpoints (/api/agent/*) - has own authentication
    """

    # Paths that don't require frontend auth
    PUBLIC_PATHS = {
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/api/first-run",
    }

    # Path prefixes that don't require frontend auth
    PUBLIC_PREFIXES = (
        "/uploads/",
        "/api/agent/",
    )

    def __init__(self, app, api_key: str = None):
        super().__init__(app)
        self.api_key = api_key or os.getenv("FRONTEND_API_KEY", "")

    async def dispatch(self, request: Request, call_next: Callable):
        """
        Validate frontend API key on protected routes.
        """
        # Allow OPTIONS requests (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path

        # Allow public paths
        if path in self.PUBLIC_PATHS:
            return await call_next(request)

        # Allow public prefixes
        if path.startswith(self.PUBLIC_PREFIXES):
            return await call_next(request)

        # If no API key configured, allow all (development mode)
        if not self.api_key:
            return await call_next(request)

        # Validate frontend key
        frontend_key = request.headers.get("X-Frontend-Key", "")

        if frontend_key != self.api_key:
            return JSONResponse(
                status_code=401,
                content={
                    "success": False,
                    "error": "Unauthorized: Invalid or missing frontend API key",
                    "error_type": "auth_error"
                }
            )

        return await call_next(request)
