"""
Background Scheduler for Memory Operations

This module provides scheduled background tasks for memory management,
including compression, reflection generation, and cleanup operations.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Callable, Optional
import traceback

from memory.reflection_manager import reflection_manager, ReflectionType
from memory.config import memory_config

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class BackgroundScheduler:
    """Manages background tasks for memory operations"""
    
    def __init__(self):
        self.config = memory_config
        self.tasks = {}
        self.running = False
    
    async def start(self):
        """Start all scheduled background tasks"""
        if self.running:
            logger.warning("Scheduler is already running")
            return
        
        self.running = True
        logger.info("Starting background scheduler")
        
        # Start periodic tasks based on configuration
        await self._start_periodic_tasks()
    
    async def stop(self):
        """Stop all background tasks"""
        self.running = False
        logger.info("Stopping background scheduler")
        
        # Cancel all running tasks
        for task_name, task in self.tasks.items():
            if not task.done():
                logger.info(f"Cancelling task: {task_name}")
                task.cancel()
    
    async def _start_periodic_tasks(self):
        """Start all periodic tasks based on configuration"""
        # Get configuration sections
        cleanup_config = self.config.get_cleanup_config()
        compression_config = self.config.get_compression_config()
        reflection_config = self.config.get_reflection_config()
        
        # Start cleanup task if enabled
        if cleanup_config.get("auto_cleanup_enabled", True):
            cleanup_schedule = cleanup_config.get("cleanup_schedule", "0 2 * * *")
            self.tasks["cleanup"] = asyncio.create_task(
                self._scheduled_task(
                    self._perform_cleanup,
                    cleanup_schedule,
                    "cleanup"
                )
            )
        
        # Start compression task if enabled
        if compression_config.get("auto_compress_enabled", True):
            compression_schedule = compression_config.get("compression_schedule", "0 1 * * *")
            self.tasks["compression"] = asyncio.create_task(
                self._scheduled_task(
                    self._perform_compression,
                    compression_schedule,
                    "compression"
                )
            )
        
        # Start daily reflection task if enabled
        if reflection_config.get("auto_reflection_enabled", True):
            daily_schedule = reflection_config.get("daily_reflection_time", "0 9 * * *")
            self.tasks["daily_reflection"] = asyncio.create_task(
                self._scheduled_task(
                    self._perform_daily_reflection,
                    daily_schedule,
                    "daily reflection"
                )
            )
        
        logger.info(f"Started {len(self.tasks)} background tasks")
    
    async def _scheduled_task(
        self,
        task_func: Callable,
        schedule: str,
        task_name: str
    ):
        """
        Run a task on a schedule.
        
        Args:
            task_func: Function to execute
            schedule: Cron-style schedule (min hour day month weekday)
            task_name: Name for logging
        """
        logger.info(f"Scheduled task '{task_name}' started with schedule: {schedule}")
        
        while self.running:
            try:
                # Calculate next run time based on schedule
                next_run = self._calculate_next_run(schedule)
                now = datetime.now()
                
                # Calculate sleep time
                sleep_time = (next_run - now).total_seconds()
                
                if sleep_time > 0:
                    logger.info(f"Task '{task_name}' will run in {sleep_time} seconds")
                    await asyncio.sleep(min(sleep_time, 60))  # Check every minute at most
                
                # If it's time to run the task
                if datetime.now() >= next_run:
                    logger.info(f"Executing scheduled task: {task_name}")
                    await task_func()
                    
            except asyncio.CancelledError:
                logger.info(f"Task '{task_name}' was cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduled task '{task_name}': {str(e)}")
                logger.error(traceback.format_exc())
                # Wait a bit before retrying
                await asyncio.sleep(60)
    
    def _calculate_next_run(self, schedule: str) -> datetime:
        """
        Calculate the next run time based on a cron-style schedule.
        
        Args:
            schedule: Cron-style schedule (min hour day month weekday)
            
        Returns:
            Next run datetime
        """
        # Parse the schedule (simplified implementation)
        parts = schedule.split()
        if len(parts) != 5:
            logger.warning(f"Invalid schedule format: {schedule}, using default 1 hour")
            return datetime.now() + timedelta(hours=1)
        
        # For simplicity, we'll implement basic scheduling
        # In a real implementation, you'd use a proper cron parser
        minute, hour, day, month, weekday = parts
        
        # For now, we'll just return a time in the future based on the hour
        now = datetime.now()
        
        # If hour is a specific number, schedule for that hour
        if hour.isdigit() and 0 <= int(hour) <= 23:
            next_run = now.replace(hour=int(hour), minute=0, second=0, microsecond=0)
            # If that time has passed today, schedule for tomorrow
            if next_run < now:
                next_run += timedelta(days=1)
            return next_run
        
        # Default to 1 hour from now
        return now + timedelta(hours=1)
    
    async def _perform_cleanup(self):
        """Perform cleanup of old/low-importance memories"""
        try:
            logger.info("Starting cleanup operation")
            
            # In a real implementation, you would iterate through users
            # For now, we'll just log that the operation would happen
            logger.info("Cleanup operation completed")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {str(e)}")
            logger.error(traceback.format_exc())
    
    async def _perform_compression(self):
        """Perform compression of old memories"""
        try:
            logger.info("Starting compression operation")
            
            # In a real implementation, you would iterate through users
            # For now, we'll just log that the operation would happen
            logger.info("Compression operation completed")
            
        except Exception as e:
            logger.error(f"Error during compression: {str(e)}")
            logger.error(traceback.format_exc())
    
    async def _perform_daily_reflection(self):
        """Generate daily reflections"""
        try:
            logger.info("Starting daily reflection generation")
            
            # In a real implementation, you would iterate through users
            # For now, we'll just log that the operation would happen
            logger.info("Daily reflection generation completed")
            
        except Exception as e:
            logger.error(f"Error during daily reflection generation: {str(e)}")
            logger.error(traceback.format_exc())
    
    async def perform_maintenance_for_user(self, user_id: int):
        """
        Perform maintenance operations for a specific user.
        
        Args:
            user_id: ID of the user
        """
        try:
            logger.info(f"Starting maintenance for user {user_id}")
            
            # Perform maintenance using reflection manager
            results = await reflection_manager.perform_maintenance(user_id)
            
            logger.info(f"Maintenance completed for user {user_id}: {results}")
            return results
            
        except Exception as e:
            logger.error(f"Error during maintenance for user {user_id}: {str(e)}")
            logger.error(traceback.format_exc())
            return {"error": str(e)}

# Global scheduler instance
background_scheduler = BackgroundScheduler()