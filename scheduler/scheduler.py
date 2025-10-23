"""
Async Scheduler for Cohort AI Daemon

This module implements the core autonomous behavior of the daemon, running
background tasks every 20-30 minutes to decide whether to initiate contact
with users. It integrates with memory, AI, and bot systems for decision-making.

Features:
- Async task scheduling with APScheduler
- Configurable scheduling intervals (20-30 minutes)
- Background task lifecycle management
- Memory system integration for context analysis
- AI integration for decision augmentation
- Telegram bot integration for message sending
- Comprehensive logging and event recording
- Health monitoring and status reporting
- Rate limiting and anti-spam protection
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json
import os
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.asyncio import AsyncIOExecutor

from memory.storage import memory_storage
from memory.context_manager import context_manager
from core.ai_integration import provider_manager
from database import AsyncSessionLocal
from core.models import Event

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SchedulerState(Enum):
    """Scheduler operational states"""
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"

class DecisionResult(Enum):
    """Possible outcomes of decision-making process"""
    CONTACT = "contact"
    NO_CONTACT = "no_contact"
    SKIP = "skip"

@dataclass
class SchedulerConfig:
    """Configuration for the scheduler"""
    interval_minutes_min: int = 20
    interval_minutes_max: int = 30
    batch_size: int = 5  # Users to process per batch
    decision_timeout_seconds: int = 30
    max_concurrent_decisions: int = 3
    rate_limit_window_hours: int = 24
    rate_limit_max_contacts: int = 5
    enable_health_monitoring: bool = True
    health_check_interval_minutes: int = 5
    enable_telegram_integration: bool = True

@dataclass
class SchedulerMetrics:
    """Runtime metrics for monitoring"""
    total_decisions: int = 0
    contact_decisions: int = 0
    no_contact_decisions: int = 0
    skip_decisions: int = 0
    errors: int = 0
    last_run_time: Optional[datetime] = None
    average_decision_time: float = 0.0
    decision_times: List[float] = field(default_factory=list)

class AsyncScheduler:
    """Main async scheduler for autonomous daemon behavior"""

    def __init__(self, config: Optional[SchedulerConfig] = None):
        self.config = config or SchedulerConfig()
        self.state = SchedulerState.INITIALIZING
        self.metrics = SchedulerMetrics()

        # APScheduler setup
        self.scheduler = AsyncIOScheduler()
        self._setup_scheduler()

        # Components
        self.decision_engine = None  # Will be injected
        self.user_manager = None     # Will be injected
        self.telegram_bot = None     # Will be injected

        # Control flags
        self._shutdown_event = asyncio.Event()
        self._running = False

        # Rate limiting
        self.contact_history: Dict[int, List[datetime]] = {}

        logger.info("AsyncScheduler initialized")

    def _setup_scheduler(self):
        """Configure APScheduler with job stores and executors"""
        jobstores = {
            'default': MemoryJobStore()
        }
        executors = {
            'default': AsyncIOExecutor()
        }

        self.scheduler.configure(
            jobstores=jobstores,
            executors=executors,
            job_defaults={
                'coalesce': True,
                'max_instances': 1,
                'misfire_grace_time': 30
            }
        )

    async def start(self):
        """Start the scheduler"""
        try:
            if self.state != SchedulerState.INITIALIZING:
                logger.warning(f"Cannot start scheduler from state {self.state.value}")
                return

            logger.info("Starting AsyncScheduler...")

            # Start APScheduler
            self.scheduler.start()
            self._running = True
            self.state = SchedulerState.RUNNING

            # Schedule main decision job
            await self._schedule_decision_job()

            # Schedule health monitoring if enabled
            if self.config.enable_health_monitoring:
                await self._schedule_health_monitoring()

            logger.info("AsyncScheduler started successfully")

        except Exception as e:
            self.state = SchedulerState.ERROR
            logger.error(f"Failed to start scheduler: {str(e)}", exc_info=True)
            raise

    async def stop(self):
        """Stop the scheduler gracefully"""
        try:
            logger.info("Stopping AsyncScheduler...")

            self._running = False
            self.state = SchedulerState.STOPPED

            # Set shutdown event
            self._shutdown_event.set()

            # Stop APScheduler
            self.scheduler.shutdown(wait=True)

            logger.info("AsyncScheduler stopped successfully")

        except Exception as e:
            logger.error(f"Error stopping scheduler: {str(e)}", exc_info=True)

    async def pause(self):
        """Pause scheduler execution"""
        if self.state == SchedulerState.RUNNING:
            self.scheduler.pause()
            self.state = SchedulerState.PAUSED
            logger.info("Scheduler paused")

    async def resume(self):
        """Resume scheduler execution"""
        if self.state == SchedulerState.PAUSED:
            self.scheduler.resume()
            self.state = SchedulerState.RUNNING
            logger.info("Scheduler resumed")

    async def _schedule_decision_job(self):
        """Schedule the main decision-making job"""
        # Random interval between min and max minutes
        interval_minutes = (self.config.interval_minutes_min + self.config.interval_minutes_max) // 2

        self.scheduler.add_job(
            self._run_decision_cycle,
            trigger=IntervalTrigger(minutes=interval_minutes),
            id='decision_cycle',
            name='Decision Cycle',
            max_instances=1
        )

        logger.info(f"Scheduled decision cycle every {interval_minutes} minutes")

    async def _schedule_health_monitoring(self):
        """Schedule health monitoring job"""
        self.scheduler.add_job(
            self._health_check,
            trigger=IntervalTrigger(minutes=self.config.health_check_interval_minutes),
            id='health_monitor',
            name='Health Monitor',
            max_instances=1
        )

        logger.info(f"Scheduled health monitoring every {self.config.health_check_interval_minutes} minutes")

    async def _run_decision_cycle(self):
        """Main decision cycle - runs every interval"""
        try:
            start_time = datetime.now()
            logger.info("Starting decision cycle...")

            # Get active users to process
            active_users = await self._get_active_users()
            if not active_users:
                logger.info("No active users to process")
                return

            # Process users in batches
            total_processed = 0
            for i in range(0, len(active_users), self.config.batch_size):
                if not self._running:
                    break

                batch = active_users[i:i + self.config.batch_size]
                processed = await self._process_user_batch(batch)
                total_processed += processed

                # Small delay between batches
                await asyncio.sleep(1)

            # Update metrics
            self.metrics.last_run_time = datetime.now()
            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"Decision cycle completed in {duration:.2f}s, processed {total_processed} users")

        except Exception as e:
            self.metrics.errors += 1
            logger.error(f"Error in decision cycle: {str(e)}", exc_info=True)
            await self._log_event("scheduler_error", f"Decision cycle error: {str(e)}")

    async def _get_active_users(self) -> List[int]:
        """Get list of active users for processing"""
        try:
            if not self.user_manager:
                logger.warning("User manager not available")
                return []

            active_users = await self.user_manager.get_active_users()
            logger.debug(f"Retrieved {len(active_users)} active users")
            return active_users

        except Exception as e:
            logger.error(f"Error getting active users: {str(e)}")
            return []

    async def _process_user_batch(self, user_ids: List[int]) -> int:
        """Process a batch of users for decision-making"""
        semaphore = asyncio.Semaphore(self.config.max_concurrent_decisions)
        tasks = []

        for user_id in user_ids:
            if not self._running:
                break

            task = asyncio.create_task(self._process_user_with_semaphore(user_id, semaphore))
            tasks.append(task)

        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Count successful decisions
        successful = sum(1 for r in results if not isinstance(r, Exception))
        errors = sum(1 for r in results if isinstance(r, Exception))

        if errors > 0:
            logger.warning(f"Batch processing completed: {successful} successful, {errors} errors")

        return successful

    async def _process_user_with_semaphore(self, user_id: int, semaphore: asyncio.Semaphore):
        """Process a single user with semaphore control"""
        async with semaphore:
            await self._make_decision_for_user(user_id)

    async def _make_decision_for_user(self, user_id: int):
        """Make contact decision for a specific user"""
        try:
            start_time = datetime.now()

            # Check rate limiting
            if not await self._check_rate_limit(user_id):
                logger.debug(f"Rate limit exceeded for user {user_id}")
                self.metrics.skip_decisions += 1
                return

            # Get decision from decision engine
            if not self.decision_engine:
                logger.warning("Decision engine not available")
                return

            decision = await self.decision_engine.make_decision(user_id)
            self.metrics.total_decisions += 1

            # Record decision time
            decision_time = (datetime.now() - start_time).total_seconds()
            self.metrics.decision_times.append(decision_time)

            # Update rolling average
            if len(self.metrics.decision_times) > 100:
                self.metrics.decision_times.pop(0)
            self.metrics.average_decision_time = sum(self.metrics.decision_times) / len(self.metrics.decision_times)

            # Execute decision
            if decision == DecisionResult.CONTACT:
                await self._execute_contact(user_id)
                self.metrics.contact_decisions += 1
            elif decision == DecisionResult.NO_CONTACT:
                self.metrics.no_contact_decisions += 1
            else:  # SKIP
                self.metrics.skip_decisions += 1

            logger.debug(f"Decision for user {user_id}: {decision.value} ({decision_time:.2f}s)")

        except Exception as e:
            self.metrics.errors += 1
            logger.error(f"Error making decision for user {user_id}: {str(e)}")
            await self._log_event("decision_error", f"Decision error for user {user_id}: {str(e)}")

    async def _check_rate_limit(self, user_id: int) -> bool:
        """Check if user is within rate limits"""
        now = datetime.now()
        window_start = now - timedelta(hours=self.config.rate_limit_window_hours)

        # Get contact history for user
        user_contacts = self.contact_history.get(user_id, [])

        # Filter contacts within window
        recent_contacts = [c for c in user_contacts if c > window_start]

        # Check limit
        if len(recent_contacts) >= self.config.rate_limit_max_contacts:
            return False

        return True

    async def _execute_contact(self, user_id: int):
        """Execute contact action for user"""
        try:
            if not self.telegram_bot:
                logger.warning("Telegram bot not available for contact")
                return

            # Generate personalized message
            message = await self._generate_contact_message(user_id)

            # Send via Telegram
            success = await self.telegram_bot.send_message(user_id, message)

            if success:
                # Update contact history
                if user_id not in self.contact_history:
                    self.contact_history[user_id] = []
                self.contact_history[user_id].append(datetime.now())

                # Log successful contact
                await self._log_event("contact_initiated", f"Contact initiated for user {user_id}")
                logger.info(f"Successfully contacted user {user_id}")
            else:
                logger.warning(f"Failed to contact user {user_id}")

        except Exception as e:
            logger.error(f"Error executing contact for user {user_id}: {str(e)}")
            await self._log_event("contact_error", f"Contact error for user {user_id}: {str(e)}")

    async def _generate_contact_message(self, user_id: int) -> str:
        """Generate personalized contact message"""
        try:
            # Get user context
            context = await context_manager.assemble_context(user_id, topic="recent_activity")

            # Use AI to generate message
            prompt = f"""Generate a brief, friendly message to initiate contact with the user.
            Consider their recent activity and preferences. Keep it under 200 characters.

            Recent context: {context.entries[0].content if context.entries else 'No recent activity'}

            Message:"""

            provider = await provider_manager.get_healthy_provider()
            if provider:
                response = await provider.generate_response(
                    prompt,
                    max_tokens=100,
                    temperature=0.7
                )
                return response.strip()
            else:
                return "Hello! Checking in to see how you're doing."

        except Exception as e:
            logger.error(f"Error generating contact message for user {user_id}: {str(e)}")
            return "Hello! Hope you're having a great day!"

    async def _health_check(self):
        """Perform health check and log status"""
        try:
            # Check scheduler state
            scheduler_healthy = self.state == SchedulerState.RUNNING

            # Check component health
            components_healthy = True
            if self.decision_engine and hasattr(self.decision_engine, 'is_healthy'):
                components_healthy &= await self.decision_engine.is_healthy()
            if self.user_manager and hasattr(self.user_manager, 'is_healthy'):
                components_healthy &= await self.user_manager.is_healthy()
            if self.telegram_bot and hasattr(self.telegram_bot, 'is_healthy'):
                components_healthy &= await self.telegram_bot.is_healthy()

            # Log health status
            status = {
                "scheduler_healthy": scheduler_healthy,
                "components_healthy": components_healthy,
                "metrics": {
                    "total_decisions": self.metrics.total_decisions,
                    "contact_decisions": self.metrics.contact_decisions,
                    "no_contact_decisions": self.metrics.no_contact_decisions,
                    "skip_decisions": self.metrics.skip_decisions,
                    "errors": self.metrics.errors,
                    "average_decision_time": round(self.metrics.average_decision_time, 2),
                    "last_run_time": self.metrics.last_run_time.isoformat() if self.metrics.last_run_time else None
                }
            }

            overall_healthy = scheduler_healthy and components_healthy

            if overall_healthy:
                logger.info("Health check passed")
            else:
                logger.warning(f"Health check failed: {status}")

            await self._log_event("health_check", json.dumps(status))

        except Exception as e:
            logger.error(f"Health check error: {str(e)}")

    async def _log_event(self, event_type: str, description: str, metadata: Optional[Dict[str, Any]] = None):
        """Log event to database"""
        try:
            await memory_storage.log_event(
                event_type=event_type,
                description=description,
                metadata=metadata
            )
        except Exception as e:
            logger.error(f"Failed to log event {event_type}: {str(e)}")

    def get_status(self) -> Dict[str, Any]:
        """Get current scheduler status"""
        return {
            "state": self.state.value,
            "running": self._running,
            "config": {
                "interval_minutes_min": self.config.interval_minutes_min,
                "interval_minutes_max": self.config.interval_minutes_max,
                "batch_size": self.config.batch_size,
                "max_concurrent_decisions": self.config.max_concurrent_decisions,
                "rate_limit_window_hours": self.config.rate_limit_window_hours,
                "rate_limit_max_contacts": self.config.rate_limit_max_contacts
            },
            "metrics": {
                "total_decisions": self.metrics.total_decisions,
                "contact_decisions": self.metrics.contact_decisions,
                "no_contact_decisions": self.metrics.no_contact_decisions,
                "skip_decisions": self.metrics.skip_decisions,
                "errors": self.metrics.errors,
                "average_decision_time": round(self.metrics.average_decision_time, 2),
                "last_run_time": self.metrics.last_run_time.isoformat() if self.metrics.last_run_time else None
            },
            "active_users": len(self.contact_history)
        }

    def inject_dependencies(self, decision_engine=None, user_manager=None, telegram_bot=None):
        """Inject dependencies for testing and modularity"""
        if decision_engine:
            self.decision_engine = decision_engine
        if user_manager:
            self.user_manager = user_manager
        if telegram_bot:
            self.telegram_bot = telegram_bot

# Global scheduler instance
scheduler = AsyncScheduler()