"""
User Session Management for Telegram Bot

This module provides user session management including:
- User authentication and verification
- Session state tracking and persistence
- User preference integration
- Session timeout and cleanup
- Multi-session support per user

Features:
- Async session management
- Automatic cleanup of expired sessions
- User preference integration with memory system
- Session security and validation
- Comprehensive logging and monitoring
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import json
import hashlib
import secrets

from memory.storage import memory_storage

# Configure logging
logger = logging.getLogger(__name__)

@dataclass
class UserSession:
    """Represents a user session"""
    user_id: int
    telegram_id: str
    session_token: str
    created_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)
    is_active: bool = True
    preferences: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def update_activity(self):
        """Update last activity timestamp"""
        self.last_activity = datetime.now()

    def is_expired(self, timeout_seconds: int) -> bool:
        """Check if session is expired"""
        return (datetime.now() - self.last_activity).total_seconds() > timeout_seconds

    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary for storage"""
        return {
            "user_id": self.user_id,
            "telegram_id": self.telegram_id,
            "session_token": self.session_token,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "is_active": self.is_active,
            "preferences": self.preferences,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UserSession':
        """Create session from dictionary"""
        return cls(
            user_id=data["user_id"],
            telegram_id=data["telegram_id"],
            session_token=data["session_token"],
            created_at=datetime.fromisoformat(data["created_at"]),
            last_activity=datetime.fromisoformat(data["last_activity"]),
            is_active=data["is_active"],
            preferences=data.get("preferences", {}),
            metadata=data.get("metadata", {})
        )

@dataclass
class SessionConfig:
    """Configuration for session management"""
    default_timeout: int = 3600  # 1 hour in seconds
    max_sessions_per_user: int = 3
    cleanup_interval: int = 300  # 5 minutes
    enable_persistence: bool = True
    max_session_age: int = 86400  # 24 hours

class UserSessionManager:
    """Manages user sessions with async support"""

    def __init__(self, default_timeout: int = 3600):
        self.default_timeout = default_timeout
        self.config = SessionConfig(default_timeout=default_timeout)

        # In-memory session storage
        self.sessions: Dict[int, List[UserSession]] = {}
        self.session_tokens: Dict[str, int] = {}  # token -> user_id mapping

        # Session management
        self._cleanup_task: Optional[asyncio.Task] = None
        self._running = False
        self._lock = asyncio.Lock()

        # Statistics
        self.stats = {
            "sessions_created": 0,
            "sessions_expired": 0,
            "sessions_active": 0,
            "cleanup_runs": 0
        }

    async def start(self):
        """Start the session manager"""
        if self._running:
            return

        self._running = True

        # Start cleanup task
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

        logger.info("User session manager started")

    async def stop(self):
        """Stop the session manager"""
        if not self._running:
            return

        self._running = False

        # Stop cleanup task
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        # Clear all sessions
        async with self._lock:
            self.sessions.clear()
            self.session_tokens.clear()

        logger.info("User session manager stopped")

    async def create_session(
        self,
        user_id: int,
        telegram_id: Optional[str] = None,
        preferences: Optional[Dict[str, Any]] = None
    ) -> Optional[UserSession]:
        """Create a new user session"""
        try:
            async with self._lock:
                # Check existing sessions for user
                user_sessions = self.sessions.get(user_id, [])

                # Check session limit
                if len(user_sessions) >= self.config.max_sessions_per_user:
                    # Remove oldest inactive session
                    user_sessions.sort(key=lambda s: s.last_activity)
                    oldest_session = user_sessions[0]
                    await self._remove_session(oldest_session)

                # Generate session token
                session_token = self._generate_session_token(user_id)

                # Get user preferences from memory system
                user_preferences = await self._get_user_preferences(user_id)
                if preferences:
                    user_preferences.update(preferences)

                # Create new session
                session = UserSession(
                    user_id=user_id,
                    telegram_id=telegram_id or str(user_id),
                    session_token=session_token,
                    preferences=user_preferences
                )

                # Store session
                if user_id not in self.sessions:
                    self.sessions[user_id] = []

                self.sessions[user_id].append(session)
                self.session_tokens[session_token] = user_id

                self.stats["sessions_created"] += 1

                logger.info(f"Created session for user {user_id}")
                return session

        except Exception as e:
            logger.error(f"Error creating session for user {user_id}: {str(e)}")
            return None

    async def get_session(self, user_id: int, session_token: Optional[str] = None) -> Optional[UserSession]:
        """Get user session"""
        try:
            async with self._lock:
                user_sessions = self.sessions.get(user_id, [])

                # Filter active sessions
                active_sessions = [s for s in user_sessions if s.is_active]

                if not active_sessions:
                    return None

                # If token provided, find specific session
                if session_token:
                    for session in active_sessions:
                        if session.session_token == session_token:
                            return session

                # Return most recent active session
                return max(active_sessions, key=lambda s: s.last_activity)

        except Exception as e:
            logger.error(f"Error getting session for user {user_id}: {str(e)}")
            return None

    async def update_session(self, user_id: int, session_token: Optional[str] = None) -> bool:
        """Update session activity"""
        try:
            session = await self.get_session(user_id, session_token)
            if session:
                session.update_activity()
                return True
            return False

        except Exception as e:
            logger.error(f"Error updating session for user {user_id}: {str(e)}")
            return False

    async def end_session(self, user_id: int, session_token: Optional[str] = None) -> bool:
        """End user session"""
        try:
            async with self._lock:
                user_sessions = self.sessions.get(user_id, [])

                if session_token:
                    # End specific session
                    for session in user_sessions:
                        if session.session_token == session_token:
                            return await self._remove_session(session)
                else:
                    # End all sessions for user
                    removed_count = 0
                    for session in user_sessions[:]:  # Copy list to avoid modification during iteration
                        if await self._remove_session(session):
                            removed_count += 1

                    return removed_count > 0

                return False

        except Exception as e:
            logger.error(f"Error ending session for user {user_id}: {str(e)}")
            return False

    async def _remove_session(self, session: UserSession) -> bool:
        """Remove a session"""
        try:
            session.is_active = False

            # Remove from mappings
            if session.session_token in self.session_tokens:
                del self.session_tokens[session.session_token]

            # Remove from user sessions
            if session.user_id in self.sessions:
                if session in self.sessions[session.user_id]:
                    self.sessions[session.user_id].remove(session)

                # Clean up empty user entries
                if not self.sessions[session.user_id]:
                    del self.sessions[session.user_id]

            logger.debug(f"Removed session for user {session.user_id}")
            return True

        except Exception as e:
            logger.error(f"Error removing session for user {session.user_id}: {str(e)}")
            return False

    async def validate_session(self, user_id: int, session_token: str) -> bool:
        """Validate if session is active and not expired"""
        try:
            session = await self.get_session(user_id, session_token)
            if not session:
                return False

            # Check if expired
            if session.is_expired(self.default_timeout):
                await self._remove_session(session)
                return False

            return True

        except Exception as e:
            logger.error(f"Error validating session for user {user_id}: {str(e)}")
            return False

    async def get_user_preferences(self, user_id: int) -> Dict[str, Any]:
        """Get user preferences from session or memory system"""
        try:
            # Try to get from active session first
            session = await self.get_session(user_id)
            if session and session.preferences:
                return session.preferences

            # Fall back to memory system
            return await self._get_user_preferences(user_id)

        except Exception as e:
            logger.error(f"Error getting preferences for user {user_id}: {str(e)}")
            return {}

    async def update_user_preferences(
        self,
        user_id: int,
        preferences: Dict[str, Any],
        session_token: Optional[str] = None
    ) -> bool:
        """Update user preferences"""
        try:
            session = await self.get_session(user_id, session_token)
            if not session:
                return False

            # Update session preferences
            session.preferences.update(preferences)
            session.update_activity()

            # Update in memory system
            success = await memory_storage.update_user_preferences(user_id, session.preferences)

            if success:
                logger.info(f"Updated preferences for user {user_id}")
                return True
            else:
                logger.error(f"Failed to update preferences in memory system for user {user_id}")
                return False

        except Exception as e:
            logger.error(f"Error updating preferences for user {user_id}: {str(e)}")
            return False

    async def _get_user_preferences(self, user_id: int) -> Dict[str, Any]:
        """Get user preferences from memory system"""
        try:
            return await memory_storage.get_user_preferences(user_id) or {}
        except Exception as e:
            logger.error(f"Error getting preferences from memory system for user {user_id}: {str(e)}")
            return {}

    async def get_active_sessions(self, user_id: int) -> List[UserSession]:
        """Get all active sessions for a user"""
        try:
            async with self._lock:
                user_sessions = self.sessions.get(user_id, [])
                current_time = datetime.now()

                # Filter active and non-expired sessions
                active_sessions = []
                for session in user_sessions:
                    if (session.is_active and
                        not session.is_expired(self.default_timeout)):
                        active_sessions.append(session)

                return active_sessions

        except Exception as e:
            logger.error(f"Error getting active sessions for user {user_id}: {str(e)}")
            return []

    def get_active_session_count(self) -> int:
        """Get total count of active sessions across all users"""
        try:
            count = 0
            current_time = datetime.now()

            for user_sessions in self.sessions.values():
                for session in user_sessions:
                    if (session.is_active and
                        not session.is_expired(self.default_timeout)):
                        count += 1

            return count

        except Exception as e:
            logger.error(f"Error getting active session count: {str(e)}")
            return 0

    def _generate_session_token(self, user_id: int) -> str:
        """Generate a secure session token"""
        # Create a unique token based on user ID, timestamp, and random data
        data = f"{user_id}:{datetime.now().isoformat()}:{secrets.token_hex(16)}"
        return hashlib.sha256(data.encode()).hexdigest()

    async def _cleanup_loop(self):
        """Periodic cleanup of expired sessions"""
        while self._running:
            try:
                await asyncio.sleep(self.config.cleanup_interval)
                await self._cleanup_expired_sessions()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {str(e)}")
                await asyncio.sleep(60)  # Wait a minute before retrying

    async def _cleanup_expired_sessions(self):
        """Clean up expired sessions"""
        try:
            async with self._lock:
                current_time = datetime.now()
                expired_count = 0

                users_to_remove = []

                for user_id, user_sessions in self.sessions.items():
                    sessions_to_remove = []

                    for session in user_sessions:
                        # Check if session is expired or too old
                        if (session.is_expired(self.default_timeout) or
                            (current_time - session.created_at).total_seconds() > self.config.max_session_age):

                            sessions_to_remove.append(session)
                            expired_count += 1

                    # Remove expired sessions
                    for session in sessions_to_remove:
                        await self._remove_session(session)

                    # Mark user for removal if no sessions left
                    if not self.sessions.get(user_id):
                        users_to_remove.append(user_id)

                # Remove empty user entries
                for user_id in users_to_remove:
                    if user_id in self.sessions:
                        del self.sessions[user_id]

                if expired_count > 0:
                    self.stats["sessions_expired"] += expired_count
                    self.stats["cleanup_runs"] += 1
                    logger.debug(f"Cleaned up {expired_count} expired sessions")

        except Exception as e:
            logger.error(f"Error during session cleanup: {str(e)}")

    def get_statistics(self) -> Dict[str, Any]:
        """Get session manager statistics"""
        total_sessions = sum(len(sessions) for sessions in self.sessions.values())
        active_sessions = self.get_active_session_count()

        return {
            "total_sessions": total_sessions,
            "active_sessions": active_sessions,
            "sessions_created": self.stats["sessions_created"],
            "sessions_expired": self.stats["sessions_expired"],
            "cleanup_runs": self.stats["cleanup_runs"],
            "users_with_sessions": len(self.sessions),
            "running": self._running
        }

    async def export_session_data(self, user_id: int) -> Dict[str, Any]:
        """Export session data for a user (for debugging/admin purposes)"""
        try:
            sessions = await self.get_active_sessions(user_id)
            preferences = await self.get_user_preferences(user_id)

            return {
                "user_id": user_id,
                "active_sessions": len(sessions),
                "sessions": [session.to_dict() for session in sessions],
                "preferences": preferences,
                "exported_at": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error exporting session data for user {user_id}: {str(e)}")
            return {"error": str(e)}

    async def bulk_cleanup(self, max_age_hours: int = 24) -> int:
        """Perform bulk cleanup of old sessions"""
        try:
            async with self._lock:
                current_time = datetime.now()
                max_age_seconds = max_age_hours * 3600
                cleaned_count = 0

                for user_sessions in self.sessions.values():
                    sessions_to_remove = []

                    for session in user_sessions:
                        if (current_time - session.created_at).total_seconds() > max_age_seconds:
                            sessions_to_remove.append(session)
                            cleaned_count += 1

                    # Remove old sessions
                    for session in sessions_to_remove:
                        await self._remove_session(session)

                logger.info(f"Bulk cleanup removed {cleaned_count} old sessions")
                return cleaned_count

        except Exception as e:
            logger.error(f"Error during bulk cleanup: {str(e)}")
            return 0

# Global session manager instance
user_session_manager: Optional[UserSessionManager] = None

def get_user_session_manager(timeout: int = 3600) -> UserSessionManager:
    """Get or create global user session manager"""
    global user_session_manager
    if user_session_manager is None:
        user_session_manager = UserSessionManager(timeout)
    return user_session_manager

def initialize_user_session_manager(timeout: int = 3600) -> UserSessionManager:
    """Initialize global user session manager"""
    global user_session_manager
    user_session_manager = UserSessionManager(timeout)
    return user_session_manager