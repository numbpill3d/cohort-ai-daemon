"""
Main Application for Telegram Bot

This module provides a simple interface for running the Telegram bot.
It handles initialization, configuration loading, and graceful shutdown.

Usage:
    python -m bot.main --token YOUR_BOT_TOKEN
    python -m bot.main --config bot_config.json
    python -m bot.main --webhook --url https://your-domain.com/webhook
"""

import argparse
import asyncio
import logging
import signal
import sys
from typing import Optional
import os

from .telegram_bot import TelegramBot, BotConfig
from .config import BotConfiguration, ConfigurationManager, get_config_manager
from .user_session import get_user_session_manager
from .message_handler import get_message_handler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class BotApplication:
    """Main bot application with lifecycle management"""

    def __init__(self):
        self.bot: Optional[TelegramBot] = None
        self.config_manager: Optional[ConfigurationManager] = None
        self._running = False
        self._shutdown_event = asyncio.Event()

    async def initialize(self, config: BotConfiguration) -> bool:
        """Initialize the bot application"""
        try:
            # Initialize configuration manager
            self.config_manager = get_config_manager(config.config_file)

            # Save configuration if it doesn't exist
            if not os.path.exists(config.config_file):
                await self.config_manager.save_config(config)
                logger.info(f"Created default configuration file: {config.config_file}")

            # Load final configuration
            loaded_config = await self.config_manager.load_config()
            if not loaded_config.telegram.bot_token:
                logger.error("Bot token not configured")
                return False

            # Create bot instance
            self.bot = TelegramBot(loaded_config.telegram)

            # Initialize subcomponents
            await get_user_session_manager(loaded_config.session.default_timeout).start()
            get_message_handler(self.bot)

            logger.info("Bot application initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize bot application: {str(e)}")
            return False

    async def start(self) -> bool:
        """Start the bot application"""
        if not self.bot:
            logger.error("Bot not initialized")
            return False

        if self._running:
            logger.warning("Bot application already running")
            return False

        try:
            self._running = True
            self._shutdown_event.clear()

            # Start bot
            success = await self.bot.start()
            if not success:
                logger.error("Failed to start bot")
                self._running = False
                return False

            logger.info("Bot application started successfully")
            return True

        except Exception as e:
            logger.error(f"Error starting bot application: {str(e)}")
            self._running = False
            return False

    async def stop(self):
        """Stop the bot application"""
        if not self._running:
            return

        logger.info("Stopping bot application...")
        self._running = False
        self._shutdown_event.set()

        # Stop bot
        if self.bot:
            await self.bot.stop()

        # Stop subcomponents
        if self.config_manager:
            await self.config_manager.stop()

        # Stop session manager
        session_manager = get_user_session_manager()
        await session_manager.stop()

        logger.info("Bot application stopped")

    async def run(self, config: BotConfiguration) -> int:
        """Run the bot application with graceful shutdown"""
        # Setup signal handlers
        def signal_handler():
            logger.info("Received shutdown signal")
            asyncio.create_task(self.stop())

        # Register signal handlers
        if hasattr(signal, 'SIGTERM'):
            signal.signal(signal.SIGTERM, lambda s, f: signal_handler())
        if hasattr(signal, 'SIGINT'):
            signal.signal(signal.SIGINT, lambda s, f: signal_handler())

        # Initialize and start
        if not await self.initialize(config):
            return 1

        if not await self.start():
            return 1

        # Wait for shutdown
        try:
            await self._shutdown_event.wait()
        except KeyboardInterrupt:
            await self.stop()

        return 0

async def run_bot(
    token: Optional[str] = None,
    config_file: Optional[str] = None,
    webhook_url: Optional[str] = None,
    webhook_port: int = 8080,
    use_webhook: bool = False
) -> int:
    """
    Run the Telegram bot with specified configuration

    Args:
        token: Bot token (can also be set via TELEGRAM_BOT_TOKEN env var)
        config_file: Path to configuration file
        webhook_url: Webhook URL for webhook mode
        webhook_port: Port for webhook server
        use_webhook: Whether to use webhook mode

    Returns:
        Exit code (0 for success, 1 for error)
    """
    try:
        # Create configuration
        config = BotConfiguration()

        # Set bot token
        if token:
            config.telegram.bot_token = token
        elif os.getenv('TELEGRAM_BOT_TOKEN'):
            config.telegram.bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        else:
            logger.error("Bot token not provided. Use --token or set TELEGRAM_BOT_TOKEN environment variable")
            return 1

        # Configure webhook if requested
        if use_webhook:
            config.telegram.enable_webhook = True
            if webhook_url:
                config.telegram.webhook_url = webhook_url
            else:
                logger.error("Webhook URL required for webhook mode")
                return 1
            config.telegram.webhook_port = webhook_port

        # Set config file path
        if config_file:
            config.config_file = config_file

        # Create and run application
        app = BotApplication()
        return await app.run(config)

    except Exception as e:
        logger.error(f"Error running bot: {str(e)}")
        return 1

def main():
    """Main entry point for command line usage"""
    parser = argparse.ArgumentParser(description="Splicer's Cohort Telegram Bot")

    # Bot configuration
    parser.add_argument('--token', type=str, help='Bot token')
    parser.add_argument('--config', type=str, help='Configuration file path')

    # Webhook configuration
    parser.add_argument('--webhook', action='store_true', help='Use webhook mode')
    parser.add_argument('--webhook-url', type=str, help='Webhook URL')
    parser.add_argument('--webhook-port', type=int, default=8080, help='Webhook port (default: 8080)')

    # Logging
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       default='INFO', help='Log level (default: INFO)')

    # Other options
    parser.add_argument('--create-config', action='store_true',
                       help='Create default configuration file and exit')

    args = parser.parse_args()

    # Set log level
    logging.getLogger().setLevel(getattr(logging, args.log_level))

    # Create default config if requested
    if args.create_config:
        async def create_config():
            config = BotConfiguration()
            manager = ConfigurationManager(args.config or "bot_config.json")
            success = await manager.create_default_config()
            if success:
                logger.info("Default configuration created successfully")
                print("Configuration file created. Please edit it with your bot token and settings.")
                return 0
            else:
                logger.error("Failed to create configuration file")
                return 1

        return asyncio.run(create_config())

    # Run bot
    exit_code = asyncio.run(run_bot(
        token=args.token,
        config_file=args.config,
        webhook_url=args.webhook_url,
        webhook_port=args.webhook_port,
        use_webhook=args.webhook
    ))

    sys.exit(exit_code)

if __name__ == "__main__":
    main()