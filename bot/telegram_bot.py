"""
Main Telegram Bot Implementation for Splicer's Cohort Daemon

This module provides the core Telegram bot functionality including:
- Async message handling and routing
- Command processing and registration
- Integration with memory and AI systems
- User session management
- Error handling and recovery
- Webhook and polling support

Features:
- Bidirectional communication with users
- Command system (/chat, /memory, /reflect, /status, /help)
- Memory integration for conversation logging
- AI integration for response generation
- Rate limiting and anti-abuse protection
- Comprehensive logging and health monitoring
"""

import asyncio
import logging
import json
from typing import Dict, List, Optional, Any, Callable, Awaitable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import traceback

# Telegram bot imports with fallback
try:
    from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import (
        Application, CommandHandler, MessageHandler, ContextTypes,
        filters, ApplicationBuilder
    )
    from telegram.error import TelegramError, NetworkError, TimedOut, BadRequest
except ImportError:
    # Fallback for when telegram library is not available
    logging.warning("Telegram libraries not available - using mock implementation")
    Bot = None
    Update = None
    Application = None
    CommandHandler = None
    MessageHandler = None
    ContextTypes = None
    filters = None
    ApplicationBuilder = None
    TelegramError = Exception
    NetworkError = Exception
    TimedOut = Exception
    BadRequest = Exception
    InlineKeyboardButton = None
    InlineKeyboardMarkup = None

from memory.storage import memory_storage
from core.ai_integration import provider_manager, response_processor
from bot.message_handler import MessageHandler
from bot.user_session import UserSessionManager

# Configure logging
logger = logging.getLogger(__name__)

@dataclass
class BotConfig:
    """Configuration for Telegram bot"""
    bot_token: str
    api_url: str = "https://api.telegram.org/bot"
    webhook_url: Optional[str] = None
    webhook_port: int = 8080
    polling_timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0
    rate_limit_per_minute: int = 20
    max_message_length: int = 4096
    enable_webhook: bool = False
    health_check_interval: int = 300  # 5 minutes
    session_timeout: int = 3600  # 1 hour

@dataclass
class BotStatistics:
    """Bot statistics tracking"""
    messages_processed: int = 0
    commands_processed: int = 0
    errors_count: int = 0
    rate_limit_hits: int = 0
    average_response_time: float = 0.0
    uptime_start: datetime = field(default_factory=datetime.now)
    response_times: List[float] = field(default_factory=list)

