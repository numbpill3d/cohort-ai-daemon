"""
Unified Configuration System for Splicer Cohort Daemon

This module provides a comprehensive, unified configuration management system
that consolidates all settings for the Splicer Cohort daemon. It includes:

- Pydantic-based configuration models with validation
- Environment variable integration and overrides
- Multiple file format support (JSON/YAML/TOML)
- Hot reloading with file watchers
- Type conversion and validation
- Secure handling of sensitive data
- Configuration export/import functionality

Features:
- Hierarchical configuration system
- Runtime configuration updates
- Environment variable precedence
- Comprehensive validation
- Security features for sensitive data
- Integration with all daemon modules
"""

import os
import json
import logging
from typing import Dict, List, Any, Optional, Union
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
import asyncio
import hashlib

# Third-party imports with fallbacks
try:
    from pydantic import BaseModel, Field, validator, root_validator, SecretStr
    from pydantic_settings import BaseSettings
    PydanticAvailable = True
except ImportError:
    PydanticAvailable = False
    # Fallback definitions
    class BaseModel:
        def __init__(self, **data):
            for key, value in data.items():
                setattr(self, key, value)
        def dict(self):
            return self.__dict__
    
    class Field:
        def __init__(self, default=None, **kwargs):
            self.default = default
    
    SecretStr = str
    
    def validator(*args, **kwargs):
        def decorator(func):
            return func
        return decorator
    
    def root_validator(*args, **kwargs):
        def decorator(func):
            return func
        return decorator

try:
    import yaml
    YamlAvailable = True
except ImportError:
    YamlAvailable = False

try:
    import tomllib
    TomlAvailable = True
except ImportError:
    TomlAvailable = False

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WatchdogAvailable = True
except ImportError:
    WatchdogAvailable = False

try:
    import cryptography.fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    import base64
    CryptographyAvailable = True
except ImportError:
    CryptographyAvailable = False

logger = logging.getLogger(__name__)

# ============================================================================
# Data Models and Enums
# ============================================================================

