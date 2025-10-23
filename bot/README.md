# Telegram Bot Interface for Splicer's Cohort Daemon

A complete Telegram bot implementation with async message handling, AI integration, memory management, and user session support.

## Features

- **Async Telegram Bot API Integration** - Non-blocking message handling using python-telegram-bot
- **AI Integration** - Seamless integration with Ollama/local AI or external APIs (OpenAI, Anthropic)
- **Memory System Integration** - Logs all conversations and provides context for AI responses
- **Command Processing** - Built-in commands for chat, memory access, reflection, and status
- **User Session Management** - Multi-user support with session tracking and preferences
- **Rate Limiting** - Anti-abuse protection with configurable rate limits
- **Error Handling** - Comprehensive error handling with graceful recovery
- **Deployment Flexibility** - Support for both webhook and polling modes
- **Health Monitoring** - Built-in health checks and statistics tracking

## Architecture

```
bot/
├── telegram_bot.py      # Main bot implementation
├── message_handler.py   # Message processing and AI responses
├── user_session.py      # Session management and user preferences
├── config.py           # Configuration management system
├── main.py             # Application entry point
└── __init__.py         # Package initialization
```

## Quick Start

### 1. Installation

```bash
# Install dependencies
pip install python-telegram-bot aiohttp tiktoken pydantic sqlalchemy

# For local AI (recommended)
# Install Ollama from https://ollama.ai/
```

### 2. Configuration

Create a configuration file or use environment variables:

```bash
# Set your bot token (required)
export TELEGRAM_BOT_TOKEN="your_bot_token_here"

# Optional: Configure webhook (for production)
export TELEGRAM_WEBHOOK_URL="https://your-domain.com/webhook"
```

### 3. Basic Usage

```python
from bot import initialize_bot, BotConfiguration

# Create configuration
config = BotConfiguration()
config.telegram.bot_token = "your_bot_token_here"

# Initialize and start bot
bot = initialize_bot(config)
await bot.start()

# Or use the simple interface
from bot.main import run_bot
await run_bot("your_bot_token_here")
```

### 4. Command Line Usage

```bash
# Run with token
python -m bot.main --token YOUR_BOT_TOKEN

# Run with webhook
python -m bot.main --token YOUR_BOT_TOKEN --webhook --webhook-url https://your-domain.com/webhook

# Create default configuration
python -m bot.main --create-config

# Run with config file
python -m bot.main --config bot_config.json
```

## Commands

The bot supports the following commands:

- **/start** - Initialize conversation and get welcome message
- **/help** - Show available commands and usage information
- **/chat <message>** - Direct conversation with AI (e.g., `/chat What are your thoughts on consciousness?`)
- **/memory [count]** - View recent memories (e.g., `/memory 10` for last 10 memories)
- **/reflect** - View daemon reflections and internal thoughts
- **/status** - Show system status and health information

## Configuration

### Basic Configuration (`bot_config.json`)

```json
{
  "telegram": {
    "bot_token": "YOUR_BOT_TOKEN_HERE",
    "enable_webhook": false,
    "polling_timeout": 30,
    "max_retries": 3,
    "retry_delay": 1.0
  },
  "message_handler": {
    "max_context_messages": 50,
    "max_context_tokens": 4000,
    "response_max_tokens": 1000,
    "default_temperature": 0.7,
    "enable_spam_protection": true
  },
  "session": {
    "default_timeout": 3600,
    "max_sessions_per_user": 3,
    "cleanup_interval": 300
  },
  "rate_limit": {
    "messages_per_minute": 20,
    "enable_rate_limiting": true
  }
}
```

### Environment Variables

The bot also supports configuration via environment variables:

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_WEBHOOK_URL="https://your-domain.com/webhook"
export TELEGRAM_WEBHOOK_PORT="8080"
export DATABASE_URL="sqlite:///bot.db"
export LOG_LEVEL="INFO"
export RATE_LIMIT_PER_MINUTE="20"
```

## Integration Points

### Memory System Integration

The bot automatically integrates with the memory system:

```python
from memory.storage import memory_storage

# Conversations are automatically logged
await memory_storage.log_conversation(
    user_id=123,
    message="Hello",
    response="Hi there!",
    metadata={"command": "chat"}
)