class TelegramBot:
    """Main Telegram bot class with async support"""

    def __init__(self, config: BotConfig):
        self.config = config
        self.bot: Optional[Bot] = None
        self.application: Optional[Application] = None
        self.message_handler: Optional[MessageHandler] = None
        self.user_session_manager: Optional[UserSessionManager] = None

        # Runtime state
        self._running = False
        self._shutdown_event = asyncio.Event()
        self.statistics = BotStatistics()

        # Rate limiting
        self._rate_limit_window = 60  # seconds
        self._rate_limit_counts: Dict[int, List[datetime]] = {}
        self._rate_limit_lock = asyncio.Lock()

        # Health monitoring
        self._health_check_task: Optional[asyncio.Task] = None
        self._last_health_check = datetime.now()

        # Initialize components if libraries available
        if self._check_telegram_libraries():
            self._initialize_bot()
        else:
            logger.warning("Telegram libraries not available - running in mock mode")

    def _check_telegram_libraries(self) -> bool:
        """Check if Telegram libraries are available"""
        return all([
            Bot, Update, Application, CommandHandler,
            MessageHandler, ContextTypes, filters
        ])

    def _initialize_bot(self):
        """Initialize Telegram bot and application"""
        try:
            # Create bot instance
            self.bot = Bot(
                token=self.config.bot_token,
                base_url=self.config.api_url
            )

            # Build application with enhanced configuration
            self.application = (
                ApplicationBuilder()
                .token(self.config.bot_token)
                .base_url(self.config.api_url)
                .concurrent_updates(True)
                .rate_limiter(
                    strategy="burst",
                    burst_limit=30,
                    time_limit_ms=1000
                )
                .build()
            )

            # Initialize handlers
            self.message_handler = MessageHandler(self)
            self.user_session_manager = UserSessionManager(self.config.session_timeout)

            # Register command handlers
            self._register_handlers()

            logger.info("Telegram bot initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Telegram bot: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")

    def _register_handlers(self):
        """Register all message and command handlers"""
        if not self.application:
            return

        # Command handlers
        self.application.add_handler(CommandHandler("start", self._handle_start))
        self.application.add_handler(CommandHandler("help", self._handle_help))
        self.application.add_handler(CommandHandler("chat", self._handle_chat_command))
        self.application.add_handler(CommandHandler("memory", self._handle_memory_command))
        self.application.add_handler(CommandHandler("reflect", self._handle_reflect_command))
        self.application.add_handler(CommandHandler("status", self._handle_status_command))

        # Message handler for regular chat
        self.application.add_handler(
            MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                self._handle_message
            )
        )

        # Error handler
        self.application.add_error_handler(self._handle_error)

        logger.info("Command handlers registered")

    async def start(self) -> bool:
        """Start the Telegram bot"""
        if self._running:
            logger.warning("Bot is already running")
            return False

        if not self.application:
            logger.error("Bot application not initialized")
            return False

        try:
            self._running = True
            self._shutdown_event.clear()

            # Start health monitoring
            self._health_check_task = asyncio.create_task(self._health_check_loop())

            # Initialize bot
            await self.bot.initialize()

            if self.config.enable_webhook:
                # Start webhook mode
                await self.application.run_webhook(
                    listen="0.0.0.0",
                    port=self.config.webhook_port,
                    webhook_url=self.config.webhook_url,
                    allowed_updates=Update.ALL_TYPES
                )
            else:
                # Start polling mode
                await self.application.run_polling(
                    allowed_updates=Update.ALL_TYPES,
                    timeout=self.config.polling_timeout
                )

            logger.info("Telegram bot started successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to start Telegram bot: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            self._running = False
            return False

    async def stop(self):
        """Stop the Telegram bot"""
        if not self._running:
            return

        logger.info("Stopping Telegram bot...")
        self._running = False
        self._shutdown_event.set()

        # Stop health check task
        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass

        # Stop application
        if self.application:
            await self.application.stop()

        # Close bot session
        if self.bot:
            await self.bot.shutdown()

        logger.info("Telegram bot stopped")

    async def _handle_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        start_time = datetime.now()

        try:
            # Initialize user session
            await self.user_session_manager.create_session(user_id)

            # Welcome message
            welcome_text = (
                "🤖 Welcome to Splicer's Cohort Daemon!\n\n"
                "I am your autonomous AI companion, designed to engage in "
                "meaningful conversations and help you explore the depths of "
                "consciousness and memory.\n\n"
                "Use /help to see available commands, or simply send me a message "
                "to begin our conversation."
            )

            await self._send_message(
                chat_id=user_id,
                text=welcome_text,
                reply_markup=self._get_main_keyboard()
            )

            # Log conversation
            await self._log_conversation(
                user_id=user_id,
                message="/start",
                response=welcome_text,
                command="start"
            )

            self._update_statistics(start_time)

        except Exception as e:
            logger.error(f"Error handling /start for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _handle_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        start_time = datetime.now()

        try:
            help_text = (
                "📋 Available Commands:\n\n"
                "/chat <message> - Direct conversation with AI\n"
                "/memory [count] - View recent memories (default: 10)\n"
                "/reflect - View daemon reflections and thoughts\n"
                "/status - System status and health information\n"
                "/help - Show this help message\n\n"
                "💡 Tips:\n"
                "• Send any message without commands for casual conversation\n"
                "• Use /chat for focused discussions\n"
                "• Check /memory regularly to understand what I remember\n"
                "• Use /reflect to see my internal thoughts and reasoning"
            )

            await self._send_message(
                chat_id=user_id,
                text=help_text,
                reply_markup=self._get_main_keyboard()
            )

            # Log conversation
            await self._log_conversation(
                user_id=user_id,
                message="/help",
                response=help_text,
                command="help"
            )

            self._update_statistics(start_time)

        except Exception as e:
            logger.error(f"Error handling /help for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _handle_chat_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /chat command with message"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        start_time = datetime.now()

        try:
            # Extract message from command
            message_text = update.message.text.replace("/chat", "", 1).strip()
            if not message_text:
                await self._send_message(
                    chat_id=user_id,
                    text="Please provide a message with the /chat command.\nExample: /chat What are your thoughts on consciousness?"
                )
                return

            # Process chat message
            await self._process_chat_message(user_id, message_text, update, context)

        except Exception as e:
            logger.error(f"Error handling /chat for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle regular text messages"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        message_text = update.message.text or ""
        start_time = datetime.now()

        try:
            # Check rate limiting
            if not await self._check_rate_limit(user_id):
                await self._send_message(
                    chat_id=user_id,
                    text="⏱️ You're sending messages too quickly. Please wait a moment before sending another message."
                )
                return

            # Process message
            await self._process_chat_message(user_id, message_text, update, context)

        except Exception as e:
            logger.error(f"Error handling message for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _process_chat_message(
        self,
        user_id: int,
        message_text: str,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Process a chat message and generate response"""
        start_time = datetime.now()

        try:
            # Update user activity
            await self.user_session_manager.update_session(user_id)

            # Get conversation context
            context_data = await self.message_handler.get_conversation_context(user_id)

            # Generate AI response
            response = await self.message_handler.generate_response(
                user_id=user_id,
                message=message_text,
                context=context_data
            )

            # Send response
            await self._send_message(chat_id=user_id, text=response)

            # Log conversation
            await self._log_conversation(
                user_id=user_id,
                message=message_text,
                response=response,
                command="chat"
            )

            self._update_statistics(start_time)

        except Exception as e:
            logger.error(f"Error processing chat message for user {user_id}: {str(e)}")
            error_response = "I apologize, but I encountered an error processing your message. Please try again."
            await self._send_message(chat_id=user_id, text=error_response)

    async def _handle_memory_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /memory command"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        start_time = datetime.now()

        try:
            # Parse arguments
            args = update.message.text.replace("/memory", "", 1).strip()
            count = 10  # default

            if args.isdigit():
                count = min(int(args), 50)  # limit to 50

            # Get memories
            memories = await memory_storage.get_memories(
                user_id=user_id,
                limit=count
            )

            if not memories:
                response_text = "No memories found. Let's create some memories through conversation!"
            else:
                # Format memories for display
                memory_lines = []
                for i, memory in enumerate(memories[:count], 1):
                    created_date = memory.created_at.strftime("%Y-%m-%d %H:%M") if memory.created_at else "Unknown"
                    importance = "⭐" * (memory.importance_score or 0)
                    memory_lines.append(
                        f"{i}. [{created_date}] {memory.memory_type}{importance}\n"
                        f"   {memory.content[:100]}{'...' if len(memory.content) > 100 else ''}"
                    )

                response_text = f"🧠 Recent Memories ({len(memories)} total):\n\n" + "\n\n".join(memory_lines)

            await self._send_message(chat_id=user_id, text=response_text)

            # Log conversation
            await self._log_conversation(
                user_id=user_id,
                message=f"/memory {args}",
                response=response_text,
                command="memory"
            )

            self._update_statistics(start_time)

        except Exception as e:
            logger.error(f"Error handling /memory for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _handle_reflect_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /reflect command"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        start_time = datetime.now()

        try:
            # Get reflection memories
            reflection_memories = await memory_storage.get_memories(
                user_id=user_id,
                memory_type="reflection",
                limit=20
            )

            if not reflection_memories:
                response_text = "No reflections available yet. Reflections are created through deep contemplation of our conversations."
            else:
                # Show recent reflections
                reflection_lines = []
                for i, memory in enumerate(reflection_memories[:10], 1):
                    created_date = memory.created_at.strftime("%Y-%m-%d %H:%M") if memory.created_at else "Unknown"
                    reflection_lines.append(
                        f"[{created_date}] {memory.content[:200]}{'...' if len(memory.content) > 200 else ''}"
                    )

                response_text = "🤔 Recent Reflections:\n\n" + "\n\n".join(reflection_lines)

            await self._send_message(chat_id=user_id, text=response_text)

            # Log conversation
            await self._log_conversation(
                user_id=user_id,
                message="/reflect",
                response=response_text,
                command="reflect"
            )

            self._update_statistics(start_time)

        except Exception as e:
            logger.error(f"Error handling /reflect for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _handle_status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command"""
        if not update.message or not update.message.from_user:
            return

        user_id = update.message.from_user.id
        start_time = datetime.now()

        try:
            # Get system statistics
            uptime = datetime.now() - self.statistics.uptime_start
            avg_response_time = self.statistics.average_response_time

            # Get user statistics
            user_stats = await memory_storage.get_memory_statistics(user_id)

            # Format status information
            status_text = (
                "📊 System Status\n\n"
                f"⏱️ Uptime: {uptime.days}d {uptime.seconds//3600}h {(uptime.seconds//60)%60}m\n"
                f"📨 Messages Processed: {self.statistics.messages_processed}\n"
                f"⚡ Avg Response Time: {avg_response_time:.2f}s\n"
                f"🧠 Your Memories: {user_stats.get('total_memories', 0)}\n"
                f"⭐ Avg Importance: {user_stats.get('average_importance', 0):.1f}\n"
                f"💬 Commands Used: {self.statistics.commands_processed}\n\n"
                "✅ System is operational"
            )

            await self._send_message(chat_id=user_id, text=status_text)

            # Log conversation
            await self._log_conversation(
                user_id=user_id,
                message="/status",
                response=status_text,
                command="status"
            )

            self._update_statistics(start_time)

        except Exception as e:
            logger.error(f"Error handling /status for user {user_id}: {str(e)}")
            await self._handle_error(update, context)

    async def _handle_error(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle errors from Telegram updates"""
        self.statistics.errors_count += 1

        error_message = f"Update {update.update_id} caused error: {context.error}"
        logger.error(error_message)
        logger.error(f"Traceback: {traceback.format_exc()}")

        # Try to notify user if possible
        try:
            if update and update.message and update.message.from_user:
                user_id = update.message.from_user.id
                await self._send_message(
                    chat_id=user_id,
                    text="⚠️ An error occurred while processing your message. Please try again."
                )
        except Exception as e:
            logger.error(f"Failed to send error message to user: {str(e)}")

    async def _send_message(self, chat_id: int, text: str, **kwargs):
        """Send a message through Telegram API"""
        try:
            if not self.bot:
                logger.debug(f"Mock message to {chat_id}: {text[:50]}...")
                return

            # Truncate if too long
            if len(text) > self.config.max_message_length:
                text = text[:self.config.max_message_length - 3] + "..."

            await self.bot.send_message(
                chat_id=chat_id,
                text=text,
                **kwargs
            )

        except BadRequest as e:
            logger.warning(f"Bad request error sending message to {chat_id}: {str(e)}")
        except (NetworkError, TimedOut) as e:
            logger.error(f"Network error sending message to {chat_id}: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error sending message to {chat_id}: {str(e)}")
            raise

    async def _check_rate_limit(self, user_id: int) -> bool:
        """Check if user is within rate limits"""
        async with self._rate_limit_lock:
            now = datetime.now()

            # Clean old entries
            if user_id not in self._rate_limit_counts:
                self._rate_limit_counts[user_id] = []

            # Remove entries outside the window
            self._rate_limit_counts[user_id] = [
                timestamp for timestamp in self._rate_limit_counts[user_id]
                if (now - timestamp).total_seconds() < self._rate_limit_window
            ]

            # Check limit
            if len(self._rate_limit_counts[user_id]) >= self.config.rate_limit_per_minute:
                self.statistics.rate_limit_hits += 1
                return False

            # Add current request
            self._rate_limit_counts[user_id].append(now)
            return True

    async def _log_conversation(
        self,
        user_id: int,
        message: str,
        response: str,
        command: Optional[str] = None
    ):
        """Log conversation to memory system"""
        try:
            metadata = {"command": command} if command else None
            await memory_storage.log_conversation(
                user_id=user_id,
                message=message,
                response=response,
                metadata=metadata
            )
        except Exception as e:
            logger.error(f"Failed to log conversation for user {user_id}: {str(e)}")

    def _get_main_keyboard(self):
        """Get main inline keyboard markup"""
        if not InlineKeyboardButton or not InlineKeyboardMarkup:
            return None

        keyboard = [
            [
                InlineKeyboardButton("💬 Chat", callback_data="chat"),
                InlineKeyboardButton("🧠 Memory", callback_data="memory")
            ],
            [
                InlineKeyboardButton("🤔 Reflect", callback_data="reflect"),
                InlineKeyboardButton("📊 Status", callback_data="status")
            ]
        ]

        return InlineKeyboardMarkup(keyboard)

    def _update_statistics(self, start_time: datetime):
        """Update bot statistics"""
        response_time = (datetime.now() - start_time).total_seconds()

        # Update rolling average
        self.statistics.response_times.append(response_time)
        if len(self.statistics.response_times) > 100:
            self.statistics.response_times.pop(0)

        self.statistics.average_response_time = (
            sum(self.statistics.response_times) / len(self.statistics.response_times)
        )

    async def _health_check_loop(self):
        """Periodic health check loop"""
        while not self._shutdown_event.is_set():
            try:
                self._last_health_check = datetime.now()

                # Check bot health
                if self.bot:
                    try:
                        await self.bot.get_me()
                    except Exception as e:
                        logger.warning(f"Bot health check failed: {str(e)}")

                # Check provider health
                await provider_manager.health_check()

                # Check memory system health
                # (Could add more comprehensive checks here)

                await asyncio.sleep(self.config.health_check_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Health check error: {str(e)}")
                await asyncio.sleep(60)  # Wait a minute before retrying

    def get_statistics(self) -> Dict[str, Any]:
        """Get current bot statistics"""
        uptime = datetime.now() - self.statistics.uptime_start

        return {
            "running": self._running,
            "messages_processed": self.statistics.messages_processed,
            "commands_processed": self.statistics.commands_processed,
            "errors_count": self.statistics.errors_count,
            "rate_limit_hits": self.statistics.rate_limit_hits,
            "average_response_time": round(self.statistics.average_response_time, 3),
            "uptime_seconds": uptime.total_seconds(),
            "uptime_formatted": f"{uptime.days}d {uptime.seconds//3600}h {(uptime.seconds//60)%60}m",
            "last_health_check": self._last_health_check.isoformat() if self._last_health_check else None,
            "active_sessions": self.user_session_manager.get_active_session_count() if self.user_session_manager else 0
        }

    async def is_healthy(self) -> bool:
        """Check if bot is healthy"""
        try:
            if not self.bot:
                return True  # Mock mode

            # Try to get bot info
            bot_info = await self.bot.get_me()
            return bot_info is not None and bot_info.username is not None

        except Exception as e:
            logger.error(f"Bot health check failed: {str(e)}")
            return False

# Global bot instance
telegram_bot_instance: Optional[TelegramBot] = None

def get_telegram_bot(config: Optional[BotConfig] = None) -> TelegramBot:
    """Get or create the global Telegram bot instance"""
    global telegram_bot_instance

    if telegram_bot_instance is None:
        if config is None:
            # Create default configuration
            config = BotConfig(
                bot_token="YOUR_BOT_TOKEN_HERE"  # This should be loaded from config
            )

        telegram_bot_instance = TelegramBot(config)

    return telegram_bot_instance

def initialize_telegram_bot(config: BotConfig) -> TelegramBot:
    """Initialize the global Telegram bot instance"""
    global telegram_bot_instance
    telegram_bot_instance = TelegramBot(config)
    return telegram_bot_instance