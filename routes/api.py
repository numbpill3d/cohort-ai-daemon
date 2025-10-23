"""
Main API Router and Configuration

This module sets up the FastAPI application with authentication, rate limiting,
CORS, error handling, and all route integrations for the Splicer's Cohort daemon.
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .auth import get_api_key, auth_manager, get_auth_status
from .models import (
    ErrorResponse, APIConfigResponse, ComponentStatus,
    APIKeyAuth, BaseResponse
)
from .chat import router as chat_router
from .memory import router as memory_router
from .reflect import router as reflect_router
from .status import router as status_router

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# API Configuration
API_VERSION = "1.0.0"
API_TITLE = "Splicer's Cohort Daemon API"
API_DESCRIPTION = """
REST API for Splicer's Cohort daemon - An autonomous AI companion system.

This API provides endpoints for:
- Chat and conversation management
- Memory system operations
- Reflection and introspection
- System status and monitoring
- Web-based interactions and integrations
"""

class APIRateLimiter:
    """Simple in-memory rate limiter"""

    def __init__(self):
        self.requests: Dict[str, list] = {}
        self.cleanup_interval = 60  # seconds

    async def is_allowed(self, key: str, limit: int = 60, window: int = 60) -> bool:
        """Check if request is within rate limit"""
        now = time.time()

        # Clean old requests
        if key not in self.requests:
            self.requests[key] = []

        self.requests[key] = [
            req_time for req_time in self.requests[key]
            if now - req_time < window
        ]

        # Check limit
        if len(self.requests[key]) >= limit:
            return False

        # Add current request
        self.requests[key].append(now)
        return True

    async def cleanup(self):
        """Clean up old rate limit data"""
        while True:
            await asyncio.sleep(self.cleanup_interval)
            now = time.time()
            for key in list(self.requests.keys()):
                self.requests[key] = [
                    req_time for req_time in self.requests[key]
                    if now - req_time < self.cleanup_interval
                ]
                if not self.requests[key]:
                    del self.requests[key]

# Global rate limiter instance
rate_limiter = APIRateLimiter()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("Starting Splicer's Cohort API...")
    logger.info(f"API Version: {API_VERSION}")

    # Start rate limiter cleanup task
    cleanup_task = asyncio.create_task(rate_limiter.cleanup())

    yield

    # Shutdown
    logger.info("Shutting down Splicer's Cohort API...")
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass

# Create FastAPI application
app = FastAPI(
    title=API_TITLE,
    description=API_DESCRIPTION,
    version=API_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Trusted Host Middleware (optional)
# app.add_middleware(
#     TrustedHostMiddleware,
#     allowed_hosts=["localhost", "127.0.0.1", "your-domain.com"]
# )

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all API requests"""
    start_time = time.time()

    # Log request
    logger.info(f"{request.method} {request.url.path} - Client: {request.client.host}")

    try:
        response = await call_next(request)

        # Calculate processing time
        process_time = time.time() - start_time

        # Log response
        logger.info(
            f"{request.method} {request.url.path} - "
            f"Status: {response.status_code} - "
            f"Time: {process_time:.3f}s"
        )

        # Add processing time header
        response.headers["X-Process-Time"] = str(process_time)

        return response

    except Exception as e:
        process_time = time.time() - start_time
        logger.error(
            f"{request.method} {request.url.path} - "
            f"Error: {str(e)} - Time: {process_time:.3f}s"
        )
        raise

# Rate limiting middleware
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Rate limiting middleware"""
    # Skip rate limiting for health checks
    if request.url.path in ["/status", "/status/health", "/docs", "/redoc", "/openapi.json"]:
        return await call_next(request)

    # Get client IP
    client_ip = request.client.host if request.client else "unknown"

    # Check rate limit (60 requests per minute)
    if not await rate_limiter.is_allowed(client_ip, limit=60, window=60):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "success": False,
                "error": "Rate limit exceeded",
                "message": "Too many requests. Please try again later.",
                "timestamp": datetime.utcnow().isoformat(),
                "retry_after": 60
            }
        )

    return await call_next(request)

# Exception handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            success=False,
            error=exc.detail,
            timestamp=datetime.utcnow()
        ).dict()
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors"""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ErrorResponse(
            success=False,
            error="Validation error",
            details={"validation_errors": [str(error) for error in exc.errors()]},
            timestamp=datetime.utcnow()
        ).dict()
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            success=False,
            error="Internal server error",
            details={"exception": str(exc)} if app.debug else {},
            timestamp=datetime.utcnow()
        ).dict()
    )

# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information"""
    return BaseResponse(
        success=True,
        message=f"Welcome to {API_TITLE}",
        timestamp=datetime.utcnow()
    ).dict()

# API configuration endpoint
@app.get("/api/config", tags=["API"], response_model=APIConfigResponse)
async def get_api_config(api_key: APIKeyAuth = Depends(get_api_key)):
    """Get API configuration and capabilities"""
    return APIConfigResponse(
        success=True,
        rate_limits={
            "requests_per_minute": 60,
            "burst_limit": 10
        },
        authentication={
            "type": "api_key",
            "header": "Authorization: Bearer <api_key>"
        },
        features={
            "chat": True,
            "memory": True,
            "reflection": True,
            "status": True,
            "streaming": True,
            "websocket": False  # Not implemented yet
        },
        endpoints=[
            "/chat",
            "/memory",
            "/reflect",
            "/status"
        ],
        timestamp=datetime.utcnow()
    )

# Authentication status endpoint
@app.get("/api/auth/status", tags=["Authentication"])
async def get_authentication_status(api_key: APIKeyAuth = Depends(get_api_key)):
    """Get authentication system status"""
    auth_status = get_auth_status()
    return BaseResponse(
        success=True,
        message="Authentication status retrieved",
        timestamp=datetime.utcnow()
    ).dict() | {"auth_status": auth_status}

# Health check endpoint (no auth required)
@app.get("/health", tags=["Health"])
async def health_check():
    """Basic health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": API_VERSION,
        "service": "splicer-cohort-api"
    }

# Include route modules
app.include_router(
    chat_router,
    prefix="/chat",
    tags=["Chat"],
    dependencies=[Depends(get_api_key)]
)

app.include_router(
    memory_router,
    prefix="/memory",
    tags=["Memory"],
    dependencies=[Depends(get_api_key)]
)

app.include_router(
    reflect_router,
    prefix="/reflect",
    tags=["Reflection"],
    dependencies=[Depends(get_api_key)]
)

app.include_router(
    status_router,
    prefix="/status",
    tags=["Status"],
    dependencies=[Depends(get_api_key)]
)

# Error pages for development
if __name__ == "__main__":
    import uvicorn

    # Development server configuration
    uvicorn.run(
        "routes.api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )