"""
Configuration Validation System for Splicer Cohort Daemon

This module provides comprehensive validation for the unified configuration system,
including schema validation, constraint checking, business rules validation,
and security validation for sensitive configuration data.

Features:
- Pydantic-based schema validation
- Constraint and business rules validation
- Security validation for sensitive fields
- Configuration completeness checks
- Helpful error messages for misconfigurations
- Integration with the unified configuration system
"""

import re
import os
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class ValidationError(Exception):
    """Validation error with detailed information"""
    def __init__(self, field: str, message: str, severity: str = "error"):
        self.field = field
        self.message = message
        self.severity = severity  # "error", "warning", "info"
        super().__init__(f"{field}: {message}")

class ConfigurationValidator:
    """Comprehensive configuration validator"""

    def __init__(self):
        self.errors: List[ValidationError] = []
        self.warnings: List[ValidationError] = []
        self.infos: List[ValidationError] = []

    def validate_config(self, config: Any) -> Tuple[bool, List[ValidationError], List[ValidationError], List[ValidationError]]:
        """
        Validate complete configuration

        Returns:
            Tuple of (is_valid, errors, warnings, infos)
        """
        # Clear previous results
        self.errors.clear()
        self.warnings.clear()
        self.infos.clear()

        try:
            # Convert config to dict if it's an object
            config_dict = config.dict() if hasattr(config, 'dict') else config.__dict__ if hasattr(config, '__dict__') else config

            # Run all validation checks
            self._validate_database_config(config_dict.get('database', {}))
            self._validate_ai_config(config_dict.get('ai', {}))
            self._validate_bot_config(config_dict.get('bot', {}))
            self._validate_scheduler_config(config_dict.get('scheduler', {}))
            self._validate_memory_config(config_dict.get('memory', {}))
            self._validate_api_config(config_dict.get('api', {}))
            self._validate_security_config(config_dict.get('security', {}))
            self._validate_logging_config(config_dict.get('logging', {}))
            self._validate_health_check_config(config_dict.get('health_check', {}))
            self._validate_runtime_config(config_dict.get('runtime', {}))

            # Cross-component validation
            self._validate_cross_component_rules(config_dict)

        except Exception as e:
            self.errors.append(ValidationError("general", f"Validation failed with exception: {str(e)}"))

        # Return validation results
        is_valid = len(self.errors) == 0
        return is_valid, self.errors, self.warnings, self.infos

    def _validate_database_config(self, db_config: Dict[str, Any]):
        """Validate database configuration"""
        try:
            # URL validation
            url = db_config.get('url', '')
            if isinstance(url, dict) and 'url' in url:
                url = url['url']  # Handle SecretStr structure

            if url and url != "***masked***":
                # Check URL format
                valid_prefixes = ['sqlite://', 'postgresql://', 'mysql://', 'sqlite+aiosqlite://']
                if not any(url.startswith(prefix) for prefix in valid_prefixes):
                    self.errors.append(ValidationError(
                        "database.url",
                        f"Invalid database URL format. Must start with one of: {', '.join(valid_prefixes)}"
                    ))

                # SQLite file check
                if url.startswith('sqlite:///') or url.startswith('sqlite+aiosqlite:///'):
                    db_path = url.replace('sqlite:///', '').replace('sqlite+aiosqlite:///', '').split('?')[0]
                    if db_path != ':memory:' and not db_path.startswith('/'):
                        # Relative path - check if directory exists
                        db_dir = os.path.dirname(os.path.abspath(db_path))
                        if not os.path.exists(db_dir):
                            self.warnings.append(ValidationError(
                                "database.url",
                                f"Database directory does not exist: {db_dir}",
                                "warning"
                            ))

            # Pool size validation
            pool_size = db_config.get('pool_size', 10)
            if not isinstance(pool_size, int) or pool_size < 1 or pool_size > 100:
                self.errors.append(ValidationError(
                    "database.pool_size",
                    "Pool size must be an integer between 1 and 100"
                ))

            # Connection timeout validation
            timeout = db_config.get('pool_timeout', 30)
            if not isinstance(timeout, int) or timeout < 5 or timeout > 300:
                self.errors.append(ValidationError(
                    "database.pool_timeout",
                    "Pool timeout must be an integer between 5 and 300 seconds"
                ))

        except Exception as e:
            self.errors.append(ValidationError("database", f"Database validation failed: {str(e)}"))

    def _validate_ai_config(self, ai_config: Dict[str, Any]):
        """Validate AI configuration"""
        try:
            # Default provider validation
            default_provider = ai_config.get('default_provider', 'ollama')
            available_providers = ['ollama', 'openai', 'claude']
            providers_config = ai_config.get('providers', {})

            if default_provider not in available_providers and default_provider not in providers_config:
                self.errors.append(ValidationError(
                    "ai.default_provider",
                    f"Default provider '{default_provider}' not found in configured providers"
                ))

            # Provider-specific validation
            for provider_name in ['ollama', 'openai', 'claude']:
                provider_config = ai_config.get(provider_name, {})

                if provider_config.get('enabled', False):
                    # Base URL validation for Ollama
                    if provider_name == 'ollama':
                        base_url = provider_config.get('base_url', '')
                        if not base_url:
                            self.errors.append(ValidationError(
                                f"ai.{provider_name}.base_url",
                                "Ollama base URL is required when Ollama is enabled"
                            ))
                        elif not base_url.startswith(('http://', 'https://')):
                            self.errors.append(ValidationError(
                                f"ai.{provider_name}.base_url",
                                "Ollama base URL must start with http:// or https://"
                            ))

                    # API key validation for cloud providers
                    if provider_name in ['openai', 'claude']:
                        api_key = provider_config.get('api_key', '')
                        if not api_key or api_key == "***masked***":
                            self.warnings.append(ValidationError(
                                f"ai.{provider_name}.api_key",
                                f"{provider_name.upper()} API key not configured",
                                "warning"
                            ))
                        elif api_key and len(api_key) < 20:
                            self.warnings.append(ValidationError(
                                f"ai.{provider_name}.api_key",
                                f"{provider_name.upper()} API key appears to be invalid (too short)",
                                "warning"
                            ))

                    # Model validation
                    model = provider_config.get('model', '')
                    if not model:
                        self.errors.append(ValidationError(
                            f"ai.{provider_name}.model",
                            f"Model is required for {provider_name} when enabled"
                        ))

                    # Temperature validation
                    temperature = provider_config.get('temperature', 0.7)
                    if not isinstance(temperature, (int, float)) or temperature < 0 or temperature > 2:
                        self.errors.append(ValidationError(
                            f"ai.{provider_name}.temperature",
                            "Temperature must be a number between 0 and 2"
                        ))

                    # Max tokens validation
                    max_tokens = provider_config.get('max_tokens', 4000)
                    if not isinstance(max_tokens, int) or max_tokens < 100 or max_tokens > 128000:
                        self.errors.append(ValidationError(
                            f"ai.{provider_name}.max_tokens",
                            "Max tokens must be an integer between 100 and 128000"
                        ))

        except Exception as e:
            self.errors.append(ValidationError("ai", f"AI validation failed: {str(e)}"))

    def _validate_bot_config(self, bot_config: Dict[str, Any]):
        """Validate bot configuration"""
        try:
            telegram_config = bot_config.get('telegram', {})

            # Bot token validation
            bot_token = telegram_config.get('bot_token', '')
            if isinstance(bot_token, dict) and 'bot_token' in bot_token:
                bot_token = bot_token['bot_token']  # Handle SecretStr structure

            if bot_token and bot_token != "***masked***":
                # Basic format check for Telegram bot tokens
                if not re.match(r'^\d+:[A-Za-z0-9_-]+$', bot_token):
                    self.errors.append(ValidationError(
                        "bot.telegram.bot_token",
                        "Invalid Telegram bot token format"
                    ))
                elif len(bot_token) < 45:
                    self.warnings.append(ValidationError(
                        "bot.telegram.bot_token",
                        "Bot token appears to be unusually short",
                        "warning"
                    ))

            # Webhook configuration validation
            enable_webhook = telegram_config.get('enable_webhook', False)
            webhook_url = telegram_config.get('webhook_url')
            webhook_port = telegram_config.get('webhook_port', 8080)

            if enable_webhook:
                if not webhook_url:
                    self.errors.append(ValidationError(
                        "bot.telegram.webhook_url",
                        "Webhook URL is required when webhooks are enabled"
                    ))
                elif not webhook_url.startswith(('http://', 'https://')):
                    self.errors.append(ValidationError(
                        "bot.telegram.webhook_url",
                        "Webhook URL must start with http:// or https://"
                    ))

                if not isinstance(webhook_port, int) or webhook_port < 1 or webhook_port > 65535:
                    self.errors.append(ValidationError(
                        "bot.telegram.webhook_port",
                        "Webhook port must be between 1 and 65535"
                    ))

            # Message handler validation
            message_config = bot_config.get('message_handler', {})
            max_context_messages = message_config.get('max_context_messages', 50)
            max_context_tokens = message_config.get('max_context_tokens', 4000)

            if not isinstance(max_context_messages, int) or max_context_messages < 1 or max_context_messages > 200:
                self.errors.append(ValidationError(
                    "bot.message_handler.max_context_messages",
                    "Max context messages must be between 1 and 200"
                ))

            if not isinstance(max_context_tokens, int) or max_context_tokens < 500 or max_context_tokens > 32000:
                self.errors.append(ValidationError(
                    "bot.message_handler.max_context_tokens",
                    "Max context tokens must be between 500 and 32000"
                ))

            # Session validation
            session_config = bot_config.get('session', {})
            default_timeout = session_config.get('default_timeout', 3600)

            if not isinstance(default_timeout, int) or default_timeout < 60 or default_timeout > 86400:
                self.errors.append(ValidationError(
                    "bot.session.default_timeout",
                    "Session timeout must be between 60 and 86400 seconds"
                ))

            # Rate limiting validation
            rate_limit_config = bot_config.get('rate_limit', {})
            messages_per_minute = rate_limit_config.get('messages_per_minute', 20)

            if not isinstance(messages_per_minute, int) or messages_per_minute < 1 or messages_per_minute > 1000:
                self.errors.append(ValidationError(
                    "bot.rate_limit.messages_per_minute",
                    "Messages per minute must be between 1 and 1000"
                ))

        except Exception as e:
            self.errors.append(ValidationError("bot", f"Bot validation failed: {str(e)}"))

    def _validate_scheduler_config(self, scheduler_config: Dict[str, Any]):
        """Validate scheduler configuration"""
        try:
            # Interval validation
            min_interval = scheduler_config.get('interval_minutes_min', 15)
            max_interval = scheduler_config.get('interval_minutes_max', 45)

            if min_interval >= max_interval:
                self.errors.append(ValidationError(
                    "scheduler.interval_minutes_min",
                    "Minimum interval must be less than maximum interval"
                ))

            if not isinstance(min_interval, int) or min_interval < 5 or min_interval > 120:
                self.errors.append(ValidationError(
                    "scheduler.interval_minutes_min",
                    "Minimum interval must be between 5 and 120 minutes"
                ))

            if not isinstance(max_interval, int) or max_interval < 15 or max_interval > 240:
                self.errors.append(ValidationError(
                    "scheduler.interval_minutes_max",
                    "Maximum interval must be between 15 and 240 minutes"
                ))

            # Batch size validation
            batch_size = scheduler_config.get('batch_size', 10)
            if not isinstance(batch_size, int) or batch_size < 1 or batch_size > 100:
                self.errors.append(ValidationError(
                    "scheduler.batch_size",
                    "Batch size must be between 1 and 100"
                ))

            # Concurrent decisions validation
            max_concurrent = scheduler_config.get('max_concurrent_decisions', 5)
            if not isinstance(max_concurrent, int) or max_concurrent < 1 or max_concurrent > 20:
                self.errors.append(ValidationError(
                    "scheduler.max_concurrent_decisions",
                    "Max concurrent decisions must be between 1 and 20"
                ))

        except Exception as e:
            self.errors.append(ValidationError("scheduler", f"Scheduler validation failed: {str(e)}"))

    def _validate_memory_config(self, memory_config: Dict[str, Any]):
        """Validate memory configuration"""
        try:
            # Cleanup validation
            cleanup_config = memory_config.get('cleanup', {})
            max_age_days = cleanup_config.get('max_age_days', 30)

            if not isinstance(max_age_days, int) or max_age_days < 1 or max_age_days > 365:
                self.errors.append(ValidationError(
                    "memory.cleanup.max_age_days",
                    "Max age days must be between 1 and 365"
                ))

            min_importance = cleanup_config.get('min_importance_score', 3.0)
            if not isinstance(min_importance, (int, float)) or min_importance < 0 or min_importance > 10:
                self.errors.append(ValidationError(
                    "memory.cleanup.min_importance_score",
                    "Min importance score must be between 0 and 10"
                ))

            # Compression validation
            compression_config = memory_config.get('compression', {})
            compress_after_days = compression_config.get('compress_after_days', 14)

            if not isinstance(compress_after_days, int) or compress_after_days < 1 or compress_after_days > 90:
                self.errors.append(ValidationError(
                    "memory.compression.compress_after_days",
                    "Compress after days must be between 1 and 90"
                ))

            # Reflection validation
            reflection_config = memory_config.get('reflection', {})
            milestone_threshold = reflection_config.get('milestone_threshold', 100)

            if not isinstance(milestone_threshold, int) or milestone_threshold < 10 or milestone_threshold > 1000:
                self.errors.append(ValidationError(
                    "memory.reflection.milestone_threshold",
                    "Milestone threshold must be between 10 and 1000"
                ))

            # Importance scoring validation
            importance_config = memory_config.get('importance_scoring', {})
            weights = ['content_length_weight', 'keyword_weight', 'user_engagement_weight', 'emotional_significance_weight', 'recency_weight']

            total_weight = 0
            for weight_name in weights:
                weight = importance_config.get(weight_name, 1.0)
                if not isinstance(weight, (int, float)) or weight < 0 or weight > 5:
                    self.errors.append(ValidationError(
                        f"memory.importance_scoring.{weight_name}",
                        f"{weight_name} must be between 0 and 5"
                    ))
                total_weight += weight

            if total_weight < 1.0:
                self.warnings.append(ValidationError(
                    "memory.importance_scoring",
                    "Total importance weights are very low, which may affect memory prioritization",
                    "warning"
                ))

        except Exception as e:
            self.errors.append(ValidationError("memory", f"Memory validation failed: {str(e)}"))

    def _validate_api_config(self, api_config: Dict[str, Any]):
        """Validate API configuration"""
        try:
            # Port validation
            port = api_config.get('port', 8000)
            if not isinstance(port, int) or port < 1024 or port > 65535:
                self.errors.append(ValidationError(
                    "api.port",
                    "API port must be between 1024 and 65535"
                ))

            # Host validation
            host = api_config.get('host', '127.0.0.1')
            if not isinstance(host, str):
                self.errors.append(ValidationError(
                    "api.host",
                    "API host must be a string"
                ))

            # Rate limiting validation
            rate_limit_requests = api_config.get('rate_limit_requests', 100)
            rate_limit_window = api_config.get('rate_limit_window_seconds', 60)

            if not isinstance(rate_limit_requests, int) or rate_limit_requests < 10 or rate_limit_requests > 10000:
                self.errors.append(ValidationError(
                    "api.rate_limit_requests",
                    "Rate limit requests must be between 10 and 10000"
                ))

            if not isinstance(rate_limit_window, int) or rate_limit_window < 10 or rate_limit_window > 3600:
                self.errors.append(ValidationError(
                    "api.rate_limit_window_seconds",
                    "Rate limit window must be between 10 and 3600 seconds"
                ))

        except Exception as e:
            self.errors.append(ValidationError("api", f"API validation failed: {str(e)}"))

    def _validate_security_config(self, security_config: Dict[str, Any]):
        """Validate security configuration"""
        try:
            # API keys validation
            enable_api_keys = security_config.get('enable_api_keys', True)
            api_keys = security_config.get('api_keys', [])

            if enable_api_keys and not api_keys:
                self.warnings.append(ValidationError(
                    "security.api_keys",
                    "API keys are enabled but no keys are configured",
                    "warning"
                ))

            # Validate each API key
            for i, key_config in enumerate(api_keys):
                if not key_config.get('key_id'):
                    self.errors.append(ValidationError(
                        f"security.api_keys[{i}].key_id",
                        "API key must have a key_id"
                    ))

                if not key_config.get('key_hash'):
                    self.errors.append(ValidationError(
                        f"security.api_keys[{i}].key_hash",
                        "API key must have a key_hash"
                    ))

                permissions = key_config.get('permissions', [])
                if not permissions:
                    self.errors.append(ValidationError(
                        f"security.api_keys[{i}].permissions",
                        "API key must have at least one permission"
                    ))

                rate_limit = key_config.get('rate_limit', 1000)
                if not isinstance(rate_limit, int) or rate_limit < 10 or rate_limit > 100000:
                    self.errors.append(ValidationError(
                        f"security.api_keys[{i}].rate_limit",
                        "API key rate limit must be between 10 and 100000"
                    ))

            # Token expiry validation
            token_expiry = security_config.get('token_expiry_hours', 24)
            if not isinstance(token_expiry, int) or token_expiry < 1 or token_expiry > 168:
                self.errors.append(ValidationError(
                    "security.token_expiry_hours",
                    "Token expiry must be between 1 and 168 hours"
                ))

            # Login attempts validation
            max_attempts = security_config.get('max_login_attempts', 5)
            if not isinstance(max_attempts, int) or max_attempts < 1 or max_attempts > 10:
                self.errors.append(ValidationError(
                    "security.max_login_attempts",
                    "Max login attempts must be between 1 and 10"
                ))

        except Exception as e:
            self.errors.append(ValidationError("security", f"Security validation failed: {str(e)}"))

    def _validate_logging_config(self, logging_config: Dict[str, Any]):
        """Validate logging configuration"""
        try:
            # Log level validation
            log_level = logging_config.get('level', 'INFO').upper()
            valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']

            if log_level not in valid_levels:
                self.errors.append(ValidationError(
                    "logging.level",
                    f"Log level must be one of: {', '.join(valid_levels)}"
                ))

            # File size validation
            max_file_size = logging_config.get('max_file_size', 10485760)
            if not isinstance(max_file_size, int) or max_file_size < 1048576 or max_file_size > 104857600:
                self.errors.append(ValidationError(
                    "logging.max_file_size",
                    "Max file size must be between 1MB and 100MB"
                ))

            # Backup count validation
            backup_count = logging_config.get('backup_count', 5)
            if not isinstance(backup_count, int) or backup_count < 1 or backup_count > 20:
                self.errors.append(ValidationError(
                    "logging.backup_count",
                    "Backup count must be between 1 and 20"
                ))

        except Exception as e:
            self.errors.append(ValidationError("logging", f"Logging validation failed: {str(e)}"))

    def _validate_health_check_config(self, health_config: Dict[str, Any]):
        """Validate health check configuration"""
        try:
            # Interval validation
            interval = health_config.get('interval_seconds', 300)
            if not isinstance(interval, int) or interval < 30 or interval > 3600:
                self.errors.append(ValidationError(
                    "health_check.interval_seconds",
                    "Health check interval must be between 30 and 3600 seconds"
                ))

            # Timeout validation
            timeout = health_config.get('timeout_seconds', 30)
            if not isinstance(timeout, int) or timeout < 5 or timeout > 300:
                self.errors.append(ValidationError(
                    "health_check.timeout_seconds",
                    "Health check timeout must be between 5 and 300 seconds"
                ))

            # Retry attempts validation
            retry_attempts = health_config.get('retry_attempts', 3)
            if not isinstance(retry_attempts, int) or retry_attempts < 1 or retry_attempts > 10:
                self.errors.append(ValidationError(
                    "health_check.retry_attempts",
                    "Retry attempts must be between 1 and 10"
                ))

        except Exception as e:
            self.errors.append(ValidationError("health_check", f"Health check validation failed: {str(e)}"))

    def _validate_runtime_config(self, runtime_config: Dict[str, Any]):
        """Validate runtime configuration"""
        try:
            # Environment validation
            environment = runtime_config.get('environment', 'development')
            valid_environments = ['development', 'production', 'testing']

            if environment not in valid_environments:
                self.errors.append(ValidationError(
                    "runtime.environment",
                    f"Environment must be one of: {', '.join(valid_environments)}"
                ))

            # Config file validation
            config_file = runtime_config.get('config_file', 'config.json')
            if not isinstance(config_file, str) or not config_file.strip():
                self.errors.append(ValidationError(
                    "runtime.config_file",
                    "Config file must be a non-empty string"
                ))

            # Auto reload interval validation
            reload_interval = runtime_config.get('reload_interval_seconds', 60)
            if not isinstance(reload_interval, int) or reload_interval < 10 or reload_interval > 300:
                self.errors.append(ValidationError(
                    "runtime.reload_interval_seconds",
                    "Reload interval must be between 10 and 300 seconds"
                ))

        except Exception as e:
            self.errors.append(ValidationError("runtime", f"Runtime validation failed: {str(e)}"))

    def _validate_cross_component_rules(self, config_dict: Dict[str, Any]):
        """Validate rules that span multiple components"""
        try:
            # Database and memory interaction
            if (config_dict.get('memory', {}).get('cleanup', {}).get('auto_cleanup_enabled') and
                not config_dict.get('database', {}).get('url')):
                self.warnings.append(ValidationError(
                    "cross_component.database_memory",
                    "Memory cleanup is enabled but no database is configured",
                    "warning"
                ))

            # API and security interaction
            if (config_dict.get('api', {}).get('enabled') and
                config_dict.get('security', {}).get('enable_api_keys') and
                not config_dict.get('security', {}).get('api_keys')):
                self.warnings.append(ValidationError(
                    "cross_component.api_security",
                    "API is enabled with API keys required but no keys configured",
                    "warning"
                ))

            # Bot and scheduler interaction
            if (config_dict.get('bot', {}).get('telegram', {}).get('bot_token') and
                not config_dict.get('scheduler', {}).get('enabled')):
                self.infos.append(ValidationError(
                    "cross_component.bot_scheduler",
                    "Bot is configured but scheduler is disabled - autonomous features will not work",
                    "info"
                ))

            # Production environment checks
            environment = config_dict.get('runtime', {}).get('environment', 'development')
            if environment == 'production':
                # Check for secure defaults
                if config_dict.get('database', {}).get('url', '').startswith('sqlite:///'):
                    self.warnings.append(ValidationError(
                        "production.database",
                        "Using SQLite in production environment",
                        "warning"
                    ))

                if not config_dict.get('security', {}).get('enable_api_keys'):
                    self.warnings.append(ValidationError(
                        "production.security",
                        "API keys are disabled in production environment",
                        "warning"
                    ))

                if config_dict.get('logging', {}).get('level', 'INFO').upper() == 'DEBUG':
                    self.warnings.append(ValidationError(
                        "production.logging",
                        "Debug logging is enabled in production environment",
                        "warning"
                    ))

        except Exception as e:
            self.errors.append(ValidationError("cross_component", f"Cross-component validation failed: {str(e)}"))

    def get_validation_summary(self) -> Dict[str, Any]:
        """Get a summary of validation results"""
        return {
            "valid": len(self.errors) == 0,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "info_count": len(self.infos),
            "errors": [{"field": e.field, "message": e.message} for e in self.errors],
            "warnings": [{"field": w.field, "message": w.message} for w in self.warnings],
            "infos": [{"field": i.field, "message": i.message} for i in self.infos]
        }

