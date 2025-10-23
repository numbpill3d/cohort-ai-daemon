"""
Authentication and Authorization for API Endpoints

This module provides API key authentication, rate limiting, and security middleware
for the REST API endpoints.
"""

import os
import json
import logging
import asyncio
from typing import Dict, List, Optional, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from functools import wraps

from fastapi import HTTPException, Request, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import hashlib

# Configure logging
logger = logging.getLogger(__name__)

@dataclass
class APIKey:
    """API key configuration"""
    key_id: str
    key_hash: str
    name: str
    permissions: Set[str]
    rate_limit: int  # requests per minute
    created_at: datetime
    last_used: Optional[datetime] = None
    is_active: bool = True

@dataclass
class RateLimit:
    """Rate limiting configuration"""
    requests: List[datetime] = field(default_factory=list)
    blocked_until: Optional[datetime] = None

class AuthManager:
    """Manages API key authentication and authorization"""

    def __init__(self):
        self.api_keys: Dict[str, APIKey] = {}
        self.rate_limits: Dict[str, RateLimit] = {}
        self._load_api_keys()
        self.security = HTTPBearer(auto_error=False)

    def _load_api_keys(self):
        """Load API keys from configuration"""
        try:
            # Try to load from environment or config file
            config_path = os.getenv("API_CONFIG_PATH", "api_config.json")

            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    config = json.load(f)

                for key_data in config.get("api_keys", []):
                    api_key = APIKey(
                        key_id=key_data["key_id"],
                        key_hash=key_data["key_hash"],
                        name=key_data["name"],
                        permissions=set(key_data.get("permissions", [])),
                        rate_limit=key_data.get("rate_limit", 60),
                        created_at=datetime.fromisoformat(key_data["created_at"]),
                        last_used=datetime.fromisoformat(key_data["last_used"]) if key_data.get("last_used") else None,
                        is_active=key_data.get("is_active", True)
                    )
                    self.api_keys[key_data["key_id"]] = api_key
            else:
                # Create default API key if none exists
                self._create_default_api_key()

        except Exception as e:
            logger.error(f"Error loading API keys: {e}")
            self._create_default_api_key()

    def _create_default_api_key(self):
        """Create a default API key for development"""
        default_key = "dev-key-12345"
        key_hash = hashlib.sha256(default_key.encode()).hexdigest()

        api_key = APIKey(
            key_id="default",
            key_hash=key_hash,
            name="Default Development Key",
            permissions={"read", "write", "admin"},
            rate_limit=1000,
            created_at=datetime.utcnow()
        )

        self.api_keys["default"] = api_key

        # Save to config file
        config = {
            "api_keys": [{
                "key_id": api_key.key_id,
                "key_hash": api_key.key_hash,
                "name": api_key.name,
                "permissions": list(api_key.permissions),
                "rate_limit": api_key.rate_limit,
                "created_at": api_key.created_at.isoformat(),
                "last_used": api_key.last_used.isoformat() if api_key.last_used else None,
                "is_active": api_key.is_active
            }]
        }

        try:
            with open("api_config.json", 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving API config: {e}")

        logger.info(f"Created default API key: {default_key}")

    def _hash_api_key(self, api_key: str) -> str:
        """Hash API key for secure storage"""
        return hashlib.sha256(api_key.encode()).hexdigest()

    def verify_api_key(self, api_key: str) -> Optional[APIKey]:
        """Verify API key and return key object if valid"""
        key_hash = self._hash_api_key(api_key)

        for key_obj in self.api_keys.values():
            if key_obj.key_hash == key_hash and key_obj.is_active:
                return key_obj

        return None

    def check_permissions(self, api_key: APIKey, required_permissions: Set[str]) -> bool:
        """Check if API key has required permissions"""
        return required_permissions.issubset(api_key.permissions)

    def check_rate_limit(self, key_id: str) -> bool:
        """Check rate limit for API key"""
        if key_id not in self.rate_limits:
            self.rate_limits[key_id] = RateLimit()

        rate_limit = self.rate_limits[key_id]
        now = datetime.utcnow()

        # Clean old requests (older than 1 minute)
        rate_limit.requests = [
            req_time for req_time in rate_limit.requests
            if now - req_time < timedelta(minutes=1)
        ]

        # Check if blocked
        if rate_limit.blocked_until and now < rate_limit.blocked_until:
            return False

        # Get API key object
        api_key = self.api_keys.get(key_id)
        if not api_key:
            return False

        # Check rate limit
        if len(rate_limit.requests) >= api_key.rate_limit:
            # Block for 1 minute
            rate_limit.blocked_until = now + timedelta(minutes=1)
            logger.warning(f"Rate limit exceeded for key {key_id}, blocking for 1 minute")
            return False

        # Add current request
        rate_limit.requests.append(now)
        return True

    def update_last_used(self, key_id: str):
        """Update last used timestamp for API key"""
        if key_id in self.api_keys:
            self.api_keys[key_id].last_used = datetime.utcnow()

    def create_api_key(self, name: str, permissions: Set[str], rate_limit: int = 60) -> str:
        """Create a new API key"""
        import secrets

        # Generate secure API key
        api_key = secrets.token_urlsafe(32)
        key_id = secrets.token_hex(8)
        key_hash = self._hash_api_key(api_key)

        api_key_obj = APIKey(
            key_id=key_id,
            key_hash=key_hash,
            name=name,
            permissions=permissions,
            rate_limit=rate_limit,
            created_at=datetime.utcnow()
        )

        self.api_keys[key_id] = api_key_obj
        self._save_api_keys()

        logger.info(f"Created new API key: {name} ({key_id})")
        return api_key

    def _save_api_keys(self):
        """Save API keys to configuration file"""
        config = {
            "api_keys": []
        }

        for api_key in self.api_keys.values():
            config["api_keys"].append({
                "key_id": api_key.key_id,
                "key_hash": api_key.key_hash,
                "name": api_key.name,
                "permissions": list(api_key.permissions),
                "rate_limit": api_key.rate_limit,
                "created_at": api_key.created_at.isoformat(),
                "last_used": api_key.last_used.isoformat() if api_key.last_used else None,
                "is_active": api_key.is_active
            })

        try:
            with open("api_config.json", 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving API config: {e}")

# Global auth manager instance
auth_manager = AuthManager()

async def get_api_key(credentials: HTTPAuthorizationCredentials = Depends(auth_manager.security)) -> APIKey:
    """FastAPI dependency for API key authentication"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    api_key = auth_manager.verify_api_key(credentials.credentials)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check rate limit
    if not auth_manager.check_rate_limit(api_key.key_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": "60"},
        )

    # Update last used
    auth_manager.update_last_used(api_key.key_id)

    return api_key

def require_permissions(*permissions: str):
    """Decorator to require specific permissions"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get API key from kwargs (injected by FastAPI)
            api_key = kwargs.get('api_key')
            if not api_key:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="API key required"
                )

            required_perms = set(permissions)
            if not auth_manager.check_permissions(api_key, required_perms):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions. Required: {', '.join(required_perms)}"
                )

            return await func(*args, **kwargs)
        return wrapper
    return decorator

# Convenience functions for common permission checks
def require_admin(func):
    """Require admin permissions"""
    return require_permissions("admin")(func)

def require_write(func):
    """Require write permissions"""
    return require_permissions("write")(func)

def require_read(func):
    """Require read permissions"""
    return require_permissions("read")(func)

# Health check functions
def get_auth_status() -> Dict:
    """Get authentication system status"""
    return {
        "total_keys": len(auth_manager.api_keys),
        "active_keys": len([k for k in auth_manager.api_keys.values() if k.is_active]),
        "rate_limited_keys": len([k for k in auth_manager.rate_limits.values() if k.blocked_until])
    }