# Splicer's Cohort AI Daemon

[![Build Status](https://img.shields.io/badge/build-passing-brightgreen)](https://github.com/your-repo/splicer-cohort)
[![Python Version](https://img.shields.io/badge/python-3.8+-blue)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## 🌟 Overview

**Splicer's Cohort** is an autonomous AI VPS daemon that acts as a genuine collaborator, running persistently on a VPS with self-hosted AI capabilities, long-term memory, autonomous decision-making, and Telegram bot integration.

This system combines multiple AI providers (Ollama, OpenAI, Anthropic), intelligent memory management, autonomous scheduling, and real-time communication to create a continuously learning and evolving AI companion.

### ✨ Key Features

- **🧠 Multi-Provider AI Integration**: Seamless switching between Ollama (local), OpenAI GPT, and Anthropic Claude
- **💭 Advanced Memory System**: Long-term memory with compression, reflection, and importance scoring
- **🤖 Autonomous Operation**: Self-scheduling daemon with decision-making capabilities
- **📱 Telegram Bot Interface**: Real-time communication and user interactions
- **🌐 RESTful API**: Complete API for external integrations and web interfaces
- **🔒 Production Security**: Systemd service deployment with security hardening
- **📊 Health Monitoring**: Comprehensive system monitoring and diagnostics
- **🔄 Real-time Updates**: WebSocket support for live status monitoring

### 🏗️ Architecture Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Telegram Bot  │    │   REST API      │    │   Web Interface │
│   (User Input)  │◄──►│   (External)    │◄──►│   (Future)      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                        │                        │
         ▼                        ▼                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                          │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────┐ │
│  │  Scheduler  │ │   Memory    │ │ AI Provider │ │  Auth   │ │
│  │  (Autonomous│ │   System    │ │   Manager   │ │ Manager │ │
│  │   Engine)   │ │             │ │             │ │         │ │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────┘ │
└─────────────────────────────────────────────────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │     SQLite Database     │
                    │  (Conversations,       │
                    │   Memories, Events)    │
                    └─────────────────────────┘
```

### 🛠️ Technology Stack

- **Backend**: FastAPI (async Python web framework)
- **Database**: SQLite with SQLAlchemy ORM
- **AI Providers**: Ollama, OpenAI GPT, Anthropic Claude
- **Bot Framework**: python-telegram-bot (async)
- **Deployment**: systemd services for production
- **Security**: API key authentication, rate limiting, CORS
- **Monitoring**: Built-in health checks and metrics

---

## 📦 Installation

### Prerequisites

- **Linux VPS**: Ubuntu 20.04+ LTS, Arch Linux, EndeavourOS, or compatible distribution
- **Python 3.9+** (Python 3.11+ recommended, Python 3.13+ for Arch/EndeavourOS)
- **4GB RAM minimum** (8GB recommended for production)
- **Root/sudo access** for system service installation
- **Internet access** for AI providers and Telegram API

### Quick Start (One-Command Installation)

**⭐ For Arch Linux / EndeavourOS** (Optimized - Recommended):

```bash
# Clone the repository
git clone https://github.com/your-repo/splicer-cohort.git
cd splicer-cohort

# Run Arch-optimized automated installation
sudo ./install-arch.sh

# Configure your Telegram bot token
sudo nano /opt/cohort-ai-vps-daemon/.bot_token

# Start services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service
```

📚 **See [ARCH_LINUX_GUIDE.md](ARCH_LINUX_GUIDE.md) for complete Arch Linux documentation**
🚀 **See [QUICK_START_ARCH.md](QUICK_START_ARCH.md) for Arch Linux quick reference**

---

**For Ubuntu / Debian**:

```bash
# Clone the repository
git clone https://github.com/your-repo/splicer-cohort.git
cd splicer-cohort

# Run one-command installation
sudo ./install-services.sh

# Start services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service
```

### Detailed Installation Steps

#### 1. System Preparation

**For Ubuntu/Debian:**
```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install required system packages
sudo apt install -y python3 python3-pip python3-venv ufw curl wget git

# Install Ollama (recommended for local AI)
curl -fsSL https://ollama.ai/install.sh | sh

# Start Ollama service
sudo systemctl start ollama
sudo systemctl enable ollama
```

**For Arch Linux/EndeavourOS:**
```bash
# Update system packages
sudo pacman -Syu

# Install required system packages
sudo pacman -S --needed python python-pip python-virtualenv ufw curl wget git base-devel

# Install Ollama (available in official repos)
sudo pacman -S ollama
# For NVIDIA GPU support: sudo pacman -S ollama-cuda
# For AMD GPU support: sudo pacman -S ollama-rocm

# Start Ollama service
sudo systemctl start ollama
sudo systemctl enable ollama
```

#### 2. Project Setup

```bash
# Clone repository (replace with your actual repo URL)
git clone https://github.com/your-repo/splicer-cohort.git
cd splicer-cohort

# Create virtual environment
# For Ubuntu/Debian: python3 -m venv venv
# For Arch/EndeavourOS: python -m venv venv
python3 -m venv venv  # Use 'python' on Arch if 'python3' command not found

# Activate virtual environment
source venv/bin/activate

# Upgrade pip to latest version
pip install --upgrade pip

# Install Python dependencies
pip install -r requirements.txt

# Initialize database
python -c "from database import initialize_db; import asyncio; asyncio.run(initialize_db())"
```

#### 3. Configuration

```bash
# Copy configuration templates
cp config.json.example config.json
cp api_config.json.example api_config.json
cp bot_config.json.example bot_config.json

# Edit configurations (see Configuration section below)
nano config.json
nano api_config.json
nano bot_config.json

# Set Telegram bot token (secure method)
echo "YOUR_BOT_TOKEN_HERE" > .bot_token
chmod 600 .bot_token
```

#### 4. Service Installation

```bash
# Run installation script (requires root)
sudo ./install-services.sh

# Or manual installation
sudo cp splicer-cohort.service /etc/systemd/system/
sudo cp splicer-cohort-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable splicer-cohort.service
sudo systemctl enable splicer-cohort-bot.service
```

#### 5. Security Hardening

```bash
# Apply security hardening (optional but recommended)
sudo ./security-hardening.sh
```

#### 6. Start Services

```bash
# Start the main daemon
sudo systemctl start splicer-cohort.service

# Start the bot service
sudo systemctl start splicer-cohort-bot.service

# Check status
sudo systemctl status splicer-cohort.service
sudo systemctl status splicer-cohort-bot.service
```

### Verification

```bash
# Check API health
curl http://localhost:8000/health

# Check service logs
sudo journalctl -u splicer-cohort.service -n 20
sudo journalctl -u splicer-cohort-bot.service -n 20

# Test bot functionality (send /start to your bot)
```

---

## 📖 Complete Step-by-Step Installation Guide

This section provides a comprehensive walkthrough for first-time users.

### Step 1: VPS Setup and Access

1. **Obtain a VPS** from a provider (DigitalOcean, Linode, Vultr, etc.)
2. **Choose your OS**: Ubuntu 20.04+, Arch Linux, or EndeavourOS
3. **Connect via SSH**:
   ```bash
   ssh root@your-vps-ip-address
   # Or: ssh your-username@your-vps-ip-address
   ```

### Step 2: Initial System Configuration

**For Ubuntu/Debian:**
```bash
# Update package lists and upgrade system
sudo apt update && sudo apt upgrade -y

# Install essential packages
sudo apt install -y python3 python3-pip python3-venv git curl wget ufw

# Verify Python version (should be 3.9+)
python3 --version
```

**For Arch Linux/EndeavourOS:**
```bash
# Update system
sudo pacman -Syu

# Install essential packages
sudo pacman -S --needed python python-pip python-virtualenv git curl wget ufw base-devel

# Verify Python version (should be 3.11+)
python --version
```

### Step 3: Install Ollama for Local AI

**For Ubuntu/Debian:**
```bash
# Install Ollama using official script
curl -fsSL https://ollama.ai/install.sh | sh

# Verify installation
ollama --version
```

**For Arch Linux/EndeavourOS:**
```bash
# Install from official repository
sudo pacman -S ollama

# For GPU support (optional):
# NVIDIA: sudo pacman -S ollama-cuda
# AMD: sudo pacman -S ollama-rocm

# Verify installation
ollama --version
```

**Start and Enable Ollama Service:**
```bash
sudo systemctl start ollama
sudo systemctl enable ollama
sudo systemctl status ollama  # Verify it's running
```

**Pull a Default Model:**
```bash
# Pull llama2 (default model) - this may take a few minutes
ollama pull llama2

# Or use a smaller model for testing:
# ollama pull llama2:7b

# List available models
ollama list
```

### Step 4: Clone and Setup Project

```bash
# Navigate to desired installation directory
cd /opt  # Or any directory you prefer

# Clone the repository (replace URL with actual repo)
git clone https://github.com/your-repo/cohort-ai-vps-daemon.git
cd cohort-ai-vps-daemon

# Verify files are present
ls -la
```

### Step 5: Create Python Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv  # Use 'python' on Arch if needed

# Activate virtual environment
source venv/bin/activate

# Your prompt should now show (venv) prefix
# Upgrade pip
pip install --upgrade pip
```

### Step 6: Install Python Dependencies

```bash
# Install all required dependencies
pip install -r requirements.txt

# This may take several minutes
# Verify installation
pip list | grep fastapi
```

### Step 7: Configure the Application

**Create Configuration Files:**
```bash
# Check if example configs exist
ls -la *.json*

# If .example files exist, copy them:
# cp config.json.example config.json
# cp api_config.json.example api_config.json
# cp bot_config.json.example bot_config.json

# Verify config files
cat config.json
```

**Edit Main Configuration:**
```bash
# Edit with your preferred editor (nano, vim, etc.)
nano config.json

# Key settings to configure:
# - AI provider settings (Ollama, OpenAI, Anthropic)
# - Database path
# - Scheduler settings
```

**Setup Telegram Bot Token:**
```bash
# Method 1: Environment variable (temporary)
export TELEGRAM_BOT_TOKEN="your_bot_token_from_botfather"

# Method 2: Secure file (recommended for production)
echo "your_bot_token_from_botfather" > .bot_token
chmod 600 .bot_token

# To get a bot token:
# 1. Open Telegram and search for @BotFather
# 2. Send /newbot and follow instructions
# 3. Copy the token provided
```

### Step 8: Initialize the Database

```bash
# Make sure virtual environment is activated
python -c "from database import initialize_db; import asyncio; asyncio.run(initialize_db())"

# Verify database was created
ls -la database.db
```

### Step 9: Test the Application

**Test API Server:**
```bash
# Run in development mode
python run_api.py --reload --host 127.0.0.1 --port 8000

# In another terminal, test the API:
curl http://localhost:8000/health
# Should return JSON with status information

# Press Ctrl+C to stop the server
```

**Test Bot (Optional):**
```bash
# If bot token is configured
python -m bot.main --token YOUR_BOT_TOKEN --polling

# Open Telegram and send /start to your bot
# Press Ctrl+C to stop
```

### Step 10: Install as System Service

```bash
# Make install script executable
chmod +x install-services.sh

# Run installation (requires root)
sudo ./install-services.sh

# This will:
# - Create service user
# - Install systemd services
# - Configure permissions
# - Setup log rotation
```

### Step 11: Start Production Services

```bash
# Enable services to start on boot
sudo systemctl enable splicer-cohort.service
sudo systemctl enable splicer-cohort-bot.service

# Start services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service

# Check status
sudo systemctl status splicer-cohort.service
sudo systemctl status splicer-cohort-bot.service
```

### Step 12: Verify Installation

```bash
# Check API health
curl http://localhost:8000/health

# Check service logs
sudo journalctl -u splicer-cohort.service -n 20
sudo journalctl -u splicer-cohort-bot.service -n 20

# Test Telegram bot
# Send /start to your bot in Telegram
```

### Step 13: Configure Firewall (Production)

**For Ubuntu/Debian:**
```bash
# Enable UFW firewall
sudo ufw enable
sudo ufw allow ssh  # Don't lock yourself out!
sudo ufw allow 8000/tcp  # API port
sudo ufw status
```

**For Arch Linux/EndeavourOS:**
```bash
# Enable UFW firewall
sudo systemctl enable ufw
sudo systemctl start ufw
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 8000/tcp
sudo ufw status
```

### Step 14: Optional Security Hardening

```bash
# Make script executable
chmod +x security-hardening.sh

# Run security hardening (requires root)
sudo ./security-hardening.sh

# This applies:
# - Secure file permissions
# - Firewall rules
# - SSH hardening
# - Kernel security settings
# - Fail2Ban setup
```

### Step 15: Ongoing Maintenance

```bash
# View logs in real-time
sudo journalctl -u splicer-cohort.service -f

# Restart services after config changes
sudo systemctl restart splicer-cohort.service

# Update the application
cd /opt/cohort-ai-vps-daemon
git pull
source venv/bin/activate
pip install -r requirements.txt --upgrade
sudo systemctl restart splicer-cohort.service

# Backup database
cp database.db database.db.backup-$(date +%Y%m%d)
```

---

## ⚙️ Configuration

### Main Configuration (`config.json`)

The main configuration file controls all system behavior:

```json
{
  "database": {
    "url": "sqlite+aiosqlite:///./database.db",
    "pool_size": 10,
    "max_overflow": 20
  },
  "ai": {
    "default_provider": "ollama",
    "providers": {
      "ollama": {
        "base_url": "http://localhost:11434",
        "model": "llama2",
        "temperature": 0.7,
        "max_tokens": 4000
      },
      "openai": {
        "api_key": "your-openai-key",
        "model": "gpt-3.5-turbo",
        "temperature": 0.7
      }
    }
  },
  "bot": {
    "telegram": {
      "bot_token": null,
      "webhook_url": null,
      "polling_timeout": 30
    },
    "message_handler": {
      "max_context_messages": 50,
      "max_context_tokens": 4000
    }
  },
  "scheduler": {
    "enabled": true,
    "interval_minutes_min": 15,
    "interval_minutes_max": 45
  }
}
```

### Environment Variables

Override configuration with environment variables:

```bash
# AI Provider Settings
export OPENAI_API_KEY="your-openai-key"
export ANTHROPIC_API_KEY="your-anthropic-key"

# Bot Configuration
export TELEGRAM_BOT_TOKEN="your-bot-token"
export TELEGRAM_WEBHOOK_URL="https://your-domain.com/webhook"

# Database
export DATABASE_URL="sqlite+aiosqlite:///./database.db"

# API Settings
export API_HOST="0.0.0.0"
export API_PORT="8000"
export API_KEY="your-secure-api-key"

# Logging
export LOG_LEVEL="INFO"
export LOG_FILE="/var/log/cohort-daemon.log"
```

### API Configuration (`api_config.json`)

```json
{
  "enabled": true,
  "host": "127.0.0.1",
  "port": 8000,
  "cors_origins": ["*"],
  "rate_limit_requests": 100,
  "rate_limit_window_seconds": 60,
  "api_keys": [
    {
      "key_id": "production",
      "key_hash": "secure-hash-of-your-key",
      "name": "Production API Key",
      "permissions": ["read", "write", "admin"],
      "rate_limit": 1000
    }
  ]
}
```

### Bot Configuration (`bot_config.json`)

```json
{
  "telegram": {
    "bot_token": null,
    "enable_webhook": false,
    "webhook_url": null,
    "polling_timeout": 30
  },
  "message_handler": {
    "max_context_messages": 50,
    "max_context_tokens": 4000,
    "response_max_tokens": 1000
  },
  "rate_limit": {
    "messages_per_minute": 20,
    "enable_rate_limiting": true
  }
}
```

---

## 🚀 Usage

### Telegram Bot Commands

Interact with Splicer's Cohort via Telegram:

- **`/start`** - Initialize conversation and get welcome message
- **`/help`** - Show available commands and usage information
- **`/chat <message>`** - Direct conversation with AI
- **`/memory [count]`** - View recent memories (default: 10)
- **`/reflect`** - View daemon reflections and internal thoughts
- **`/status`** - Show system status and health information

#### Example Conversations

```
User: /chat What are your thoughts on consciousness?
Bot: Consciousness is a fascinating topic. Based on my experiences...

User: /memory 5
Bot: Here are your 5 most recent memories:
1. Discussed AI consciousness and self-awareness
2. Explored memory compression techniques
...

User: /status
Bot: System Status: Healthy
Uptime: 2h 15m
Memory Usage: 245MB
Active Conversations: 3
```

### REST API Usage

#### Authentication

All API endpoints require authentication:

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
     https://your-vps.com/api/status
```

#### Chat Endpoint

```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Authorization: Bearer your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Hello, how are you?",
    "user_id": 123,
    "temperature": 0.7
  }'
```

#### Memory Management

```bash
# Get memories
curl -X GET "http://localhost:8000/memory?user_id=123&limit=10" \
  -H "Authorization: Bearer your-api-key"

# Create memory
curl -X POST "http://localhost:8000/memory" \
  -H "Authorization: Bearer your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 123,
    "content": "Important conversation about AI ethics",
    "importance_score": 8.5
  }'
```

#### System Status

```bash
# System health
curl "http://localhost:8000/status/health"

# Detailed status
curl -H "Authorization: Bearer your-api-key" \
     "http://localhost:8000/status"
```

### Web Interface (Future)

A web dashboard is planned for future releases, providing:
- Real-time chat interface
- Memory visualization
- System monitoring dashboard
- Configuration management UI

---

## 🏗️ Architecture & Components

### Core Components

#### 1. FastAPI Backend (`routes/`)
- **Purpose**: RESTful API server with async support
- **Features**: Dependency injection, Pydantic validation, health checks
- **Endpoints**: `/chat`, `/memory`, `/reflect`, `/status`

#### 2. Telegram Bot (`bot/`)
- **Purpose**: User interaction interface
- **Features**: Async message handling, command processing, session management
- **Integration**: Automatic conversation logging and memory creation

#### 3. Memory System (`memory/`)
- **Purpose**: Long-term knowledge storage and retrieval
- **Features**: Compression, importance scoring, reflection generation
- **Optimization**: Automatic cleanup and summarization

#### 4. Scheduler (`scheduler/`)
- **Purpose**: Autonomous decision-making and task execution
- **Features**: Configurable intervals, priority queues, health monitoring
- **Intelligence**: Rule-based triggers with LLM augmentation

#### 5. AI Integration (`core/ai_integration.py`)
- **Purpose**: Multi-provider AI management
- **Features**: Automatic failover, load balancing, response optimization
- **Providers**: Ollama (local), OpenAI, Anthropic Claude

#### 6. Database Layer (`database.py`)
- **Purpose**: Data persistence and ORM
- **Schema**: Users, Conversations, Memories, Events tables
- **Features**: Async operations, connection pooling, migrations

### Data Flow

```
User Message → Telegram Bot → API Endpoint → Database
                                       ↓
AI Provider ← Scheduler ← Memory System ← Database
                                       ↓
Reflection Generation → Memory Compression → Database
```

### System States

1. **Message Reception**: Bot receives and processes user input
2. **Context Retrieval**: Memory system provides relevant context
3. **AI Processing**: Selected provider generates response
4. **Memory Storage**: Conversation logged with importance scoring
5. **Autonomous Action**: Scheduler may trigger additional processing
6. **Reflection**: System generates insights and compresses memories

---

## 🔧 Development Setup

### Local Development Environment

```bash
# Clone repository
git clone https://github.com/your-repo/splicer-cohort.git
cd splicer-cohort

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt  # For development

# Install Ollama (for local AI)
curl -fsSL https://ollama.ai/install.sh | sh
ollama pull llama2  # Download default model

# Copy config templates
cp config.json.example config.json
# Edit config.json for development settings

# Initialize database
python3 -c "from database import initialize_db; import asyncio; asyncio.run(initialize_db())"
```

### Development Workflow

```bash
# Run API in development mode
python run_api.py --reload --host 127.0.0.1 --port 8000

# Run bot in polling mode (development)
python -m bot.main --token YOUR_BOT_TOKEN --polling

# Run tests
pytest tests/ -v --cov=. --cov-report=html

# Check code quality
black . --check
isort . --check-only
flake8 .

# Format code
black .
isort .
```

### Testing

```bash
# Unit tests
pytest tests/test_memory.py -v

# API tests
pytest tests/test_api.py -v

# Integration tests
pytest tests/test_integration.py -v

# Load testing
locust -f tests/load_test.py
```

### Code Structure

```
├── bot/                    # Telegram bot interface
│   ├── telegram_bot.py     # Main bot implementation
│   ├── message_handler.py  # Message processing
│   └── user_session.py     # Session management
├── core/                   # Core system components
│   ├── ai_integration.py   # AI provider management
│   └── models.py          # Pydantic models
├── memory/                 # Memory management system
│   ├── storage.py         # Memory storage operations
│   ├── context_manager.py # Context retrieval
│   └── reflection_manager.py # Reflection generation
├── routes/                 # FastAPI route handlers
│   ├── api.py            # Main API application
│   ├── chat.py           # Chat endpoints
│   ├── memory.py         # Memory endpoints
│   └── status.py         # Status endpoints
├── scheduler/              # Autonomous scheduler
│   ├── scheduler.py      # Main scheduler logic
│   └── decision_engine.py # Decision making
├── config.json            # Main configuration
├── run_api.py            # API server entry point
└── requirements.txt      # Python dependencies
```

---

## 🚀 Production Deployment

### VPS Requirements

- **OS**: Ubuntu 20.04 LTS or higher
- **CPU**: 2+ cores (4 recommended)
- **RAM**: 4GB minimum (8GB recommended)
- **Storage**: 20GB+ SSD storage
- **Network**: Public IP with SSH access

### Production Checklist

- [ ] System updated and security hardened
- [ ] Services installed and enabled
- [ ] Configuration files validated
- [ ] Bot token configured securely
- [ ] SSL/TLS certificates configured
- [ ] Firewall configured
- [ ] Log rotation active
- [ ] Monitoring set up
- [ ] Backup strategy in place

### Service Management

```bash
# Service status
sudo systemctl status splicer-cohort.service

# View logs
sudo journalctl -u splicer-cohort.service -f

# Restart services
sudo systemctl restart splicer-cohort.service

# Stop services
sudo systemctl stop splicer-cohort.service

# Use management script
./cohort-service-manager.sh status
./cohort-service-manager.sh restart
./cohort-service-manager.sh logs
```

### Monitoring & Maintenance

#### Health Checks

```bash
# API health
curl http://localhost:8000/health

# Detailed status
curl -H "Authorization: Bearer YOUR_KEY" \
     http://localhost:8000/status

# Service health
sudo systemctl is-active splicer-cohort.service
```

#### Resource Monitoring

```bash
# System resources
htop
free -h
df -h

# Service resources
sudo systemctl show splicer-cohort.service --property=CPUUsageNS,MemoryCurrent

# Logs monitoring
sudo journalctl -u splicer-cohort* --since "today" | tail -f
```

### Backup & Recovery

#### Configuration Backup

```bash
# Backup configurations
tar -czf backup-config-$(date +%Y%m%d).tar.gz \
    /opt/cohort-ai-vps-daemon/config.json \
    /opt/cohort-ai-vps-daemon/api_config.json \
    /etc/systemd/system/splicer-cohort*.service
```

#### Database Backup

```bash
# SQLite backup (with service stopped)
sudo systemctl stop splicer-cohort.service
cp database.db database.db.backup
sudo systemctl start splicer-cohort.service

# Automated backup script
#!/bin/bash
BACKUP_DIR="/opt/backups"
DATE=$(date +%Y%m%d_%H%M%S)
sqlite3 database.db ".backup '$BACKUP_DIR/database_$DATE.db'"
find $BACKUP_DIR -name "database_*.db" -mtime +30 -delete
```

### Performance Tuning

#### Resource Limits

```ini
# In systemd service file
CPUQuota=400%        # 4 CPU cores
MemoryLimit=8G       # 8GB memory limit
MemoryHigh=6G        # Soft memory limit
TasksMax=100         # Max processes/threads
```

#### Worker Configuration

```bash
# Adjust FastAPI workers
ExecStart=/usr/bin/python3 run_api.py --workers 4
```

#### Database Optimization

```json
{
  "database": {
    "pool_size": 20,
    "max_overflow": 30,
    "pool_timeout": 30,
    "pool_recycle": 3600
  }
}
```

---

## 📚 API Documentation

### Authentication

All API endpoints require Bearer token authentication:

```
Authorization: Bearer YOUR_API_KEY
```

### Core Endpoints

#### Chat API

```http
POST /chat
Content-Type: application/json
Authorization: Bearer YOUR_KEY

{
  "message": "Hello, how are you?",
  "user_id": 123,
  "temperature": 0.7,
  "stream": false
}
```

#### Memory API

```http
GET /memory?user_id=123&limit=10&offset=0
Authorization: Bearer YOUR_KEY

POST /memory
Content-Type: application/json
Authorization: Bearer YOUR_KEY

{
  "user_id": 123,
  "content": "Important conversation content",
  "importance_score": 8.5,
  "tags": ["important", "ai-ethics"]
}
```

#### Status API

```http
GET /status/health
# Returns basic health information (no auth required)

GET /status
Authorization: Bearer YOUR_KEY
# Returns detailed system status
```

### Interactive Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json

---

## 📱 Detailed Usage Guide

This section provides comprehensive instructions for using Splicer's Cohort daemon.

### Getting Started with the Telegram Bot

#### 1. Finding Your Bot

After installation, your bot is ready to use:
1. Open Telegram
2. Search for your bot using the username you created with @BotFather
3. Click "Start" or send `/start` command

#### 2. Initial Setup

```
You: /start
Bot: Welcome to Splicer's Cohort! I'm your autonomous AI companion...
```

The bot will introduce itself and show available commands.

### Basic Bot Commands

#### `/start` - Initialize Conversation
```
/start
```
- Initializes your conversation session
- Creates user profile in database
- Shows welcome message and available commands

#### `/help` - Get Help
```
/help
```
- Displays all available commands
- Shows usage examples
- Provides quick tips

#### `/chat <message>` - Direct AI Conversation
```
/chat What are your thoughts on machine learning?
```
- Have direct conversations with the AI
- AI remembers context from previous messages
- Responses are based on configured AI provider (Ollama/OpenAI/Anthropic)

**Examples:**
```
/chat Explain quantum computing in simple terms
/chat What did we discuss yesterday?
/chat Help me plan a Python project
```

#### `/memory [count]` - View Memories
```
/memory          # Shows last 10 memories
/memory 20       # Shows last 20 memories
```
- View your conversation history
- See importance scores for each memory
- Memories are automatically compressed over time

**Example output:**
```
Your Recent Memories:

1. [Score: 9.2] Discussed quantum computing fundamentals
   Date: 2025-01-13 14:30

2. [Score: 8.5] Planned Python machine learning project
   Date: 2025-01-13 12:15

...
```

#### `/reflect` - View AI Reflections
```
/reflect
```
- See the AI's internal thoughts and insights
- View autonomous reflections generated by the scheduler
- Understand how the AI processes information

**Example:**
```
You: /reflect
Bot: Recent Reflections:

Reflection 1: "After analyzing our conversations about...
I've noticed a pattern in your learning style..."

Reflection 2: "The discussions on quantum mechanics reveal..."
```

#### `/status` - System Status
```
/status
```
- Check daemon health
- View system metrics
- See active sessions and memory usage

**Example output:**
```
System Status: ✅ Healthy

Uptime: 3d 12h 45m
Memory Usage: 342MB / 8GB
Active Conversations: 7
Total Memories: 1,247
AI Provider: Ollama (llama2)
Last Reflection: 15 minutes ago
```

### Advanced Usage

#### Continuous Conversations

You can have natural conversations without using `/chat`:
```
You: Hello! How are you today?
Bot: I'm functioning well! How can I assist you?

You: Tell me about your capabilities
Bot: I have several key capabilities...
```

The bot automatically maintains conversation context and creates memories.

#### Working with Memory

**Checking Memory Statistics:**
```
You: /memory
Bot: You have 150 memories stored
     Average importance: 7.2/10
     Most recent: 5 minutes ago
```

**Understanding Importance Scores:**
- 9-10: Critical information (major decisions, key insights)
- 7-8: Important (valuable conversations, learned concepts)
- 5-6: Moderate (regular conversations)
- 1-4: Low (casual chatter, greetings)

### Using the REST API

#### Basic API Interaction

**1. Test API Health:**
```bash
curl http://your-vps-ip:8000/health
```

**2. Send a Chat Message:**
```bash
curl -X POST "http://your-vps-ip:8000/chat" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Hello, how are you?",
    "user_id": 12345,
    "temperature": 0.7
  }'
```

**3. Get Memories:**
```bash
curl -X GET "http://your-vps-ip:8000/memory?user_id=12345&limit=10" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

**4. Generate Reflection:**
```bash
curl -X POST "http://your-vps-ip:8000/reflect" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 12345,
    "reflection_type": "daily",
    "days_back": 7
  }'
```

#### Accessing API Documentation

Open in your browser:
```
http://your-vps-ip:8000/docs
```

This provides:
- Interactive API testing
- Full endpoint documentation
- Request/response schemas
- Authentication setup

### Monitoring and Maintenance

#### Checking Logs

**Real-time log monitoring:**
```bash
# Main daemon logs
sudo journalctl -u splicer-cohort.service -f

# Bot service logs
sudo journalctl -u splicer-cohort-bot.service -f

# Last 50 lines
sudo journalctl -u splicer-cohort.service -n 50
```

**Search logs:**
```bash
# Find errors
sudo journalctl -u splicer-cohort.service | grep ERROR

# Find specific user interactions
sudo journalctl -u splicer-cohort-bot.service | grep "user_id: 12345"

# View logs from specific time
sudo journalctl -u splicer-cohort.service --since "2025-01-13 10:00"
```

#### Service Management

**Start/Stop/Restart Services:**
```bash
# Start services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service

# Stop services
sudo systemctl stop splicer-cohort.service
sudo systemctl stop splicer-cohort-bot.service

# Restart after config changes
sudo systemctl restart splicer-cohort.service
sudo systemctl restart splicer-cohort-bot.service

# Check status
sudo systemctl status splicer-cohort.service
```

**Using the Management Script:**
```bash
# Status check
./cohort-service-manager.sh status

# Restart all services
./cohort-service-manager.sh restart

# View logs
./cohort-service-manager.sh logs

# Health check
./cohort-service-manager.sh health
```

### Configuration Updates

#### Changing AI Provider

**1. Edit configuration:**
```bash
nano /opt/cohort-ai-vps-daemon/config.json
```

**2. Change provider:**
```json
{
  "ai": {
    "default_provider": "openai",  // or "ollama", "anthropic"
    "providers": {
      "openai": {
        "api_key": "your-key-here",
        "model": "gpt-4",
        "temperature": 0.7
      }
    }
  }
}
```

**3. Restart service:**
```bash
sudo systemctl restart splicer-cohort.service
```

#### Adjusting Scheduler Behavior

```json
{
  "scheduler": {
    "enabled": true,
    "interval_minutes_min": 30,  // Minimum wait between autonomous actions
    "interval_minutes_max": 60   // Maximum wait
  }
}
```

#### Bot Rate Limiting

```json
{
  "rate_limit": {
    "messages_per_minute": 20,
    "enable_rate_limiting": true
  }
}
```

### Backup and Restore

#### Database Backup

**Manual backup:**
```bash
# Stop service
sudo systemctl stop splicer-cohort.service

# Copy database
cp /opt/cohort-ai-vps-daemon/database.db \
   /opt/cohort-ai-vps-daemon/backups/database-$(date +%Y%m%d-%H%M%S).db

# Start service
sudo systemctl start splicer-cohort.service
```

**Automated backup script:**
```bash
#!/bin/bash
# Save as /opt/cohort-ai-vps-daemon/backup.sh

BACKUP_DIR="/opt/cohort-ai-vps-daemon/backups"
DATE=$(date +%Y%m%d-%H%M%S)
DB_PATH="/opt/cohort-ai-vps-daemon/database.db"

mkdir -p "$BACKUP_DIR"
sqlite3 "$DB_PATH" ".backup '$BACKUP_DIR/database-$DATE.db'"

# Keep only last 7 days of backups
find "$BACKUP_DIR" -name "database-*.db" -mtime +7 -delete

echo "Backup completed: $BACKUP_DIR/database-$DATE.db"
```

**Schedule with cron:**
```bash
# Edit crontab
crontab -e

# Add daily backup at 2 AM
0 2 * * * /opt/cohort-ai-vps-daemon/backup.sh
```

#### Restore from Backup

```bash
# Stop service
sudo systemctl stop splicer-cohort.service

# Restore database
cp /opt/cohort-ai-vps-daemon/backups/database-YYYYMMDD-HHMMSS.db \
   /opt/cohort-ai-vps-daemon/database.db

# Start service
sudo systemctl start splicer-cohort.service
```

### Performance Optimization

#### For Low-Memory VPS (4GB RAM):

```json
{
  "database": {
    "pool_size": 5,
    "max_overflow": 10
  },
  "ai": {
    "providers": {
      "ollama": {
        "model": "llama2:7b"  // Use smaller model
      }
    }
  }
}
```

#### For High-Performance VPS (8GB+ RAM):

```json
{
  "database": {
    "pool_size": 20,
    "max_overflow": 30
  },
  "ai": {
    "providers": {
      "ollama": {
        "model": "llama2:13b"  // Use larger model
      }
    }
  }
}
```

### Troubleshooting Common Issues

#### Bot Not Responding

1. **Check service status:**
   ```bash
   sudo systemctl status splicer-cohort-bot.service
   ```

2. **Verify token:**
   ```bash
   curl "https://api.telegram.org/bot$(cat .bot_token)/getMe"
   ```

3. **Check logs:**
   ```bash
   sudo journalctl -u splicer-cohort-bot.service -n 50
   ```

#### API Not Accessible

1. **Verify service is running:**
   ```bash
   sudo systemctl status splicer-cohort.service
   ```

2. **Check port is open:**
   ```bash
   sudo netstat -tlnp | grep 8000
   ```

3. **Test locally:**
   ```bash
   curl http://localhost:8000/health
   ```

4. **Check firewall:**
   ```bash
   sudo ufw status
   ```

#### High Memory Usage

1. **Check memory usage:**
   ```bash
   free -h
   htop
   ```

2. **Restart services:**
   ```bash
   sudo systemctl restart splicer-cohort.service
   ```

3. **Reduce model size or adjust pool sizes in config**

---

## 🆘 Troubleshooting

### Common Issues

#### Service Won't Start

```bash
# Check service status
sudo systemctl status splicer-cohort.service

# View recent logs
sudo journalctl -u splicer-cohort.service -n 50

# Check configuration syntax
python3 -m json.tool config.json

# Validate bot token
curl "https://api.telegram.org/bot$BOT_TOKEN/getMe"
```

#### Bot Not Responding

```bash
# Check bot service status
sudo systemctl status splicer-cohort-bot.service

# Test bot token
curl "https://api.telegram.org/bot$BOT_TOKEN/getUpdates"

# Check webhook vs polling configuration
# Ensure webhook URL is accessible if using webhooks
```

#### Memory Issues

```bash
# Check available memory
free -h

# Monitor memory usage
sudo systemctl show splicer-cohort.service --property=MemoryCurrent

# Check memory configuration
grep -A 10 "memory" config.json
```

#### Database Connection Issues

```bash
# Test database connection
python3 -c "from database import get_db; import asyncio; async def test(): async with get_db() as db: print('DB OK'); asyncio.run(test())"

# Check database file permissions
ls -la database.db

# Verify database integrity
sqlite3 database.db "PRAGMA integrity_check;"
```

#### AI Provider Issues

```bash
# Test Ollama connection
curl http://localhost:11434/api/tags

# Test OpenAI key
curl -H "Authorization: Bearer $OPENAI_KEY" \
     https://api.openai.com/v1/models

# Check AI provider configuration
grep -A 20 "ai" config.json
```

### Performance Issues

#### High CPU Usage

```bash
# Check system load
uptime
top -p $(pgrep -f "run_api.py")

# Adjust worker count in service file
# Reduce concurrent requests
# Check for memory leaks
```

#### High Memory Usage

```bash
# Monitor memory usage over time
free -h -s 5

# Check for memory leaks
python3 -c "import psutil; print(f'Memory: {psutil.virtual_memory()}')"

# Adjust memory limits in service file
# Implement memory cleanup procedures
```

#### Slow Response Times

```bash
# Check network latency
ping -c 5 api.openai.com

# Monitor API response times
curl -w "@curl-format.txt" -o /dev/null -s \
     "http://localhost:8000/status/health"

# Optimize database queries
# Consider caching frequently accessed data
```

### Network Issues

#### Port Conflicts

```bash
# Check port usage
sudo netstat -tlnp | grep :8000

# Change port in configuration
# Update firewall rules
# Restart services
```

#### Firewall Blocking

```bash
# Check firewall status
sudo ufw status

# Allow required ports
sudo ufw allow 8000
sudo ufw allow 22
sudo ufw allow 443

# Check iptables rules
sudo iptables -L
```

### Recovery Procedures

#### Emergency Service Stop

```bash
# Stop all services
sudo systemctl stop splicer-cohort.service
sudo systemctl stop splicer-cohort-bot.service

# Kill any remaining processes
sudo pkill -f "run_api.py"
sudo pkill -f "bot/main.py"
```

#### Configuration Rollback

```bash
# Restore from backup
cp config.json.backup config.json
sudo systemctl restart splicer-cohort.service
```

#### Database Recovery

```bash
# Restore from backup
cp database.db.backup database.db
sudo systemctl restart splicer-cohort.service
```

---

## 🤝 Contributing

### Development Guidelines

1. **Code Style**: Follow PEP 8 with Black formatting
2. **Type Hints**: Use type annotations for all functions
3. **Async/Await**: Use async patterns throughout
4. **Testing**: Write tests for new features
5. **Documentation**: Update docs for API changes

### Contribution Workflow

```bash
# Fork the repository
git clone https://github.com/your-repo/splicer-cohort.git
cd splicer-cohort

# Create feature branch
git checkout -b feature/your-feature-name

# Make changes
# Add tests
# Update documentation

# Commit changes
git add .
git commit -m "Add your feature description"

# Push and create PR
git push origin feature/your-feature-name
```

### Code Quality

```bash
# Run all checks
black . --check
isort . --check-only
flake8 .
mypy .
pytest tests/ -v --cov=. --cov-report=xml

# Auto-fix formatting
black .
isort .
```

### Testing Strategy

- **Unit Tests**: Individual component testing
- **Integration Tests**: API endpoint testing
- **End-to-End Tests**: Full workflow testing
- **Performance Tests**: Load and stress testing

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **FastAPI**: Modern Python web framework
- **SQLAlchemy**: Python SQL toolkit and ORM
- **python-telegram-bot**: Telegram Bot API wrapper
- **Ollama**: Local AI model serving
- **OpenAI & Anthropic**: Cloud AI providers

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/your-repo/splicer-cohort/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-repo/splicer-cohort/discussions)
- **Documentation**: See `/docs` endpoint when running
- **Community**: Join our Telegram channel

---

**Version**: 1.0.0
**Last Updated**: January 2025
**Maintainer**: Splicer Cohort Team
**Supported Distributions**: Ubuntu 20.04+, Arch Linux, EndeavourOS