# ============================================================================
# Convenience Functions
# ============================================================================

def validate_configuration(config: Any) -> Dict[str, Any]:
    """
    Validate a configuration object

    Args:
        config: Configuration object to validate

    Returns:
        Dictionary with validation results
    """
    validator = ConfigurationValidator()
    is_valid, errors, warnings, infos = validator.validate_config(config)

    return {
        "valid": is_valid,
        "errors": [{"field": e.field, "message": e.message, "severity": e.severity} for e in errors],
        "warnings": [{"field": w.field, "message": w.message, "severity": w.severity} for w in warnings],
        "infos": [{"field": i.field, "message": i.message, "severity": i.severity} for i in infos]
    }

def validate_config_file(file_path: str) -> Dict[str, Any]:
    """
    Validate a configuration file

    Args:
        file_path: Path to configuration file

    Returns:
        Dictionary with validation results
    """
    try:
        # Try to load the config using the config manager
        from config import ConfigurationManager
        manager = ConfigurationManager(file_path)

        # This will validate during loading
        config = manager.get_config()
        if config:
            return validate_configuration(config)
        else:
            return {
                "valid": False,
                "errors": [{"field": "general", "message": "Failed to load configuration", "severity": "error"}],
                "warnings": [],
                "infos": []
            }

    except Exception as e:
        return {
            "valid": False,
            "errors": [{"field": "general", "message": f"Validation failed: {str(e)}", "severity": "error"}],
            "warnings": [],
            "infos": []
        }

