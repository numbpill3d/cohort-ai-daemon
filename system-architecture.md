
# System Architecture for Splicer's Cohort

## Core Components

### 1. FastAPI Backend
- RESTful API server with async support
- Dependency injection for auth/validation
- Pydantic models for request/response validation
- Healthcheck endpoint integration

### 2. Systemd Service
```ini
[Unit]
Description=Splicer's Cohort Service
After=network.target

[Service]
User=daemon
ExecStart=/usr/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

### 3. Telegram Bot
- Uses python-telegram-bot library
- Message routing to /chat endpoint
- Webhook setup for real-time updates
- Error handling middleware

### 4. Memory Service
- Compression pipeline (gzip/zlib)
- Summarization layer (Ollama/Llama.cpp interface)
- Storage optimization strategies

### 5. Async Scheduler
- 20-30 minute task intervals
- Prioritized task queue
- Memory cleanup tasks
- Reflection timestamp tracking

## Component Interactions Diagram
```mermaid
graph TD
    A[Telegram Bot] --> B[Chat Endpoint]
    A -->|Process message| C[Database Layer]
    B -->|Rule engine| D[Scheduler]
    D --> E[Memory Service]
    E --> F[Compression/Summarization]
    F --> G[Memory Storage]
    G --> H[Reflection Loop]
    H -->|Save notes| C
    C -->|Analytics| D
</mermaid>
```

## Data Flow Highlights
1. Incoming messages processed through Webhook
2. Core handles DB writes (conversations/memories)
3. Scheduler triggers compression every 25 mins
4. Compressed memories stored with metadata
5. Reflections written with compression stats
6. AFC rules determine user messaging frequency

## Compression Strategy
- Application-layer compression before DB storage
- Gzip algorithm with compression level 6
- Memory size threshold for compression (100+ lines)
- Delta compression between consecutive memories
```

<line_count>72</line_count>
</write_to_file>
