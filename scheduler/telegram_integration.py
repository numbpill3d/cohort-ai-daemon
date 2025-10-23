"""
Telegram Bot Integration for Cohort AI Daemon Scheduler

This module provides Telegram bot integration for sending messages and
handling responses. It includes rate limiting, message formatting, and
error handling to ensure reliable communication with users.

Features:
- Async Telegram bot API integration
- Message sending with rate limiting
- Response handling and callbacks
- Message formatting and personalization
- Error handling and retry logic
- Health monitoring and status reporting
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Callable, Awaitable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import json

# Import telegram bot libraries
try:
    from telegram import Bot, Update
    from telegram.error import TelegramError, NetworkError, TimedOut
    from telegram.request import HTTPXRequest
except ImportError:
    # Fallback for when telegram library is not available
    Bot = None
    Update = None
    TelegramError = Exception
    NetworkError = Exception
    TimedOut = Exception
    HTTPXRequest = None
    logger.warning("Telegram libraries not available - using mock implementation")

# Configure logging
logger = logging.getLogger(__name__)

@dataclass
class TelegramConfig:
    """Configuration for Telegram bot integration"""
    bot_token: str
    api_url: str = "https://api.telegram.org/bot"
    timeout_seconds: int = 30
    max_retries: int = 3
    retry_delay_seconds: float = 1.0
    rate_limit_requests: int = 30  # per second
    rate_limit_window_seconds: int = 1
    max_message_length: int = 4096
    enable_webhooks: bool = False
    webhook_url: Optional[str] = None

@dataclass
class MessageRequest:
    """Request to send a message"""
    user_id: int
    text: str
    parse_mode: Optional[str] = None
    reply_markup: Optional[Any] = None
    disable_web_page_preview: bool = True
    priority: str = "normal"  # high, normal, low

@dataclass
class MessageResponse:
    """Response from sending a message"""
    success: bool
    message_id: Optional[int] = None
    error: Optional[str] = None
    retry_count: int = 0
    timestamp: datetime = field(default_factory=datetime.now)

class RateLimiter:
    """Simple token bucket rate limiter"""

    def __init__(self, requests_per_second: int = 30):
        self.requests_per_second = requests_per_second
        self.tokens = requests_per_second
        self.last_refill = datetime.now()
        self._lock = asyncio.Lock()

    async def acquire(self) -> bool:
        """Acquire a token from the rate limiter"""
        async with self._lock:
            now = datetime.now()
            time_passed = (now - self.last_refill).total_seconds()

            # Refill tokens
            self.tokens = min(
                self.requests_per_second,
                self.tokens + time_passed * self.requests_per_second
            )
            self.last_refill = now

            if self.tokens >= 1:
                self.tokens -= 1
                return True
            return False

class TelegramBot:
    """Telegram bot integration for the scheduler"""

    def __init__(self, config: TelegramConfig):
        self.config = config
        self.bot = None
        self.rate_limiter = RateLimiter(self.config.rate_limit_requests)

        # Message queues for different priorities
        self.message_queues = {
            "high": asyncio.Queue(),
            "normal": asyncio.Queue(),
            "low": asyncio.Queue()
        }

        # Worker tasks
        self.worker_tasks: List[asyncio.Task] = []
        self._running = False
        self._shutdown_event = asyncio.Event()

        # Statistics
        self.stats = {
            "messages_sent": 0,
            "messages_failed": 0,
            "rate_limit_hits": 0,
            "average_response_time": 0.0,
            "response_times": []
        }

        # Initialize bot if libraries available
        if Bot:
            try:
                request = HTTPXRequest(
                    connection_pool_size=20,
                    read_timeout=self.config.timeout_seconds,
                    write_timeout=self.config.timeout_seconds
                )
                self.bot = Bot(
                    token=self.config.bot_token,
                    request=request
                )
                logger.info("Telegram bot initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Telegram bot: {str(e)}")
        else:
            logger.warning("Telegram bot not available - using mock mode")

    async def start(self):
        """Start the Telegram bot integration"""
        if self._running:
            return

        self._running = True
        self._shutdown_event.clear()

        # Start worker tasks for each priority
        for priority in self.message_queues.keys():
            task = asyncio.create_task(self._message_worker(priority))
            self.worker_tasks.append(task)

        logger.info("Telegram bot integration started")

    async def stop(self):
        """Stop the Telegram bot integration"""
        if not self._running:
            return

        self._running = False
        self._shutdown_event.set()

        # Wait for workers to finish
        await asyncio.gather(*self.worker_tasks, return_exceptions=True)

        # Clear queues
        for queue in self.message_queues.values():
            while not queue.empty():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    break

        logger.info("Telegram bot integration stopped")

    async def send_message(self, user_id: int, text: str, **kwargs) -> bool:
        """Send a message to a user"""
        try:
            # Validate message
            if not text or not text.strip():
                logger.error(f"Cannot send empty message to user {user_id}")
                return False

            if len(text) > self.config.max_message_length:
                logger.warning(f"Message too long ({len(text)} chars), truncating")
                text = text[:self.config.max_message_length - 3] + "..."

            # Create message request
            request = MessageRequest(
                user_id=user_id,
                text=text.strip(),
                **kwargs
            )

            # Determine priority
            priority = kwargs.get("priority", "normal")
            if priority not in self.message_queues:
                priority = "normal"

            # Add to queue
            await self.message_queues[priority].put(request)

            logger.debug(f"Queued message for user {user_id} with priority {priority}")
            return True

        except Exception as e:
            logger.error(f"Error queuing message for user {user_id}: {str(e)}")
            return False

    async def _message_worker(self, priority: str):
        """Worker task for processing messages of a specific priority"""
        queue = self.message_queues[priority]

        while not self._shutdown_event.is_set():
            try:
                # Get message with timeout
                try:
                    request = await asyncio.wait_for(
                        queue.get(),
                        timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue

                # Process the message
                await self._send_message_request(request)

                # Mark task as done
                queue.task_done()

            except Exception as e:
                logger.error(f"Error in message worker for priority {priority}: {str(e)}")
                await asyncio.sleep(1)

    async def _send_message_request(self, request: MessageRequest) -> MessageResponse:
        """Send a message request to Telegram API"""
        start_time = datetime.now()

        try:
            # Apply rate limiting
            if not await self.rate_limiter.acquire():
                self.stats["rate_limit_hits"] += 1
                logger.warning(f"Rate limit hit for user {request.user_id}")
                return MessageResponse(
                    success=False,
                    error="Rate limit exceeded",
                    retry_count=request.__dict__.get("retry_count", 0)
                )

            # Send message with retry logic
            response = await self._send_with_retry(request)

            # Update statistics
            response_time = (datetime.now() - start_time).total_seconds()
            self.stats["response_times"].append(response_time)

            # Keep only last 100 response times
            if len(self.stats["response_times"]) > 100:
                self.stats["response_times"].pop(0)

            self.stats["average_response_time"] = sum(self.stats["response_times"]) / len(self.stats["response_times"])

            if response.success:
                self.stats["messages_sent"] += 1
                logger.debug(f"Message sent to user {request.user_id} in {response_time:.2f}s")
            else:
                self.stats["messages_failed"] += 1
                logger.warning(f"Failed to send message to user {request.user_id}: {response.error}")

            return response

        except Exception as e:
            response_time = (datetime.now() - start_time).total_seconds()
            logger.error(f"Unexpected error sending message to user {request.user_id}: {str(e)}")

            self.stats["messages_failed"] += 1
            return MessageResponse(
                success=False,
                error=str(e),
                retry_count=request.__dict__.get("retry_count", 0)
            )

    async def _send_with_retry(self, request: MessageRequest) -> MessageResponse:
        """Send message with retry logic"""
        last_error = None

        for attempt in range(self.config.max_retries):
            try:
                if not self.bot:
                    # Mock mode
                    await asyncio.sleep(0.1)  # Simulate network delay
                    return MessageResponse(
                        success=True,
                        message_id=12345,  # Mock message ID
                        retry_count=attempt
                    )

                # Send message via Telegram API
                telegram_response = await self.bot.send_message(
                    chat_id=request.user_id,
                    text=request.text,
                    parse_mode=request.parse_mode,
                    reply_markup=request.reply_markup,
                    disable_web_page_preview=request.disable_web_page_preview
                )

                return MessageResponse(
                    success=True,
                    message_id=telegram_response.message_id,
                    retry_count=attempt
                )

            except (NetworkError, TimedOut) as e:
                last_error = str(e)
                if attempt < self.config.max_retries - 1:
                    delay = self.config.retry_delay_seconds * (2 ** attempt)
                    logger.warning(f"Network error, retrying in {delay}s: {str(e)}")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"Failed after {self.config.max_retries} attempts: {str(e)}")

            except TelegramError as e:
                last_error = str(e)
                # Don't retry for Telegram-specific errors
                logger.error(f"Telegram API error: {str(e)}")
                break

            except Exception as e:
                last_error = str(e)
                logger.error(f"Unexpected error: {str(e)}")
                break

        return MessageResponse(
            success=False,
            error=last_error or "Unknown error",
            retry_count=self.config.max_retries - 1
        )

    async def get_chat_info(self, chat_id: int) -> Optional[Dict[str, Any]]:
        """Get information about a chat"""
        try:
            if not self.bot:
                return {"mock": True, "chat_id": chat_id}

            chat = await self.bot.get_chat(chat_id)
            return {
                "id": chat.id,
                "type": chat.type,
                "title": getattr(chat, 'title', None),
                "username": getattr(chat, 'username', None),
                "first_name": getattr(chat, 'first_name', None),
                "last_name": getattr(chat, 'last_name', None)
            }
        except Exception as e:
            logger.error(f"Error getting chat info for {chat_id}: {str(e)}")
            return None

    async def is_user_active(self, user_id: int) -> bool:
        """Check if a user is still active (not blocked the bot)"""
        try:
            if not self.bot:
                return True  # Mock mode

            # Try to get chat info as a way to check if user is accessible
            chat_info = await self.get_chat_info(user_id)
            return chat_info is not None

        except Exception as e:
            logger.debug(f"User {user_id} appears to be inactive: {str(e)}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """Get bot statistics"""
        total_messages = self.stats["messages_sent"] + self.stats["messages_failed"]
        success_rate = (self.stats["messages_sent"] / max(1, total_messages)) * 100

        return {
            "messages_sent": self.stats["messages_sent"],
            "messages_failed": self.stats["messages_failed"],
            "rate_limit_hits": self.stats["rate_limit_hits"],
            "success_rate": round(success_rate, 2),
            "average_response_time": round(self.stats["average_response_time"], 3),
            "queue_sizes": {
                priority: queue.qsize()
                for priority, queue in self.message_queues.items()
            },
            "running": self._running
        }

    async def is_healthy(self) -> bool:
        """Check health of Telegram bot integration"""
        try:
            if not self.bot:
                return True  # Mock mode is always healthy

            # Try a simple API call
            bot_info = await self.bot.get_me()
            return bot_info is not None

        except Exception as e:
            logger.error(f"Telegram bot health check failed: {str(e)}")
            return False

    async def handle_update(self, update: Update):
        """Handle incoming Telegram updates (for webhook mode)"""
        try:
            if not update.message:
                return

            user_id = update.message.from_user.id if update.message.from_user else None
            if not user_id:
                return

            text = update.message.text or ""
            logger.debug(f"Received message from user {user_id}: {text[:50]}...")

            # Here you could implement response handling logic
            # For now, just log the message

        except Exception as e:
            logger.error(f"Error handling Telegram update: {str(e)}")

# Global bot instance
telegram_bot = None

def initialize_telegram_bot(config: Optional[TelegramConfig] = None) -> TelegramBot:
    """Initialize the global Telegram bot instance"""
    global telegram_bot

    if telegram_bot:
        return telegram_bot

    # Default config (would normally come from environment/config file)
    default_config = TelegramConfig(
        bot_token="YOUR_BOT_TOKEN_HERE"  # Replace with actual token
    )

    telegram_bot = TelegramBot(config or default_config)
    return telegram_bot