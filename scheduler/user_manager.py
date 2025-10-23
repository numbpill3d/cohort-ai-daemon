"""
User Manager for Cohort AI Daemon Scheduler

This module handles multi-user coordination and state management for the
autonomous scheduler. It manages user sessions, activity tracking, preference
integration, and provides user state information for decision-making.

Features:
- User session management and state tracking
- Per-user scheduling with independent cycles
- User activity monitoring and engagement tracking
- User preference integration for personalized timing
- User status management (active, inactive, do-not-disturb)
- User segmentation and prioritization
- Activity pattern analysis
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json

from memory.storage import memory_storage
from core.models import User

# Configure logging
logger = logging.getLogger(__name__)

class UserStatus(Enum):
    """User activity status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    DO_NOT_DISTURB = "do_not_disturb"
    NEW_USER = "new_user"
    HIGHLY_ENGAGED = "highly_engaged"
    AT_RISK = "at_risk"

class UserPriority(Enum):
    """User priority levels for scheduling"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

@dataclass
class UserState:
    """Current state of a user"""
    user_id: int
    status: UserStatus
    priority: UserPriority
    last_activity: Optional[datetime] = None
    last_contact: Optional[datetime] = None
    engagement_score: float = 0.0
    conversation_count: int = 0
    preferences: Dict[str, Any] = field(default_factory=dict)
    activity_pattern: Dict[str, Any] = field(default_factory=dict)
    risk_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class UserActivityMetrics:
    """Activity metrics for a user"""
    messages_per_day: float = 0.0
    average_session_length: float = 0.0
    preferred_times: List[int] = field(default_factory=list)  # Hours of day (0-23)
    engagement_trend: str = "stable"  # increasing, decreasing, stable
    response_time_avg: float = 0.0
    topic_interests: List[str] = field(default_factory=list)

class UserManager:
    """Manages multi-user coordination for the scheduler"""

    def __init__(self):
        self.user_states: Dict[int, UserState] = {}
        self.user_metrics: Dict[int, UserActivityMetrics] = {}

        # Configuration
        self.inactive_threshold_days = 7
        self.at_risk_threshold_days = 14
        self.highly_engaged_threshold = 0.8
        self.max_users_per_batch = 50

        # State management
        self._state_lock = asyncio.Lock()
        self._last_refresh = None
        self._refresh_interval_minutes = 30

        logger.info("UserManager initialized")

    async def get_active_users(self) -> List[int]:
        """Get list of active users for scheduling"""
        try:
            await self._ensure_fresh_state()

            active_users = []
            for user_id, state in self.user_states.items():
                if state.status in [UserStatus.ACTIVE, UserStatus.HIGHLY_ENGAGED]:
                    active_users.append(user_id)

            # Sort by priority and engagement
            active_users.sort(key=lambda uid: (
                self.user_states[uid].priority.value,
                self.user_states[uid].engagement_score
            ), reverse=True)

            logger.debug(f"Retrieved {len(active_users)} active users")
            return active_users

        except Exception as e:
            logger.error(f"Error getting active users: {str(e)}")
            return []

    async def get_user_state(self, user_id: int) -> Optional[UserState]:
        """Get current state for a user"""
        await self._ensure_fresh_state()
        return self.user_states.get(user_id)

    async def update_user_activity(self, user_id: int, activity_type: str = "message",
                                  metadata: Optional[Dict[str, Any]] = None):
        """Update user activity and recalculate state"""
        try:
            async with self._state_lock:
                # Get or create user state
                if user_id not in self.user_states:
                    await self._initialize_user_state(user_id)

                state = self.user_states[user_id]
                state.last_activity = datetime.now()

                # Update conversation count
                if activity_type == "message":
                    state.conversation_count += 1

                # Update metadata
                if metadata:
                    state.metadata.update(metadata)

                # Recalculate user metrics
                await self._update_user_metrics(user_id)

                # Recalculate user state
                await self._recalculate_user_state(user_id)

                logger.debug(f"Updated activity for user {user_id}: {activity_type}")

        except Exception as e:
            logger.error(f"Error updating user activity for {user_id}: {str(e)}")

    async def set_user_status(self, user_id: int, status: UserStatus):
        """Manually set user status"""
        try:
            async with self._state_lock:
                if user_id not in self.user_states:
                    await self._initialize_user_state(user_id)

                old_status = self.user_states[user_id].status
                self.user_states[user_id].status = status

                logger.info(f"Changed user {user_id} status from {old_status.value} to {status.value}")

                # Log status change
                await self._log_user_event(user_id, "status_change", {
                    "old_status": old_status.value,
                    "new_status": status.value
                })

        except Exception as e:
            logger.error(f"Error setting user status for {user_id}: {str(e)}")

    async def update_user_preferences(self, user_id: int, preferences: Dict[str, Any]):
        """Update user preferences and adjust state accordingly"""
        try:
            async with self._state_lock:
                if user_id not in self.user_states:
                    await self._initialize_user_state(user_id)

                state = self.user_states[user_id]
                state.preferences.update(preferences)

                # Update in database
                success = await memory_storage.update_user_preferences(user_id, state.preferences)
                if success:
                    # Recalculate state based on new preferences
                    await self._recalculate_user_state(user_id)
                    logger.info(f"Updated preferences for user {user_id}")
                else:
                    logger.error(f"Failed to update preferences for user {user_id}")

        except Exception as e:
            logger.error(f"Error updating user preferences for {user_id}: {str(e)}")

    async def get_user_schedule_priority(self, user_id: int) -> UserPriority:
        """Get scheduling priority for a user"""
        state = await self.get_user_state(user_id)
        return state.priority if state else UserPriority.MEDIUM

    async def get_users_by_priority(self, priority: UserPriority) -> List[int]:
        """Get users filtered by priority level"""
        await self._ensure_fresh_state()

        return [
            user_id for user_id, state in self.user_states.items()
            if state.priority == priority
        ]

    async def get_users_by_status(self, status: UserStatus) -> List[int]:
        """Get users filtered by status"""
        await self._ensure_fresh_state()

        return [
            user_id for user_id, state in self.user_states.items()
            if state.status == status
        ]

    async def get_at_risk_users(self) -> List[int]:
        """Get users at risk of becoming inactive"""
        await self._ensure_fresh_state()

        return [
            user_id for user_id, state in self.user_states.items()
            if state.status == UserStatus.AT_RISK
        ]

    async def get_user_activity_summary(self, user_id: int) -> Dict[str, Any]:
        """Get activity summary for a user"""
        state = await self.get_user_state(user_id)
        metrics = self.user_metrics.get(user_id)

        if not state:
            return {}

        return {
            "user_id": user_id,
            "status": state.status.value,
            "priority": state.priority.value,
            "last_activity": state.last_activity.isoformat() if state.last_activity else None,
            "last_contact": state.last_contact.isoformat() if state.last_contact else None,
            "engagement_score": state.engagement_score,
            "conversation_count": state.conversation_count,
            "risk_score": state.risk_score,
            "metrics": {
                "messages_per_day": metrics.messages_per_day if metrics else 0,
                "average_session_length": metrics.average_session_length if metrics else 0,
                "preferred_times": metrics.preferred_times if metrics else [],
                "engagement_trend": metrics.engagement_trend if metrics else "unknown",
                "topic_interests": metrics.topic_interests if metrics else []
            } if metrics else {}
        }

    async def _ensure_fresh_state(self):
        """Ensure user states are fresh"""
        now = datetime.now()
        if (not self._last_refresh or
            now - self._last_refresh > timedelta(minutes=self._refresh_interval_minutes)):
            await self._refresh_user_states()
            self._last_refresh = now

    async def _refresh_user_states(self):
        """Refresh all user states from database"""
        try:
            logger.debug("Refreshing user states...")

            # Get all users from database
            # Note: In a real implementation, you'd have a method to get all users
            # For now, we'll work with users we've seen
            user_ids = list(self.user_states.keys())

            # If no users cached, initialize from recent conversations
            if not user_ids:
                await self._initialize_from_recent_activity()

            # Update existing users
            for user_id in user_ids:
                await self._update_user_metrics(user_id)
                await self._recalculate_user_state(user_id)

            logger.debug(f"Refreshed states for {len(user_ids)} users")

        except Exception as e:
            logger.error(f"Error refreshing user states: {str(e)}")

    async def _initialize_from_recent_activity(self):
        """Initialize user states from recent conversation activity"""
        try:
            # Get recent conversations to discover active users
            # This is a simplified approach - in production you'd query for distinct user_ids
            conversations = await memory_storage.get_conversations(limit=100)

            user_ids = set()
            for conv in conversations:
                user_ids.add(conv.user_id)

            for user_id in user_ids:
                await self._initialize_user_state(user_id)

            logger.info(f"Initialized {len(user_ids)} users from recent activity")

        except Exception as e:
            logger.error(f"Error initializing from recent activity: {str(e)}")

    async def _initialize_user_state(self, user_id: int):
        """Initialize state for a new user"""
        try:
            # Get user preferences
            preferences = await memory_storage.get_user_preferences(user_id) or {}

            # Create initial state
            state = UserState(
                user_id=user_id,
                status=UserStatus.NEW_USER,
                priority=UserPriority.MEDIUM,
                preferences=preferences
            )

            # Initialize metrics
            metrics = UserActivityMetrics()
            self.user_metrics[user_id] = metrics

            # Calculate initial metrics
            await self._update_user_metrics(user_id)

            # Set initial state
            self.user_states[user_id] = state

            # Recalculate state
            await self._recalculate_user_state(user_id)

            logger.debug(f"Initialized state for user {user_id}")

        except Exception as e:
            logger.error(f"Error initializing user state for {user_id}: {str(e)}")

    async def _update_user_metrics(self, user_id: int):
        """Update activity metrics for a user"""
        try:
            metrics = self.user_metrics.get(user_id)
            if not metrics:
                metrics = UserActivityMetrics()
                self.user_metrics[user_id] = metrics

            # Get conversations from last 30 days
            month_ago = datetime.now() - timedelta(days=30)
            conversations = await memory_storage.get_conversations(user_id, limit=200)

            recent_conversations = [c for c in conversations if c.timestamp > month_ago]

            if recent_conversations:
                # Calculate messages per day
                days_span = 30
                metrics.messages_per_day = len(recent_conversations) / days_span

                # Calculate preferred times (simplified)
                hours = [c.timestamp.hour for c in recent_conversations]
                # Find most common hours
                hour_counts = {}
                for hour in hours:
                    hour_counts[hour] = hour_counts.get(hour, 0) + 1

                top_hours = sorted(hour_counts.items(), key=lambda x: x[1], reverse=True)
                metrics.preferred_times = [hour for hour, count in top_hours[:3]]

                # Simple engagement trend (compare first and second half)
                mid_point = len(recent_conversations) // 2
                first_half = recent_conversations[:mid_point]
                second_half = recent_conversations[mid_point:]

                first_half_rate = len(first_half) / 15  # First 15 days
                second_half_rate = len(second_half) / 15  # Second 15 days

                if second_half_rate > first_half_rate * 1.2:
                    metrics.engagement_trend = "increasing"
                elif second_half_rate < first_half_rate * 0.8:
                    metrics.engagement_trend = "decreasing"
                else:
                    metrics.engagement_trend = "stable"

            else:
                metrics.messages_per_day = 0
                metrics.engagement_trend = "inactive"

        except Exception as e:
            logger.error(f"Error updating metrics for user {user_id}: {str(e)}")

    async def _recalculate_user_state(self, user_id: int):
        """Recalculate user state based on current data"""
        try:
            state = self.user_states.get(user_id)
            metrics = self.user_metrics.get(user_id)

            if not state or not metrics:
                return

            # Calculate engagement score
            engagement_factors = [
                min(1.0, metrics.messages_per_day / 5.0),  # Normalize to 0-1 (5 msgs/day = 1.0)
                0.8 if metrics.engagement_trend == "increasing" else 0.4 if metrics.engagement_trend == "stable" else 0.2,
                1.0 if state.conversation_count > 10 else state.conversation_count / 10.0
            ]

            state.engagement_score = sum(engagement_factors) / len(engagement_factors)

            # Determine status
            now = datetime.now()

            # Check for do-not-disturb
            if state.preferences.get("do_not_disturb", False):
                state.status = UserStatus.DO_NOT_DISTURB
            # Check for highly engaged
            elif state.engagement_score >= self.highly_engaged_threshold:
                state.status = UserStatus.HIGHLY_ENGAGED
            # Check for inactive
            elif (state.last_activity and
                  now - state.last_activity > timedelta(days=self.inactive_threshold_days)):
                state.status = UserStatus.INACTIVE
            # Check for at risk
            elif (state.last_activity and
                  now - state.last_activity > timedelta(days=self.at_risk_threshold_days)):
                state.status = UserStatus.AT_RISK
            # Default to active
            else:
                state.status = UserStatus.ACTIVE

            # Calculate risk score (higher = more at risk)
            if state.last_activity:
                days_since_activity = (now - state.last_activity).days
                state.risk_score = min(1.0, days_since_activity / 30.0)
            else:
                state.risk_score = 1.0

            # Determine priority
            if state.status == UserStatus.HIGHLY_ENGAGED:
                state.priority = UserPriority.HIGH
            elif state.status == UserStatus.AT_RISK:
                state.priority = UserPriority.HIGH  # High priority to re-engage
            elif state.status == UserStatus.DO_NOT_DISTURB:
                state.priority = UserPriority.LOW
            elif state.status == UserStatus.INACTIVE:
                state.priority = UserPriority.LOW
            else:
                state.priority = UserPriority.MEDIUM

            logger.debug(f"Recalculated state for user {user_id}: {state.status.value}, priority {state.priority.value}")

        except Exception as e:
            logger.error(f"Error recalculating state for user {user_id}: {str(e)}")

    async def _log_user_event(self, user_id: int, event_type: str, metadata: Optional[Dict[str, Any]] = None):
        """Log user-related event"""
        try:
            await memory_storage.log_event(
                event_type=f"user_{event_type}",
                description=f"User {user_id}: {event_type}",
                metadata={"user_id": user_id, **(metadata or {})}
            )
        except Exception as e:
            logger.error(f"Error logging user event for {user_id}: {str(e)}")

    def get_user_statistics(self) -> Dict[str, Any]:
        """Get overall user statistics"""
        total_users = len(self.user_states)
        status_counts = {}
        priority_counts = {}

        for state in self.user_states.values():
            status_counts[state.status.value] = status_counts.get(state.status.value, 0) + 1
            priority_counts[state.priority.value] = priority_counts.get(state.priority.value, 0) + 1

        avg_engagement = sum(s.engagement_score for s in self.user_states.values()) / max(1, total_users)
        avg_risk = sum(s.risk_score for s in self.user_states.values()) / max(1, total_users)

        return {
            "total_users": total_users,
            "status_distribution": status_counts,
            "priority_distribution": priority_counts,
            "average_engagement_score": round(avg_engagement, 3),
            "average_risk_score": round(avg_risk, 3),
            "last_refresh": self._last_refresh.isoformat() if self._last_refresh else None
        }

    async def cleanup_inactive_users(self, days_threshold: int = 90):
        """Remove users who have been inactive for too long"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_threshold)
            to_remove = []

            for user_id, state in self.user_states.items():
                if (not state.last_activity or
                    state.last_activity < cutoff_date):
                    to_remove.append(user_id)

            for user_id in to_remove:
                del self.user_states[user_id]
                self.user_metrics.pop(user_id, None)

            if to_remove:
                logger.info(f"Cleaned up {len(to_remove)} inactive users")

        except Exception as e:
            logger.error(f"Error cleaning up inactive users: {str(e)}")

    async def is_healthy(self) -> bool:
        """Check health of user manager"""
        try:
            # Check if we can access memory storage
            conversations = await memory_storage.get_conversations(limit=1)
            return True
        except Exception as e:
            logger.error(f"User manager health check failed: {str(e)}")
            return False

# Global user manager instance
user_manager = UserManager()