# ============================================================================
# Configuration Security Validator
# ============================================================================

class SecurityValidator:
    """Security-focused configuration validator"""

    @staticmethod
    def validate_security_settings(config: Any) -> List[ValidationError]:
        """Validate security-related settings"""
        errors = []

        try:
            config_dict = config.dict() if hasattr(config, 'dict') else config.__dict__ if hasattr(config, '__dict__') else config
            security_config = config_dict.get('security', {})

            # Check for weak secrets
            for key in ['secret_key', 'encryption_key']:
                value = security_config.get(key)
                if value and len(str(value)) < 32:
                    errors.append(ValidationError(
                        f"security.{key}",
                        f"{key} is too short (minimum 32 characters recommended)",
                        "warning"
                    ))

            # Check API key security
            api_keys = security_config.get('api_keys', [])
            for i, key_config in enumerate(api_keys):
                permissions = key_config.get('permissions', [])
                if 'admin' in permissions and key_config.get('rate_limit', 1000) > 10000:
                    errors.append(ValidationError(
                        f"security.api_keys[{i}].rate_limit",
                        "Admin API keys should have reasonable rate limits",
                        "warning"
                    ))

            # Production security checks
            runtime_config = config_dict.get('runtime', {})
            if runtime_config.get('environment') == 'production':
                if not security_config.get('enable_audit_logging'):
                    errors.append(ValidationError(
                        "security.enable_audit_logging",
                        "Audit logging should be enabled in production",
                        "warning"
                    ))

        except Exception as e:
            errors.append(ValidationError("security", f"Security validation failed: {str(e)}"))

        return errors

