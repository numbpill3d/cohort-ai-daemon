# Splicer's Cohort Daemon API

A comprehensive REST API for the Splicer's Cohort autonomous AI companion system. This API provides external interfaces for web-based interactions, external integrations, and management of the AI daemon.

## 🚀 Features

- **RESTful API**: Complete REST API with OpenAPI/Swagger documentation
- **Authentication**: Secure API key authentication with Bearer tokens
- **Rate Limiting**: Built-in protection against abuse with configurable limits
- **Real-time Updates**: WebSocket support for live status monitoring
- **Health Monitoring**: Comprehensive health checks and system metrics
- **Async Support**: Full async/await implementation for high performance
- **Auto Documentation**: Interactive API documentation at `/docs`

## 📋 API Endpoints

### 🔐 Authentication
- **API Key**: Required for all endpoints except health checks
- **Format**: `Authorization: Bearer <your-api-key>`
- **Default Key**: `dev-key-12345` (for development)

### 💬 Chat Endpoints (`/chat`)
- `POST /chat` - Direct AI conversation
- `POST /chat/stream` - Streaming chat responses
- `GET /chat/history` - Conversation history retrieval
- `DELETE /chat/history` - Clear conversation history
- `GET /chat/context` - User context information

### 🧠 Memory Endpoints (`/memory`)
- `GET /memory` - Retrieve memories with filtering
- `POST /memory` - Create new memory
- `GET /memory/{id}` - Get specific memory
- `PUT /memory/{id}` - Update memory
- `DELETE /memory/{id}` - Delete memory
- `GET /memory/stats/{user_id}` - Memory statistics
- `POST /memory/compress` - Compress old memories
- `POST /memory/cleanup` - Cleanup memories
- `POST /memory/summary` - Generate memory summaries

### 🔍 Reflection Endpoints (`/reflect`)
- `POST /reflect` - Generate reflection
- `GET /reflect/history` - Reflection history
- `POST /reflect/analyze` - Analyze specific topics
- `POST /reflect/trigger` - Manual reflection trigger
- `GET /reflect/insights` - AI-generated insights
- `POST /reflect/maintenance` - System maintenance

### 📊 Status Endpoints (`/status`)
- `GET /status` - Overall system status
- `GET /status/health` - Basic health check (no auth required)
- `GET /status/metrics` - System metrics and performance
- `GET /status/components` - Individual component status
- `WebSocket /status/live` - Real-time status updates
- `GET /status/diagnostics` - System diagnostics

### ⚙️ API Management
- `GET /api/config` - API configuration and capabilities
- `GET /api/auth/status` - Authentication status
- `GET /` - API information and welcome
- `GET /health` - Basic health check (no auth required)

## 🛠️ Installation

### Requirements
```bash
pip install -r requirements-api.txt
```

### Database Setup
The API uses SQLite by default. Initialize the database:
```bash
python -c "from database import initialize_db; import asyncio; asyncio.run(initialize_db())"
```

### Running the API
```bash
# Development mode with auto-reload
python run_api.py --reload --host 0.0.0.0 --port 8000

# Production mode
python run_api.py --host 0.0.0.0 --port 8000 --workers 4

# With custom configuration
python run_api.py --config custom_api_config.json
```

## 🔑 Authentication

### Getting an API Key
1. **Development**: Use the default key `dev-key-12345`
2. **Production**: Create a new key via the authentication system

### Example Request
```bash
curl -X GET "http://localhost:8000/status/health" \
  -H "Authorization: Bearer dev-key-12345"
```

## 📝 API Usage Examples

### Chat with AI
```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Authorization: Bearer dev-key-12345" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Hello, how are you?",
    "user_id": 123,
    "temperature": 0.7
  }'
```

### Get Memory Statistics
```bash
curl -X GET "http://localhost:8000/memory/stats/123" \
  -H "Authorization: Bearer dev-key-12345"
```

### Generate Reflection
```bash
curl -X POST "http://localhost:8000/reflect" \
  -H "Authorization: Bearer dev-key-12345" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 123,
    "reflection_type": "daily",
    "days_back": 7
  }'
```