# Memories are created from significant conversations
await memory_storage.add_memory(
    user_id=123,
    memory_type="conversation",
    content="Discussed consciousness and AI awareness",
    importance_score=7
)
```

### AI Integration

The bot uses the existing AI integration system:

```python
from core.ai_integration import provider_manager

# AI responses are generated automatically
# Supports Ollama, OpenAI, Anthropic, and other providers
provider = await provider_manager.get_healthy_provider()
response = await provider.generate_response("What is consciousness?")
```

## Advanced Usage

### Custom Message Handler

```python
from bot.message_handler import MessageHandler

class CustomMessageHandler(MessageHandler):
    async def generate_response(self, user_id: int, message: str, context: dict) -> str:
        # Custom response logic
        if message.startswith("!"):
            return await self._handle_special_command(user_id, message)
        else:
            return await super().generate_response(user_id, message, context)
```

### Session Management

```python
from bot.user_session import get_user_session_manager

session_manager = get_user_session_manager()

# Create user session
session = await session_manager.create_session(
    user_id=123,
    telegram_id="telegram_user_123",
    preferences={"personality": "friendly"}
)

# Update user preferences
await session_manager.update_user_preferences(
    user_id=123,
    preferences={"temperature": 0.8}
)
```

### Health Monitoring

```python
# Get bot statistics
stats = bot.get_statistics()
print(f"Messages processed: {stats['messages_processed']}")
print(f"Average response time: {stats['average_response_time']}s")

# Check bot health
is_healthy = await bot.is_healthy()
print(f"Bot is healthy: {is_healthy}")
```

## Deployment

### Production Deployment (Webhook Mode)

```bash
# 1. Set up webhook URL
export TELEGRAM_WEBHOOK_URL="https://your-domain.com/webhook"
export TELEGRAM_BOT_TOKEN="your_bot_token"

# 2. Run with webhook
python -m bot.main --webhook --webhook-url $TELEGRAM_WEBHOOK_URL --token $TELEGRAM_BOT_TOKEN

# 3. Set webhook via Telegram API
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/setWebhook?url=$TELEGRAM_WEBHOOK_URL"
```

### Development Deployment (Polling Mode)

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
python -m bot.main --token $TELEGRAM_BOT_TOKEN
```

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
COPY bot_config.json .

# Run the bot
CMD ["python", "-m", "bot.main", "--config", "bot_config.json"]
```

## Error Handling

The bot includes comprehensive error handling:

- **Network Errors** - Automatic retry with exponential backoff
- **Rate Limiting** - User-friendly messages when limits are exceeded
- **AI Provider Errors** - Fallback to alternative providers or cached responses
- **Database Errors** - Graceful degradation with error logging
- **Invalid Commands** - Helpful error messages with usage examples

## Monitoring and Logging

### Logging Configuration

```json
{
  "logging": {
    "level": "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file_path": "/var/log/bot.log",
    "max_file_size": 10485760,
    "backup_count": 5
  }
}
```

### Health Checks

```python
# Manual health check
health = await bot.is_healthy()

# Get detailed statistics
stats = bot.get_statistics()
print(f"Uptime: {stats['uptime_formatted']}")
print(f"Success rate: {stats.get('success_rate', 0)}%")
```

## Security Considerations

- **Bot Token Protection** - Never commit bot tokens to version control
- **Rate Limiting** - Prevents abuse and spam
- **Input Validation** - All user inputs are validated and sanitized
- **Session Security** - Secure session tokens with automatic expiration
- **Error Information** - Sensitive error details not exposed to users

## Troubleshooting

### Common Issues

1. **Bot not responding**
   - Check bot token is correct
   - Verify bot is not already running
   - Check network connectivity to Telegram API

2. **Memory integration not working**
   - Ensure database is properly configured
   - Check database connection and permissions
   - Verify memory storage is initialized

3. **AI responses not generating**
   - Check AI provider configuration
   - Verify AI service is running and accessible
   - Check API keys for external providers

### Debug Mode

Enable debug logging for troubleshooting:

```bash
export LOG_LEVEL=DEBUG
python -m bot.main --token YOUR_BOT_TOKEN
```

## Contributing

When extending the bot:

1. Follow async/await patterns throughout
2. Add proper error handling and logging
3. Update configuration schema for new settings
4. Maintain backward compatibility
5. Add tests for new functionality
6. Update documentation

## License

This Telegram bot interface is part of the Splicer's Cohort daemon project.