class LogLevel(str):
    """Log level enumeration"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

class FileFormat(str):
    """Supported configuration file formats"""
    JSON = "json"
    YAML = "yaml"
    TOML = "toml"

class CompressionFormat(str):
    """Memory compression formats"""
    BRIEF = "brief"
    SUMMARY = "summary"
    DETAILED = "detailed"

class SummaryFormat(str):
    """Summary format for memory compression"""
    BRIEF = "brief"
    SUMMARY = "summary"
    DETAILED = "detailed"

# ============================================================================
# Configuration Models
# ============================================================================

class DatabaseSettings(BaseModel):
    """Database configuration settings"""
    url: SecretStr = Field(default=SecretStr("sqlite+aiosqlite:///./database.db"))
    pool_size: int = Field(default=10)
    max_overflow: int = Field(default=20)
    pool_timeout: int = Field(default=30)
    pool_recycle: int = Field(default=3600)
    echo: bool = Field(default=False)
    isolation_level: Optional[str] = Field(default=None)

class AIProviderSettings(BaseModel):
    """AI provider configuration"""
    base_url: str = Field(default="")
    api_key: Optional[SecretStr] = Field(default=None)
    model: str = Field(default="")
    max_tokens: int = Field(default=4000)
    temperature: float = Field(default=0.7)
    timeout: int = Field(default=30)
    max_retries: int = Field(default=3)
    retry_delay: float = Field(default=1.0)
    enabled: bool = Field(default=True)

class AISettings(BaseModel):
    """AI integration configuration"""
    providers: Dict[str, AIProviderSettings] = Field(default_factory=dict)
    default_provider: str = Field(default="ollama")
    ollama: AIProviderSettings = Field(default_factory=lambda: AIProviderSettings(
        base_url="http://localhost:11434",
        model="llama2",
        enabled=True
    ))
    openai: AIProviderSettings = Field(default_factory=lambda: AIProviderSettings(
        model="gpt-3.5-turbo",
        enabled=False
    ))
    claude: AIProviderSettings = Field(default_factory=lambda: AIProviderSettings(
        model="claude-3-sonnet-20240229",
        enabled=False
    ))

class TelegramBotSettings(BaseModel):
    """Telegram bot configuration"""
    bot_token: Optional[SecretStr] = Field(default=None)
    api_url: str = Field(default="https://api.telegram.org/bot")
    webhook_url: Optional[str] = Field(default=None)
    webhook_port: int = Field(default=8080)
    enable_webhook: bool = Field(default=False)
    polling_timeout: int = Field(default=30)
    max_retries: int = Field(default=3)
    retry_delay: float = Field(default=1.0)
    max_message_length: int = Field(default=4096)

class MessageHandlerSettings(BaseModel):
    """Message handler configuration"""
    max_context_messages: int = Field(default=50)
    max_context_tokens: int = Field(default=4000)
    response_max_tokens: int = Field(default=1000)
    default_temperature: float = Field(default=0.7)
    duplicate_message_window: int = Field(default=300)
    enable_spam_protection: bool = Field(default=True)

class SessionSettings(BaseModel):
    """Session management configuration"""
    default_timeout: int = Field(default=3600)
    max_sessions_per_user: int = Field(default=3)
    cleanup_interval: int = Field(default=300)
    enable_persistence: bool = Field(default=True)
    max_session_age: int = Field(default=86400)

class RateLimitSettings(BaseModel):
    """Rate limiting configuration"""
    messages_per_minute: int = Field(default=20)
    window_seconds: int = Field(default=60)
    enable_rate_limiting: bool = Field(default=True)
    burst_limit: int = Field(default=5)

class BotSettings(BaseModel):
    """Complete bot configuration"""
    telegram: TelegramBotSettings = Field(default_factory=TelegramBotSettings)
    message_handler: MessageHandlerSettings = Field(default_factory=MessageHandlerSettings)
    session: SessionSettings = Field(default_factory=SessionSettings)
    rate_limit: RateLimitSettings = Field(default_factory=RateLimitSettings)

class SchedulerSettings(BaseModel):
    """Scheduler configuration"""
    enabled: bool = Field(default=True)
    interval_minutes_min: int = Field(default=15)
    interval_minutes_max: int = Field(default=45)
    batch_size: int = Field(default=10)
    max_concurrent_decisions: int = Field(default=5)
    rate_limit_window_hours: int = Field(default=24)
    rate_limit_max_contacts: int = Field(default=3)
    enable_health_monitoring: bool = Field(default=True)
    health_check_interval_minutes: int = Field(default=30)

class MemoryCleanupSettings(BaseModel):
    """Memory cleanup configuration"""
    max_age_days: int = Field(default=30)
    min_importance_score: float = Field(default=3.0)
    max_memories_per_cleanup: int = Field(default=1000)
    auto_cleanup_enabled: bool = Field(default=True)
    cleanup_schedule: str = Field(default="0 2 * * *")

class MemoryCompressionSettings(BaseModel):
    """Memory compression configuration"""
    auto_compress_enabled: bool = Field(default=True)
    compress_after_days: int = Field(default=14)
    default_summary_format: str = Field(default="brief")
    max_compression_batch_size: int = Field(default=50)
    compression_schedule: str = Field(default="0 1 * * *")

    if PydanticAvailable:
        class Config:
            arbitrary_types_allowed = True

class MemoryReflectionSettings(BaseModel):
    """Memory reflection configuration"""
    auto_reflection_enabled: bool = Field(default=True)
    daily_reflection_time: str = Field(default="0 9 * * *")
    weekly_reflection_day: int = Field(default=1)
    milestone_threshold: int = Field(default=100)

class MemoryImportanceScoringSettings(BaseModel):
    """Memory importance scoring weights"""
    content_length_weight: float = Field(default=0.3)
    keyword_weight: float = Field(default=0.3)
    user_engagement_weight: float = Field(default=2.0)
    emotional_significance_weight: float = Field(default=2.0)
    recency_weight: float = Field(default=3.0)

class MemoryStorageSettings(BaseModel):
    """Memory storage configuration"""
    max_memory_size: int = Field(default=10000)
    batch_operation_size: int = Field(default=100)

class MemorySettings(BaseModel):
    """Complete memory configuration"""
    cleanup: MemoryCleanupSettings = Field(default_factory=MemoryCleanupSettings)
    compression: MemoryCompressionSettings = Field(default_factory=MemoryCompressionSettings)
    reflection: MemoryReflectionSettings = Field(default_factory=MemoryReflectionSettings)
    importance_scoring: MemoryImportanceScoringSettings = Field(default_factory=MemoryImportanceScoringSettings)
    storage: MemoryStorageSettings = Field(default_factory=MemoryStorageSettings)

class APISettings(BaseModel):
    """API configuration"""
    enabled: bool = Field(default=True)
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000)
    cors_origins: List[str] = Field(default_factory=lambda: ["*"])
    cors_allow_credentials: bool = Field(default=True)
    cors_allow_methods: List[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: List[str] = Field(default_factory=lambda: ["*"])
    rate_limit_requests: int = Field(default=100)
    rate_limit_window_seconds: int = Field(default=60)
    enable_cors: bool = Field(default=True)
    enable_rate_limiting: bool = Field(default=True)

class APIKeySettings(BaseModel):
    """API key configuration"""
    key_id: str = Field(...)
    key_hash: str = Field(...)
    name: str = Field(...)
    permissions: List[str] = Field(default_factory=lambda: ["read"])
    rate_limit: int = Field(default=1000)
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    last_used: Optional[str] = Field(default=None)
    is_active: bool = Field(default=True)

class SecuritySettings(BaseModel):
    """Security configuration"""
    enable_api_keys: bool = Field(default=True)
    api_keys: List[APIKeySettings] = Field(default_factory=list)
    secret_key: Optional[SecretStr] = Field(default=None)
    encryption_key: Optional[SecretStr] = Field(default=None)
    token_expiry_hours: int = Field(default=24)
    enable_audit_logging: bool = Field(default=True)
    max_login_attempts: int = Field(default=5)
    lockout_duration_minutes: int = Field(default=15)

class LoggingSettings(BaseModel):
    """Logging configuration"""
    level: str = Field(default="INFO")
    format: str = Field(default="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    file_path: Optional[str] = Field(default=None)
    max_file_size: int = Field(default=10485760)
    backup_count: int = Field(default=5)
    enable_console: bool = Field(default=True)
    enable_file: bool = Field(default=False)

    if PydanticAvailable:
        class Config:
            arbitrary_types_allowed = True

class HealthCheckSettings(BaseModel):
    """Health check configuration"""
    enabled: bool = Field(default=True)
    interval_seconds: int = Field(default=300)
    timeout_seconds: int = Field(default=30)
    retry_attempts: int = Field(default=3)
    enable_database_check: bool = Field(default=True)
    enable_ai_check: bool = Field(default=True)
    enable_memory_check: bool = Field(default=True)
    enable_scheduler_check: bool = Field(default=True)

class RuntimeSettings(BaseModel):
    """Runtime configuration settings"""
    config_file: str = Field(default="config.json")
    auto_reload: bool = Field(default=True)
    reload_interval_seconds: int = Field(default=60)
    environment: str = Field(default="development")
    debug_mode: bool = Field(default=False)

# ============================================================================
# Main Configuration Class
# ============================================================================

class SplicerConfig(BaseModel):
    """Unified configuration for Splicer Cohort daemon"""

    # Core settings
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    ai: AISettings = Field(default_factory=AISettings)
    bot: BotSettings = Field(default_factory=BotSettings)
    scheduler: SchedulerSettings = Field(default_factory=SchedulerSettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    api: APISettings = Field(default_factory=APISettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    health_check: HealthCheckSettings = Field(default_factory=HealthCheckSettings)
    runtime: RuntimeSettings = Field(default_factory=RuntimeSettings)

    if PydanticAvailable:
        class Config:
            allow_mutation = True
            json_encoders = {
                SecretStr: lambda v: v.get_secret_value() if v else None
            }

# ============================================================================
# Configuration Manager
# ============================================================================

if WatchdogAvailable:
    class ConfigFileHandler(FileSystemEventHandler):
        """File system event handler for configuration hot reloading"""

        def __init__(self, config_manager):
            self.config_manager = config_manager

        def on_modified(self, event):
            """Handle file modification events"""
            if event.src_path.endswith(self.config_manager.config_file):
                logger.info(f"Configuration file {event.src_path} modified, reloading...")
                asyncio.create_task(self.config_manager._reload_config())
else:
    class ConfigFileHandler:
        """Fallback file handler when watchdog is not available"""
        def __init__(self, config_manager):
            self.config_manager = config_manager

class ConfigurationManager:
    """Unified configuration manager with hot reloading and validation"""

    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self._config: Optional[SplicerConfig] = None
        self._last_modified: Optional[float] = None
        self._lock = asyncio.Lock()
        self._reload_task: Optional[asyncio.Task] = None
        self._running = False
        self._observer: Optional[Observer] = None
        self._file_handler: Optional[ConfigFileHandler] = None

        # Encryption setup
        if CryptographyAvailable:
            self._fernet: Optional[cryptography.fernet.Fernet] = None
            self._setup_encryption()
        else:
            self._fernet = None

    def _setup_encryption(self):
        """Setup encryption for sensitive data"""
        try:
            # Use environment variable or generate a key
            key = os.getenv('SPLICER_ENCRYPTION_KEY')
            if not key:
                # Generate a key from a password (in production, this should be properly managed)
                password = os.getenv('SPLICER_MASTER_PASSWORD', 'default-dev-password-change-in-production')
                salt = b'splicer_config_salt'
                kdf = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=32,
                    salt=salt,
                    iterations=100000,
                )
                key = base64.urlsafe_b64encode(kdf.derive(password.encode()))

            self._fernet = cryptography.fernet.Fernet(key)
        except Exception as e:
            logger.warning(f"Failed to setup encryption: {e}. Sensitive data will not be encrypted.")

    async def start(self):
        """Start configuration manager"""
        if self._running:
            return

        self._running = True

        # Load initial configuration
        await self.load_config()

        # Start auto-reload if enabled and watchdog is available
        if self._config and self._config.runtime.auto_reload and WatchdogAvailable:
            await self._start_file_watching()

        logger.info("Configuration manager started")

    async def stop(self):
        """Stop configuration manager"""
        if not self._running:
            return

        self._running = False

        # Stop file watching
        if self._observer and WatchdogAvailable:
            self._observer.stop()
            self._observer.join()

        logger.info("Configuration manager stopped")

    def _get_supported_formats(self) -> List[str]:
        """Get list of supported file extensions"""
        formats = ['.json']
        if YamlAvailable:
            formats.extend(['.yaml', '.yml'])
        if TomlAvailable:
            formats.append('.toml')
        return formats

    async def load_config(self, config_file: Optional[str] = None) -> SplicerConfig:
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
                file_config = await self._load_from_file(file_path)

                # Override with environment variables
                env_config = self._load_from_environment()

                # Merge configurations
                merged_config = self._merge_configs(file_config, env_config)

                # Create configuration object
                config = SplicerConfig(**merged_config)

                # Validate configuration
                errors = await self._validate_config(config)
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
                    self._config = SplicerConfig()
                return self._config

    async def _load_from_file(self, file_path: str) -> Dict[str, Any]:
        """Load configuration from file based on extension"""
        if not os.path.exists(file_path):
            return {}

        file_ext = Path(file_path).suffix.lower()

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                if file_ext == '.json':
                    return json.load(f)
                elif file_ext in ['.yaml', '.yml'] and YamlAvailable:
                    return yaml.safe_load(f)
                elif file_ext == '.toml' and TomlAvailable:
                    return tomllib.loads(f.read())
                else:
                    raise ConfigurationError(f"Unsupported file format: {file_ext}")
        except Exception as e:
            logger.error(f"Error loading configuration file {file_path}: {str(e)}")
            return {}

    def _load_from_environment(self) -> Dict[str, Any]:
        """Load configuration from environment variables"""
        env_config = {}

        # Database settings
        if os.getenv('DATABASE_URL'):
            env_config.setdefault('database', {})['url'] = os.getenv('DATABASE_URL')

        # AI provider settings
        if os.getenv('OLLAMA_BASE_URL'):
            env_config.setdefault('ai', {}).setdefault('ollama', {})['base_url'] = os.getenv('OLLAMA_BASE_URL')
        if os.getenv('OPENAI_API_KEY'):
            env_config.setdefault('ai', {}).setdefault('openai', {})['api_key'] = os.getenv('OPENAI_API_KEY')
        if os.getenv('ANTHROPIC_API_KEY'):
            env_config.setdefault('ai', {}).setdefault('claude', {})['api_key'] = os.getenv('ANTHROPIC_API_KEY')

        # Telegram bot settings
        if os.getenv('TELEGRAM_BOT_TOKEN'):
            env_config.setdefault('bot', {}).setdefault('telegram', {})['bot_token'] = os.getenv('TELEGRAM_BOT_TOKEN')

        # API settings
        if os.getenv('API_HOST'):
            env_config.setdefault('api', {})['host'] = os.getenv('API_HOST')
        if os.getenv('API_PORT'):
            env_config.setdefault('api', {})['port'] = int(os.getenv('API_PORT'))

        # Security settings
        if os.getenv('SECRET_KEY'):
            env_config.setdefault('security', {})['secret_key'] = os.getenv('SECRET_KEY')

        # Runtime settings
        if os.getenv('ENVIRONMENT'):
            env_config.setdefault('runtime', {})['environment'] = os.getenv('ENVIRONMENT')
        if os.getenv('DEBUG_MODE'):
            env_config.setdefault('runtime', {})['debug_mode'] = os.getenv('DEBUG_MODE').lower() == 'true'

        return env_config

    def _merge_configs(self, file_config: Dict[str, Any], env_config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge file and environment configurations with environment taking precedence"""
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

    async def _validate_config(self, config: SplicerConfig) -> List[str]:
        """Validate configuration with comprehensive checks"""
        errors = []

        try:
            # Validate bot token if bot is enabled
            if config.bot.telegram.bot_token:
                token = str(config.bot.telegram.bot_token)
                if token != "***masked***" and not token.startswith(('123456:ABC-', '123456789:ABC-')):
                    errors.append("Invalid Telegram bot token format")

            # Validate API keys
            if config.security.enable_api_keys and not config.security.api_keys:
                errors.append("API keys are enabled but no keys are configured")

            # Validate AI providers
            if config.ai.default_provider not in config.ai.providers and config.ai.default_provider not in ['ollama', 'openai', 'claude']:
                errors.append(f"Default AI provider '{config.ai.default_provider}' is not configured")

            # Validate database URL format
            if config.database.url:
                url = config.database.url.get_secret_value() if hasattr(config.database.url, 'get_secret_value') else str(config.database.url)
                if url != "***masked***" and not any(url.startswith(prefix) for prefix in ['sqlite://', 'postgresql://', 'mysql://', 'sqlite+aiosqlite://', 'sqlite:///']):
                    errors.append(f"Invalid database URL format: {url}")

        except Exception as e:
            errors.append(f"Configuration validation error: {str(e)}")

        return errors

    async def save_config(self, config: SplicerConfig, config_file: Optional[str] = None) -> bool:
        """Save configuration to file"""
        file_path = config_file or self.config_file

        try:
            # Convert to dictionary (with sensitive data handling)
            config_dict = config.dict() if hasattr(config, 'dict') else config.__dict__

            # Mask sensitive data for export
            config_dict = self._mask_sensitive_data(config_dict)

            # Write to file atomically
            file_ext = Path(file_path).suffix.lower()
            temp_file = f"{file_path}.tmp"

            with open(temp_file, 'w', encoding='utf-8') as f:
                if file_ext == '.json':
                    json.dump(config_dict, f, indent=2, ensure_ascii=False)
                elif file_ext in ['.yaml', '.yml'] and YamlAvailable:
                    yaml.dump(config_dict, f, default_flow_style=False)
                else:
                    raise ConfigurationError(f"Unsupported file format for saving: {file_ext}")

            # Atomic move
            if os.name == 'nt':  # Windows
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

    def _mask_sensitive_data(self, config_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Mask sensitive data for export/logging"""
        # Create a copy to avoid modifying the original
        masked = json.loads(json.dumps(config_dict))

        # Mask bot tokens
        if 'bot' in masked and 'telegram' in masked['bot'] and 'bot_token' in masked['bot']['telegram']:
            if masked['bot']['telegram']['bot_token']:
                masked['bot']['telegram']['bot_token'] = "***masked***"

        # Mask API keys
        if 'ai' in masked and 'providers' in masked['ai']:
            for provider_name, provider_config in masked['ai']['providers'].items():
                if 'api_key' in provider_config and provider_config['api_key']:
                    provider_config['api_key'] = "***masked***"

        # Mask database URLs
        if 'database' in masked and 'url' in masked['database']:
            if masked['database']['url']:
                masked['database']['url'] = "***masked***"

        # Mask security keys
        if 'security' in masked:
            for key in ['secret_key', 'encryption_key']:
                if key in masked['security'] and masked['security'][key]:
                    masked['security'][key] = "***masked***"

        return masked

    async def update_config(self, updates: Dict[str, Any]) -> bool:
        """Update configuration with partial changes"""
        if not self._config:
            await self.load_config()

        if not self._config:
            return False

        try:
            # Apply updates to current config
            config_dict = self._config.dict() if hasattr(self._config, 'dict') else self._config.__dict__

            def deep_update(base: Dict, update: Dict):
                """Recursively update nested dictionary"""
                for key, value in update.items():
                    if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                        deep_update(base[key], value)
                    else:
                        base[key] = value

            deep_update(config_dict, updates)

            # Create new config object
            new_config = SplicerConfig(**config_dict)

            # Validate
            errors = await self._validate_config(new_config)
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

    async def _start_file_watching(self):
        """Start file system watching for hot reloading"""
        if not WatchdogAvailable:
            logger.warning("Watchdog not available, hot reloading disabled")
            return

        try:
            from watchdog.observers import Observer
            from watchdog.events import FileSystemEventHandler

            self._file_handler = ConfigFileHandler(self)
            self._observer = Observer()
            self._observer.schedule(self._file_handler, path=os.path.dirname(self.config_file) or '.', recursive=False)
            self._observer.start()

            logger.info(f"Started watching configuration file: {self.config_file}")
        except Exception as e:
            logger.warning(f"Failed to start file watching: {e}")

    async def _reload_config(self):
        """Reload configuration from file"""
        try:
            await self.load_config()
            logger.info("Configuration reloaded successfully")
        except Exception as e:
            logger.error(f"Failed to reload configuration: {str(e)}")

    def get_config(self) -> Optional[SplicerConfig]:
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

    async def export_config(self, file_path: Optional[str] = None, include_sensitive: bool = False) -> bool:
        """Export configuration to file"""
        if not self._config:
            await self.load_config()

        if not self._config:
            return False

        export_path = file_path or f"config_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        try:
            config_dict = self._config.dict() if hasattr(self._config, 'dict') else self._config.__dict__

            if not include_sensitive:
                config_dict = self._mask_sensitive_data(config_dict)

            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(config_dict, f, indent=2, ensure_ascii=False)

            logger.info(f"Configuration exported to {export_path}")
            return True

        except Exception as e:
            logger.error(f"Error exporting configuration: {str(e)}")
            return False

    async def import_config(self, file_path: str) -> bool:
        """Import configuration from file"""
        try:
            imported_config = await self._load_from_file(file_path)
            new_config = SplicerConfig(**imported_config)

            # Validate
            errors = await self._validate_config(new_config)
            if errors:
                logger.error(f"Imported configuration validation failed: {'; '.join(errors)}")
                return False

            # Update current config
            self._config = new_config
            await self.save_config(new_config)

            logger.info(f"Configuration imported successfully from {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error importing configuration: {str(e)}")
            return False

    async def create_default_config(self, file_path: Optional[str] = None) -> bool:
        """Create a default configuration file"""
        file_path = file_path or self.config_file

        try:
            default_config = SplicerConfig()
            return await self.save_config(default_config, file_path)

        except Exception as e:
            logger.error(f"Error creating default configuration: {str(e)}")
            return False

    def encrypt_sensitive_data(self, data: str) -> str:
        """Encrypt sensitive data"""
        if not self._fernet:
            return data
        try:
            return self._fernet.encrypt(data.encode()).decode()
        except Exception as e:
            logger.warning(f"Failed to encrypt data: {e}")
            return data

    def decrypt_sensitive_data(self, encrypted_data: str) -> str:
        """Decrypt sensitive data"""
        if not self._fernet:
            return encrypted_data
        try:
            return self._fernet.decrypt(encrypted_data.encode()).decode()
        except Exception as e:
            logger.warning(f"Failed to decrypt data: {e}")
            return encrypted_data

# ============================================================================
# Exceptions
# ============================================================================

class ConfigurationError(Exception):
    """Configuration-related errors"""
    pass

# ============================================================================
# Global Configuration Manager
# ============================================================================

_config_manager: Optional[ConfigurationManager] = None

def get_config_manager(config_file: str = "config.json") -> ConfigurationManager:
    """Get or create global configuration manager"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigurationManager(config_file)
    return _config_manager

def initialize_config_manager(config_file: str = "config.json") -> ConfigurationManager:
    """Initialize global configuration manager"""
    global _config_manager
    _config_manager = ConfigurationManager(config_file)
    return _config_manager

# ============================================================================
# Convenience Functions
# ============================================================================

async def get_splicer_config() -> Optional[SplicerConfig]:
    """Get current Splicer configuration"""
    manager = get_config_manager()
    return manager.get_config()

async def load_splicer_config(config_file: str = "config.json") -> SplicerConfig:
    """Load Splicer configuration"""
    manager = get_config_manager(config_file)
    return await manager.load_config()

async def update_splicer_config(updates: Dict[str, Any]) -> bool:
    """Update Splicer configuration"""
    manager = get_config_manager()
    return await manager.update_config(updates)

# ============================================================================
# Configuration Health Checks
# ============================================================================

async def check_config_health() -> Dict[str, Any]:
    """Check configuration health and return status"""
    try:
        manager = get_config_manager()
        config = await manager.get_config()

        if not config:
            return {
                "status": "error",
                "message": "Configuration not loaded",
                "details": {}
            }

        health_details = {
            "database_configured": bool(config.database.url and str(config.database.url) != "***masked***"),
            "ai_providers_configured": len([p for p in [config.ai.ollama, config.ai.openai, config.ai.claude] if p.enabled]) > 0,
            "bot_token_configured": bool(config.bot.telegram.bot_token and str(config.bot.telegram.bot_token) != "***masked***"),
            "api_enabled": config.api.enabled,
            "security_enabled": config.security.enable_api_keys,
            "logging_configured": config.logging.enable_console or config.logging.enable_file,
            "health_checks_enabled": config.health_check.enabled,
            "auto_reload_enabled": config.runtime.auto_reload,
            "environment": config.runtime.environment
        }

        all_healthy = all(health_details.values())

        return {
            "status": "healthy" if all_healthy else "warning",
            "message": "Configuration is healthy" if all_healthy else "Configuration has some issues",
            "details": health_details,
            "last_loaded": datetime.now().isoformat()
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Configuration health check failed: {str(e)}",
            "details": {},
            "last_checked": datetime.now().isoformat()
        }

# ============================================================================
# Migration and Compatibility
# ============================================================================

async def migrate_legacy_configs() -> bool:
    """Migrate legacy configuration files to unified format"""
    try:
        manager = get_config_manager()
        config = await manager.get_config() or SplicerConfig()

        # Migrate bot config
        if os.path.exists("bot_config.json"):
            with open("bot_config.json", 'r') as f:
                bot_config = json.load(f)
            config.bot = BotSettings(**bot_config)
            logger.info("Migrated bot configuration")

        # Migrate API config
        if os.path.exists("api_config.json"):
            with open("api_config.json", 'r') as f:
                api_config = json.load(f)
            if "api_keys" in api_config:
                config.security.api_keys = [APIKeySettings(**key) for key in api_config["api_keys"]]
            logger.info("Migrated API configuration")

        # Migrate memory config
        if os.path.exists("memory_config.json"):
            with open("memory_config.json", 'r') as f:
                memory_config = json.load(f)
            config.memory = MemorySettings(**memory_config)
            logger.info("Migrated memory configuration")

        # Save unified config
        await manager.save_config(config)

        # Backup legacy files
        for legacy_file in ["bot_config.json", "api_config.json", "memory_config.json"]:
            if os.path.exists(legacy_file):
                os.rename(legacy_file, f"{legacy_file}.backup")
                logger.info(f"Backed up legacy config: {legacy_file}")

        logger.info("Legacy configuration migration completed")
        return True

    except Exception as e:
        logger.error(f"Legacy configuration migration failed: {str(e)}")
        return False