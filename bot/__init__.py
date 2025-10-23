"""
Telegram Bot Package for Splicer's Cohort Daemon

This package provides a complete Telegram bot implementation with:
- Async message handling and AI integration
- Memory system integration for conversation logging
- User session management and authentication
- Command processing and response generation
- Rate limiting and anti-abuse protection
- Webhook and polling deployment support

Main Components:
- telegram_bot: Main bot implementation
- message_handler: Message processing and AI responses
- user_session: Session management and user preferences
- config: Configuration management system

Usage:
    from bot import initialize_bot, get_bot

    # Initialize with configuration
    config = BotConfiguration()
    config.telegram.bot_token = "YOUR_BOT_TOKEN"

    # Start the bot
    bot = initialize_bot(config)
    await bot.start()

    # Or use the simple interface
    from bot.main import run_bot

    await run_bot("YOUR_BOT_TOKEN")
"""

from .telegram_bot import TelegramBot, BotConfig, get_telegram_bot, initialize_telegram_bot
from .message_handler import MessageHandler, get_message_handler, initialize_message_handler
from .user_session import UserSessionManager, get_user_session_manager, initialize_user_session_manager
from .config import (
    BotConfiguration, ConfigurationManager,
    get_config_manager, initialize_config_manager,
    load_bot_config, get_bot_config
)

__version__ = "1.0.0"
__all__ = [
    # Main classes
    "TelegramBot",
    "BotConfig",
    "MessageHandler",
    "UserSessionManager",
    "BotConfiguration",
    "ConfigurationManager",

    # Convenience functions
    "get_telegram_bot",
    "initialize_telegram_bot",
    "get_message_handler",
    "initialize_message_handler",
    "get_user_session_manager",
    "initialize_user_session_manager",
    "get_config_manager",
    "initialize_config_manager",
    "load_bot_config",
    "get_bot_config",
]

# Package-level convenience function
async def initialize_bot(config_or_token: BotConfiguration | str) -> TelegramBot:
    """Initialize and return a configured Telegram bot"""
    if isinstance(config_or_token, str):
        # Simple token-based initialization
        config = BotConfiguration()
        config.telegram.bot_token = config_or_token
        return initialize_telegram_bot(config)
    else:
        # Full configuration
        return initialize_telegram_bot(config_or_token)

def get_bot() -> TelegramBot:
    """Get the global bot instance"""
    return get_telegram_bot()