### Stream Chat Response
```bash
curl -X POST "http://localhost:8000/chat/stream" \
  -H "Authorization: Bearer dev-key-12345" \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me a story", "user_id": 123}'
```

## 🔧 Configuration

### Environment Variables
- `API_CONFIG_PATH`: Path to API configuration file (default: `api_config.json`)
- `DATABASE_URL`: Database connection URL (default: `sqlite+aiosqlite:///./database.db`)

### API Configuration File (`api_config.json`)
```json
{
  "api_keys": [
    {
      "key_id": "default",
      "key_hash": "sha256_hash_of_your_key",
      "name": "Default Development Key",
      "permissions": ["read", "write", "admin"],
      "rate_limit": 1000,
      "created_at": "2023-10-22T21:47:00.000Z",
      "is_active": true
    }
  ]
}
```

## 📊 Response Formats

### Success Response
```json
{
  "success": true,
  "message": "Operation completed successfully",
  "timestamp": "2023-10-22T21:47:00.000Z",
  "data": { ... }
}
```

### Error Response
```json
{
  "success": false,
  "error": "Error description",
  "details": { ... },
  "timestamp": "2023-10-22T21:47:00.000Z"
}
```

### Paginated Response
```json
{
  "success": true,
  "data": [...],
  "total": 100,
  "limit": 50,
  "offset": 0,
  "has_more": true,
  "timestamp": "2023-10-22T21:47:00.000Z"
}
```

## 🔒 Security Features

- **API Key Authentication**: All endpoints require valid API keys
- **Rate Limiting**: Configurable rate limits per API key
- **CORS Protection**: Configurable Cross-Origin Resource Sharing
- **Request Logging**: Comprehensive logging of all API requests
- **Error Handling**: Secure error messages without sensitive data
- **Input Validation**: Pydantic models for request/response validation

## 📈 Monitoring

### Health Checks
- **Basic Health**: `GET /health` (no authentication required)
- **Detailed Status**: `GET /status` (authentication required)
- **Component Status**: `GET /status/components`

### Metrics
- **System Metrics**: `GET /status/metrics`
- **API Metrics**: Request counts, response times, error rates
- **Component Metrics**: Individual component performance

### Real-time Updates
- **WebSocket**: `ws://localhost:8000/status/live`
- **Live Status**: Real-time system status updates

## 🧪 Testing

### Running Tests
```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run API tests
pytest tests/test_api.py -v

# Run with coverage
pytest tests/ --cov=routes --cov-report=html
```

### Test Examples
```python
import asyncio
import httpx

async def test_chat():
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/chat",
            headers={"Authorization": "Bearer dev-key-12345"},
            json={"message": "Hello", "user_id": 123}
        )
        print(response.json())

asyncio.run(test_chat())
```

## 🔧 Development

### Project Structure
```
routes/
├── api.py          # Main FastAPI application
├── auth.py         # Authentication and security
├── models.py       # Pydantic models
├── chat.py         # Chat endpoints
├── memory.py       # Memory management endpoints
├── reflect.py      # Reflection endpoints
└── status.py       # Status and monitoring endpoints

run_api.py          # Application runner
requirements-api.txt # Python dependencies
API_README.md       # This documentation
```

### Adding New Endpoints
1. Create endpoint functions in appropriate route modules
2. Add Pydantic models to `models.py`
3. Include router in `api.py`
4. Add authentication and rate limiting as needed
5. Update documentation

### Code Style
- Follow PEP 8 style guidelines
- Use type hints for all functions
- Add docstrings for all public functions
- Use async/await for all I/O operations
- Handle errors gracefully with appropriate HTTP status codes

## 📚 API Documentation

Interactive API documentation is available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## 📄 License

This project is part of the Splicer's Cohort daemon system. See the main project documentation for license information.

## 🆘 Support

For support and questions:
- Check the interactive documentation at `/docs`
- Review the system logs for error details
- Ensure all dependencies are properly installed
- Verify database connectivity and configuration

---

**API Version**: 1.0.0
**Last Updated**: October 2023