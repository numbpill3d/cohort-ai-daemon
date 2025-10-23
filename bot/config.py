"""
Configuration System for Telegram Bot

This module provides configuration management for the Telegram bot including:
- Environment variable handling
- Configuration file management
- Validation and defaults
- Integration with other systems
- Runtime configuration updates

Features:
- Hierarchical configuration system
- Environment variable integration
- Configuration validation
- Hot reloading capability
- Comprehensive logging
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from pathlib import Path
import asyncio
from datetime import datetime

# Configure logging
logger = logging.getLogger(__name__)

@dataclass
class TelegramBotConfig:
    """Telegram bot configuration"""
    bot_token: str = ""
    api_url: str = "https://api.telegram.org/bot"
    webhook_url: Optional[str] = None
    webhook_port: int = 8080
    enable_webhook: bool = False
    polling_timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0

@dataclass
class MessageHandlerConfig:
    """Message handler configuration"""
    max_context_messages: int = 50
    max_context_tokens: int = 4000
    response_max_tokens: int = 1000
    default_temperature: float = 0.7
    duplicate_message_window: int = 300  # seconds
    enable_spam_protection: bool = True

@dataclass
class SessionConfig:
    """Session management configuration"""
    default_timeout: int = 3600  # seconds
    max_sessions_per_user: int = 3
    cleanup_interval: int = 300  # seconds
    enable_persistence: bool = True
    max_session_age: int = 86400  # seconds

@dataclass
class RateLimitConfig:
    """Rate limiting configuration"""
    messages_per_minute: int = 20
    window_seconds: int = 60
    enable_rate_limiting: bool = True
    burst_limit: int = 5

@dataclass
class LoggingConfig:
    """Logging configuration"""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_path: Optional[str] = None
    max_file_size: int = 10485760  # 10MB
    backup_count: int = 5

@dataclass
class HealthCheckConfig:
    """Health check configuration"""
    enabled: bool = True
    interval: int = 300  # seconds
    timeout: int = 30  # seconds
    retry_attempts: int = 3

@dataclass
class IntegrationConfig:
    """External integrations configuration"""
    memory_enabled: bool = True
    ai_enabled: bool = True
    scheduler_enabled: bool = True
    database_url: Optional[str] = None

@dataclass
class BotConfiguration:
    """Complete bot configuration"""
    telegram: TelegramBotConfig = field(default_factory=TelegramBotConfig)
    message_handler: MessageHandlerConfig = field(default_factory=MessageHandlerConfig)
    session: SessionConfig = field(default_factory=SessionConfig)
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    health_check: HealthCheckConfig = field(default_factory=HealthCheckConfig)
    integrations: IntegrationConfig = field(default_factory=IntegrationConfig)

    # Runtime settings
    config_file: str = "bot_config.json"
    auto_reload: bool = True
    reload_interval: int = 60  # seconds

class ConfigurationError(Exception):
    """Configuration-related errors"""
    pass

class ConfigurationValidator:
    """Validates configuration settings"""

    @staticmethod
    def validate_bot_config(config: BotConfiguration) -> List[str]:
        """Validate complete bot configuration"""
        errors = []

        # Validate Telegram config
        if not config.telegram.bot_token:
            errors.append("Bot token is required")

        if config.telegram.enable_webhook and not config.telegram.webhook_url:
            errors.append("Webhook URL is required when webhooks are enabled")

        if config.telegram.webhook_port < 1 or config.telegram.webhook_port > 65535:
            errors.append("Webhook port must be between 1 and 65535")

        # Validate message handler config
        if config.message_handler.max_context_messages < 1:
            errors.append("Max context messages must be positive")

        if config.message_handler.default_temperature < 0 or config.message_handler.default_temperature > 2:
            errors.append("Temperature must be between 0 and 2")

        # Validate session config
        if config.session.default_timeout < 60:
            errors.append("Session timeout must be at least 60 seconds")

        # Validate rate limiting
        if config.rate_limit.messages_per_minute < 1:
            errors.append("Rate limit must allow at least 1 message per minute")

        return errors

class ConfigurationManager:
    """Manages bot configuration with async support"""

    def __init__(self, config_file: str = "bot_config.json"):
        self.config_file = config_file
        self._config: Optional[BotConfiguration] = None
        self._last_modified: Optional[float] = None
        self._lock = asyncio.Lock()
        self._reload_task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self):
        """Start configuration manager"""
        if self._running:
            return

        self._running = True

        # Load initial configuration
        await self.load_config()

        # Start auto-reload if enabled
        if self._config and self._config.auto_reload:
            self._reload_task = asyncio.create_task(self._auto_reload_loop())

        logger.info("Configuration manager started")

    async def stop(self):
        """Stop configuration manager"""
        if not self._running:
            return

        self._running = False

        # Stop reload task
        if self._reload_task:
            self._reload_task.cancel()
            try:
                await self._reload_task
            except asyncio.CancelledError:
                pass

        logger.info("Configuration manager stopped")

    async def load_config(self, config_file: Optional[str] = None) -> BotConfiguration:
        """Load configuration from file and environment"""
        file_path = config_file or self.config_file

        async with self._lock:
            try:
                # Check if file exists and get modification time
                if os.path.exists(file_path):
                    current_modified = os.path.getmtime(file_path)
                else:
                    current_modified = 0

                # Check if we need to reload
                if (self._config and self._last_modified and
                    current_modified <= self._last_modified):
                    return self._config

                # Load from file
                file_config = {}
                if os.path.exists(file_path):
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            file_config = json.load(f)
                    except json.JSONDecodeError as e:
                        logger.error(f"Invalid JSON in config file {file_path}: {str(e)}")
                        file_config = {}

                # Override with environment variables
                env_config = self._load_from_environment()

                # Merge configurations
                merged_config = self._merge_configs(file_config, env_config)

                # Create configuration object
                config = self._create_config_object(merged_config)

                # Validate configuration
                errors = ConfigurationValidator.validate_bot_config(config)
                if errors:
                    raise ConfigurationError(f"Configuration validation failed: {'; '.join(errors)}")

                # Update state
                self._config = config
                self._last_modified = current_modified

                logger.info(f"Configuration loaded successfully from {file_path}")
                return config

            except Exception as e:
                logger.error(f"Error loading configuration: {str(e)}")
                # Return default configuration on error
                if not self._config:
                    self._config = BotConfiguration()
                return self._config

    def _load_from_environment(self) -> Dict[str, Any]:
        """Load configuration from environment variables"""
        env_config = {}

        # Telegram settings
        if os.getenv('TELEGRAM_BOT_TOKEN'):
            env_config.setdefault('telegram', {})['bot_token'] = os.getenv('TELEGRAM_BOT_TOKEN')

        if os.getenv('TELEGRAM_WEBHOOK_URL'):
            env_config.setdefault('telegram', {})['webhook_url'] = os.getenv('TELEGRAM_WEBHOOK_URL')

        if os.getenv('TELEGRAM_WEBHOOK_PORT'):
            env_config.setdefault('telegram', {})['webhook_port'] = int(os.getenv('TELEGRAM_WEBHOOK_PORT'))

        # Integration settings
        if os.getenv('DATABASE_URL'):
            env_config.setdefault('integrations', {})['database_url'] = os.getenv('DATABASE_URL')

        # Logging settings
        if os.getenv('LOG_LEVEL'):
            env_config.setdefault('logging', {})['level'] = os.getenv('LOG_LEVEL')

        # Rate limiting
        if os.getenv('RATE_LIMIT_PER_MINUTE'):
            env_config.setdefault('rate_limit', {})['messages_per_minute'] = int(os.getenv('RATE_LIMIT_PER_MINUTE'))

        return env_config

    def _merge_configs(self, file_config: Dict[str, Any], env_config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge file and environment configurations"""
        merged = json.loads(json.dumps(file_config))  # Deep copy

        def deep_update(base: Dict, update: Dict):
            """Recursively update nested dictionary"""
            for key, value in update.items():
                if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                    deep_update(base[key], value)
                else:
                    base[key] = value

        deep_update(merged, env_config)
        return merged

    def _create_config_object(self, config_dict: Dict[str, Any]) -> BotConfiguration:
        """Create configuration object from dictionary"""
        try:
            # Extract sections
            telegram_data = config_dict.get('telegram', {})
            message_handler_data = config_dict.get('message_handler', {})
            session_data = config_dict.get('session', {})
            rate_limit_data = config_dict.get('rate_limit', {})
            logging_data = config_dict.get('logging', {})
            health_check_data = config_dict.get('health_check', {})
            integrations_data = config_dict.get('integrations', {})

            # Create config objects
            telegram_config = TelegramBotConfig(**telegram_data)
            message_handler_config = MessageHandlerConfig(**message_handler_data)
            session_config = SessionConfig(**session_data)
            rate_limit_config = RateLimitConfig(**rate_limit_data)
            logging_config = LoggingConfig(**logging_data)
            health_check_config = HealthCheckConfig(**health_check_data)
            integrations_config = IntegrationConfig(**integrations_data)

            return BotConfiguration(
                telegram=telegram_config,
                message_handler=message_handler_config,
                session=session_config,
                rate_limit=rate_limit_config,
                logging=logging_config,
                health_check=health_check_config,
                integrations=integrations_config
            )

        except Exception as e:
            logger.error(f"Error creating configuration object: {str(e)}")
            return BotConfiguration()

    async def save_config(self, config: BotConfiguration, config_file: Optional[str] = None) -> bool:
        """Save configuration to file"""
        file_path = config_file or self.config_file

        try:
            # Convert to dictionary
            config_dict = {
                'telegram': {
                    'bot_token': config.telegram.bot_token,
                    'api_url': config.telegram.api_url,
                    'webhook_url': config.telegram.webhook_url,
                    'webhook_port': config.telegram.webhook_port,
                    'enable_webhook': config.telegram.enable_webhook,
                    'polling_timeout': config.telegram.polling_timeout,
                    'max_retries': config.telegram.max_retries,
                    'retry_delay': config.telegram.retry_delay
                },
                'message_handler': {
                    'max_context_messages': config.message_handler.max_context_messages,
                    'max_context_tokens': config.message_handler.max_context_tokens,
                    'response_max_tokens': config.message_handler.response_max_tokens,
                    'default_temperature': config.message_handler.default_temperature,
                    'duplicate_message_window': config.message_handler.duplicate_message_window,
                    'enable_spam_protection': config.message_handler.enable_spam_protection
                },
                'session': {
                    'default_timeout': config.session.default_timeout,
                    'max_sessions_per_user': config.session.max_sessions_per_user,
                    'cleanup_interval': config.session.cleanup_interval,
                    'enable_persistence': config.session.enable_persistence,
                    'max_session_age': config.session.max_session_age
                },
                'rate_limit': {
                    'messages_per_minute': config.rate_limit.messages_per_minute,
                    'window_seconds': config.rate_limit.window_seconds,
                    'enable_rate_limiting': config.rate_limit.enable_rate_limiting,
                    'burst_limit': config.rate_limit.burst_limit
                },
                'logging': {
                    'level': config.logging.level,
                    'format': config.logging.format,
                    'file_path': config.logging.file_path,
                    'max_file_size': config.logging.max_file_size,
                    'backup_count': config.logging.backup_count
                },
                'health_check': {
                    'enabled': config.health_check.enabled,
                    'interval': config.health_check.interval,
                    'timeout': config.health_check.timeout,
                    'retry_attempts': config.health_check.retry_attempts
                },
                'integrations': {
                    'memory_enabled': config.integrations.memory_enabled,
                    'ai_enabled': config.integrations.ai_enabled,
                    'scheduler_enabled': config.integrations.scheduler_enabled,
                    'database_url': config.integrations.database_url
                }
            }

            # Write to file atomically
            temp_file = f"{file_path}.tmp"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(config_dict, f, indent=2, ensure_ascii=False)

            # Atomic move
            if os.name == 'nt':  # Windows
                # On Windows, we need to remove the target file first
                try:
                    os.remove(file_path)
                except FileNotFoundError:
                    pass
                os.rename(temp_file, file_path)
            else:  # Unix-like
                os.rename(temp_file, file_path)

            logger.info(f"Configuration saved to {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error saving configuration: {str(e)}")
            return False

    async def update_config(self, updates: Dict[str, Any]) -> bool:
        """Update configuration with partial changes"""
        if not self._config:
            await self.load_config()

        if not self._config:
            return False

        try:
            # Apply updates to current config
            config_dict = self._config_to_dict(self._config)

            def deep_update(base: Dict, update: Dict):
                """Recursively update nested dictionary"""
                for key, value in update.items():
                    if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                        deep_update(base[key], value)
                    else:
                        base[key] = value

            deep_update(config_dict, updates)

            # Create new config object
            new_config = self._create_config_object(config_dict)

            # Validate
            errors = ConfigurationValidator.validate_bot_config(new_config)
            if errors:
                logger.error(f"Configuration validation failed: {'; '.join(errors)}")
                return False

            # Update
            self._config = new_config

            # Save to file
            await self.save_config(new_config)

            logger.info("Configuration updated successfully")
            return True

        except Exception as e:
            logger.error(f"Error updating configuration: {str(e)}")
            return False

    def _config_to_dict(self, config: BotConfiguration) -> Dict[str, Any]:
        """Convert configuration object to dictionary"""
        return {
            'telegram': {
                'bot_token': config.telegram.bot_token,
                'api_url': config.telegram.api_url,
                'webhook_url': config.telegram.webhook_url,
                'webhook_port': config.telegram.webhook_port,
                'enable_webhook': config.telegram.enable_webhook,
                'polling_timeout': config.telegram.polling_timeout,
                'max_retries': config.telegram.max_retries,
                'retry_delay': config.telegram.retry_delay
            },
            'message_handler': {
                'max_context_messages': config.message_handler.max_context_messages,
                'max_context_tokens': config.message_handler.max_context_tokens,
                'response_max_tokens': config.message_handler.response_max_tokens,
                'default_temperature': config.message_handler.default_temperature,
                'duplicate_message_window': config.message_handler.duplicate_message_window,
                'enable_spam_protection': config.message_handler.enable_spam_protection
            },
            'session': {
                'default_timeout': config.session.default_timeout,
                'max_sessions_per_user': config.session.max_sessions_per_user,
                'cleanup_interval': config.session.cleanup_interval,
                'enable_persistence': config.session.enable_persistence,
                'max_session_age': config.session.max_session_age
            },
            'rate_limit': {
                'messages_per_minute': config.rate_limit.messages_per_minute,
                'window_seconds': config.rate_limit.window_seconds,
                'enable_rate_limiting': config.rate_limit.enable_rate_limiting,
                'burst_limit': config.rate_limit.burst_limit
            },
            'logging': {
                'level': config.logging.level,
                'format': config.logging.format,
                'file_path': config.logging.file_path,
                'max_file_size': config.logging.max_file_size,
                'backup_count': config.logging.backup_count
            },
            'health_check': {
                'enabled': config.health_check.enabled,
                'interval': config.health_check.interval,
                'timeout': config.health_check.timeout,
                'retry_attempts': config.health_check.retry_attempts
            },
            'integrations': {
                'memory_enabled': config.integrations.memory_enabled,
                'ai_enabled': config.integrations.ai_enabled,
                'scheduler_enabled': config.integrations.scheduler_enabled,
                'database_url': config.integrations.database_url
            }
        }

    async def _auto_reload_loop(self):
        """Auto-reload configuration loop"""
        while self._running:
            try:
                await asyncio.sleep(self._config.reload_interval if self._config else 60)
                await self.load_config()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in auto-reload loop: {str(e)}")
                await asyncio.sleep(60)

    def get_config(self) -> Optional[BotConfiguration]:
        """Get current configuration"""
        return self._config

    async def get_config_value(self, path: str) -> Any:
        """Get a specific configuration value using dot notation"""
        if not self._config:
            await self.load_config()

        if not self._config:
            return None

        # Navigate through the configuration object
        parts = path.split('.')
        current = self._config

        try:
            for part in parts:
                if hasattr(current, part):
                    current = getattr(current, part)
                else:
                    return None
            return current
        except Exception:
            return None

    async def create_default_config(self, file_path: Optional[str] = None) -> bool:
        """Create a default configuration file"""
        file_path = file_path or self.config_file

        try:
            default_config = BotConfiguration()
            return await self.save_config(default_config, file_path)

        except Exception as e:
            logger.error(f"Error creating default configuration: {str(e)}")
            return False

# Global configuration manager
config_manager: Optional[ConfigurationManager] = None

def get_config_manager(config_file: str = "bot_config.json") -> ConfigurationManager:
    """Get or create global configuration manager"""
    global config_manager
    if config_manager is None:
        config_manager = ConfigurationManager(config_file)
    return config_manager

def initialize_config_manager(config_file: str = "bot_config.json") -> ConfigurationManager:
    """Initialize global configuration manager"""
    global config_manager
    config_manager = ConfigurationManager(config_file)
    return config_manager

# Convenience functions for quick access
async def get_bot_config() -> Optional[BotConfiguration]:
    """Get current bot configuration"""
    manager = get_config_manager()
    return manager.get_config()

async def load_bot_config(config_file: str = "bot_config.json") -> BotConfiguration:
    """Load bot configuration"""
    manager = get_config_manager(config_file)
    return await manager.load_config()