# ============================================================================
# Configuration Completeness Checker
# ============================================================================

class CompletenessChecker:
    """Check configuration completeness for different deployment scenarios"""

    @staticmethod
    def check_development_completeness(config: Any) -> List[ValidationError]:
        """Check if configuration is complete for development"""
        issues = []

        config_dict = config.dict() if hasattr(config, 'dict') else config.__dict__ if hasattr(config, '__dict__') else config

        # Basic connectivity checks
        if not config_dict.get('database', {}).get('url'):
            issues.append(ValidationError("database.url", "Database URL not configured", "info"))

        if not any(config_dict.get('ai', {}).get(provider, {}).get('enabled', False)
                  for provider in ['ollama', 'openai', 'claude']):
            issues.append(ValidationError("ai.providers", "No AI provider enabled", "info"))

        return issues

    @staticmethod
    def check_production_completeness(config: Any) -> List[ValidationError]:
        """Check if configuration is complete for production"""
        issues = []

        config_dict = config.dict() if hasattr(config, 'dict') else config.__dict__ if hasattr(config, '__dict__') else config

        # Critical production requirements
        if not config_dict.get('database', {}).get('url'):
            issues.append(ValidationError("database.url", "Database URL required for production", "error"))

        if config_dict.get('database', {}).get('url', '').startswith('sqlite:///'):
            issues.append(ValidationError("database.url", "SQLite not recommended for production", "warning"))

        if not config_dict.get('security', {}).get('api_keys'):
            issues.append(ValidationError("security.api_keys", "API keys required for production", "error"))

        if config_dict.get('logging', {}).get('level', 'INFO').upper() == 'DEBUG':
            issues.append(ValidationError("logging.level", "Debug logging not suitable for production", "warning"))

        # Environment checks
        if config_dict.get('runtime', {}).get('environment') != 'production':
            issues.append(ValidationError("runtime.environment", "Runtime environment should be 'production'", "warning"))

        return issues