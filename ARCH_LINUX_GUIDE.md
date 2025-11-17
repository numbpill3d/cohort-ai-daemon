# Splicer's Cohort AI Daemon - Complete Arch Linux Implementation Guide

> **Complete step-by-step guide for implementing the Cohort AI Daemon on Arch Linux and EndeavourOS**

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start (Automated Installation)](#quick-start-automated-installation)
3. [Manual Installation (Step-by-Step)](#manual-installation-step-by-step)
4. [Configuration Guide](#configuration-guide)
5. [Starting and Managing Services](#starting-and-managing-services)
6. [Verification and Testing](#verification-and-testing)
7. [Troubleshooting](#troubleshooting)
8. [Advanced Configuration](#advanced-configuration)
9. [Maintenance](#maintenance)
10. [Uninstallation](#uninstallation)

---

## Prerequisites

### System Requirements

- **Operating System**: Arch Linux or EndeavourOS (up-to-date)
- **RAM**: 4GB minimum, 8GB recommended
- **Disk Space**: 10GB minimum (20GB recommended for AI models)
- **CPU**: 2 cores minimum, 4+ cores recommended
- **Network**: Active internet connection
- **Access**: Root/sudo privileges

### Required Knowledge

- Basic Linux command line usage
- SSH access to your server (if remote)
- Basic understanding of systemd services
- Text editing with nano/vim/etc.

---

## Quick Start (Automated Installation)

### Option 1: One-Command Installation (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/your-repo/COHORT-AI-VPS-DAEMON.git
cd COHORT-AI-VPS-DAEMON

# 2. Run the automated installer
sudo ./install-arch.sh

# 3. Configure your bot token
sudo nano /opt/cohort-ai-vps-daemon/.bot_token
# Replace "YOUR_BOT_TOKEN_HERE" with your actual Telegram bot token

# 4. Review and edit configuration (optional)
sudo nano /opt/cohort-ai-vps-daemon/config.json

# 5. Start the services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service

# 6. Check status
sudo systemctl status splicer-cohort.service
sudo systemctl status splicer-cohort-bot.service

# 7. Test the API
curl http://localhost:8000/health
```

**That's it! Your Cohort AI daemon is now running.**

### Option 2: Skip Ollama Installation

If you already have Ollama installed or want to use only cloud AI providers:

```bash
sudo ./install-arch.sh --skip-ollama
```

---

## Manual Installation (Step-by-Step)

If you prefer to understand each step or need to customize the installation, follow this detailed guide.

### Step 1: Prepare Your System

#### Update System Packages

```bash
# Update package database and upgrade all packages
sudo pacman -Syu
```

#### Install Required System Packages

```bash
# Install base dependencies
sudo pacman -S --needed \
    python \
    python-pip \
    python-virtualenv \
    git \
    curl \
    wget \
    ufw \
    base-devel \
    sqlite \
    openssl
```

#### Verify Python Installation

```bash
# Check Python version (should be 3.11+)
python --version

# Check pip version
pip --version
```

### Step 2: Install Ollama (Local AI Runtime)

#### Install Ollama from Official Repositories

```bash
# Install Ollama
sudo pacman -S ollama

# For NVIDIA GPU support (optional):
# sudo pacman -S ollama-cuda

# For AMD GPU support (optional):
# sudo pacman -S ollama-rocm
```

#### Start and Enable Ollama Service

```bash
# Enable Ollama to start on boot
sudo systemctl enable ollama

# Start Ollama service
sudo systemctl start ollama

# Check Ollama status
sudo systemctl status ollama

# Verify Ollama is working
ollama --version
```

#### Pull AI Models

```bash
# Pull the default model (llama2)
ollama pull llama2

# Optional: Pull other models
ollama pull llama2:13b    # Larger, more capable model
ollama pull llama3        # Latest Llama 3 model
ollama pull mistral       # Alternative model

# List installed models
ollama list
```

### Step 3: Clone the Repository

```bash
# Clone the repository
cd ~
git clone https://github.com/your-repo/COHORT-AI-VPS-DAEMON.git
cd COHORT-AI-VPS-DAEMON

# Verify files
ls -la
```

### Step 4: Create Service User and Directories

```bash
# Create system group
sudo groupadd --system cohort

# Create system user
sudo useradd --system \
    --shell /usr/sbin/nologin \
    --home-dir /opt/cohort-ai-vps-daemon \
    --gid cohort \
    --comment "Splicer's Cohort Daemon" \
    cohort

# Create installation directory
sudo mkdir -p /opt/cohort-ai-vps-daemon

# Create log directory
sudo mkdir -p /var/log/cohort-daemon
```

### Step 5: Copy Application Files

```bash
# Copy files to installation directory
sudo rsync -av --exclude '.git' --exclude 'venv' --exclude '__pycache__' \
    ~/COHORT-AI-VPS-DAEMON/ /opt/cohort-ai-vps-daemon/

# Set ownership
sudo chown -R cohort:cohort /opt/cohort-ai-vps-daemon
sudo chown -R cohort:cohort /var/log/cohort-daemon

# Set permissions
sudo chmod 755 /opt/cohort-ai-vps-daemon
sudo chmod 755 /var/log/cohort-daemon
```

### Step 6: Set Up Python Virtual Environment

```bash
# Change to installation directory
cd /opt/cohort-ai-vps-daemon

# Create virtual environment as cohort user
sudo -u cohort python -m venv venv

# Activate virtual environment and install dependencies
sudo -u cohort bash -c 'source venv/bin/activate && pip install --upgrade pip'
sudo -u cohort bash -c 'source venv/bin/activate && pip install -r requirements.txt'
```

### Step 7: Configure the Application

#### Create Configuration Files

```bash
# Copy example configs to real configs
sudo cp /opt/cohort-ai-vps-daemon/config.json.example \
        /opt/cohort-ai-vps-daemon/config.json

sudo cp /opt/cohort-ai-vps-daemon/api_config.json.example \
        /opt/cohort-ai-vps-daemon/api_config.json

sudo cp /opt/cohort-ai-vps-daemon/bot_config.json.example \
        /opt/cohort-ai-vps-daemon/bot_config.json
```

#### Set Up Telegram Bot Token

First, create a Telegram bot by talking to [@BotFather](https://t.me/BotFather) on Telegram:

1. Send `/newbot` to BotFather
2. Follow the prompts to name your bot
3. Copy the bot token you receive

```bash
# Create secure token file
sudo nano /opt/cohort-ai-vps-daemon/.bot_token
# Paste your bot token and save (Ctrl+X, Y, Enter)

# Secure the token file
sudo chown cohort:cohort /opt/cohort-ai-vps-daemon/.bot_token
sudo chmod 600 /opt/cohort-ai-vps-daemon/.bot_token
```

#### Edit Main Configuration (Optional)

```bash
# Edit main config
sudo nano /opt/cohort-ai-vps-daemon/config.json
```

See [Configuration Guide](#configuration-guide) below for details.

### Step 8: Initialize Database

```bash
# Initialize the database
cd /opt/cohort-ai-vps-daemon
sudo -u cohort bash -c 'source venv/bin/activate && python -c "from database import initialize_db; import asyncio; asyncio.run(initialize_db())"'

# Verify database was created
ls -la database.db

# Set secure permissions
sudo chmod 640 database.db
sudo chown cohort:cohort database.db
```

### Step 9: Install Systemd Services

```bash
# Copy service files
sudo cp /opt/cohort-ai-vps-daemon/splicer-cohort.service /etc/systemd/system/
sudo cp /opt/cohort-ai-vps-daemon/splicer-cohort-bot.service /etc/systemd/system/

# Set permissions
sudo chmod 644 /etc/systemd/system/splicer-cohort.service
sudo chmod 644 /etc/systemd/system/splicer-cohort-bot.service

# Reload systemd
sudo systemctl daemon-reload

# Enable services to start on boot
sudo systemctl enable splicer-cohort.service
sudo systemctl enable splicer-cohort-bot.service
```

### Step 10: Configure Log Rotation

```bash
# Create logrotate configuration
sudo tee /etc/logrotate.d/cohort-daemon > /dev/null << 'EOF'
/var/log/cohort-daemon/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 644 cohort cohort
    postrotate
        systemctl reload splicer-cohort.service 2>/dev/null || true
        systemctl reload splicer-cohort-bot.service 2>/dev/null || true
    endscript
}
EOF

# Set permissions
sudo chmod 644 /etc/logrotate.d/cohort-daemon
```

### Step 11: Configure Firewall (Optional but Recommended)

```bash
# Enable UFW firewall
sudo systemctl enable ufw
sudo systemctl start ufw

# Allow SSH (important - don't lock yourself out!)
sudo ufw allow ssh

# Enable firewall
sudo ufw enable

# The API is on localhost by default (127.0.0.1:8000)
# To allow external access to API:
# sudo ufw allow 8000/tcp

# Check firewall status
sudo ufw status verbose
```

---

## Configuration Guide

### Main Configuration File: `config.json`

Located at: `/opt/cohort-ai-vps-daemon/config.json`

#### Key Configuration Sections

##### 1. AI Provider Settings

```json
"ai": {
  "default_provider": "ollama",  // Change to "openai" or "claude" if desired
  "providers": {
    "ollama": {
      "base_url": "http://localhost:11434",
      "model": "llama2",  // Change to any installed Ollama model
      "enabled": true
    },
    "openai": {
      "api_key": "YOUR_OPENAI_API_KEY",  // Add your OpenAI key
      "model": "gpt-3.5-turbo",
      "enabled": false  // Set to true to enable
    },
    "claude": {
      "api_key": "YOUR_ANTHROPIC_API_KEY",  // Add your Anthropic key
      "model": "claude-3-sonnet-20240229",
      "enabled": false  // Set to true to enable
    }
  }
}
```

##### 2. Telegram Bot Settings

```json
"bot": {
  "telegram": {
    "bot_token": "YOUR_BOT_TOKEN_HERE",  // Or use .bot_token file
    "polling_timeout": 30
  },
  "rate_limit": {
    "messages_per_minute": 20,  // Adjust as needed
    "enable_rate_limiting": true
  }
}
```

##### 3. Scheduler Settings

```json
"scheduler": {
  "enabled": true,  // Disable if you don't want autonomous behavior
  "interval_minutes_min": 15,  // How often scheduler runs (minimum)
  "interval_minutes_max": 45,  // How often scheduler runs (maximum)
  "rate_limit_max_contacts": 3  // Max autonomous messages per 24h
}
```

##### 4. API Settings

```json
"api": {
  "enabled": true,
  "host": "127.0.0.1",  // Change to "0.0.0.0" for external access
  "port": 8000,
  "enable_cors": true
}
```

### Bot Configuration File: `bot_config.json`

Located at: `/opt/cohort-ai-vps-daemon/bot_config.json`

Usually doesn't need changes if using main `config.json`.

### API Configuration File: `api_config.json`

Located at: `/opt/cohort-ai-vps-daemon/api_config.json`

Contains API keys for authentication. Generate new keys as needed.

---

## Starting and Managing Services

### Starting Services

```bash
# Start the main daemon (API server)
sudo systemctl start splicer-cohort.service

# Start the Telegram bot
sudo systemctl start splicer-cohort-bot.service

# Start both at once
sudo systemctl start splicer-cohort.service splicer-cohort-bot.service
```

### Stopping Services

```bash
# Stop the main daemon
sudo systemctl stop splicer-cohort.service

# Stop the Telegram bot
sudo systemctl stop splicer-cohort-bot.service

# Stop both
sudo systemctl stop splicer-cohort.service splicer-cohort-bot.service
```

### Restarting Services

```bash
# Restart after configuration changes
sudo systemctl restart splicer-cohort.service
sudo systemctl restart splicer-cohort-bot.service
```

### Checking Status

```bash
# Check service status
sudo systemctl status splicer-cohort.service
sudo systemctl status splicer-cohort-bot.service

# Check if services are running
systemctl is-active splicer-cohort.service
systemctl is-active splicer-cohort-bot.service
```

### Viewing Logs

```bash
# View live logs (follow mode)
sudo journalctl -u splicer-cohort.service -f
sudo journalctl -u splicer-cohort-bot.service -f

# View last 50 lines
sudo journalctl -u splicer-cohort.service -n 50
sudo journalctl -u splicer-cohort-bot.service -n 50

# View logs since today
sudo journalctl -u splicer-cohort.service --since today

# View logs for both services
sudo journalctl -u splicer-cohort.service -u splicer-cohort-bot.service -f
```

---

## Verification and Testing

### Test 1: Check System Health

```bash
# Test API health endpoint
curl http://localhost:8000/health

# Expected output:
# {"status":"ok","database":"connected","ai_provider":"ollama"}
```

### Test 2: Verify Ollama Integration

```bash
# Check Ollama is running
systemctl status ollama

# Test Ollama directly
curl http://localhost:11434/api/generate -d '{
  "model": "llama2",
  "prompt": "Hello, how are you?",
  "stream": false
}'
```

### Test 3: Test Telegram Bot

1. Open Telegram and search for your bot (use the username you gave it)
2. Send `/start` command
3. Send `/help` to see available commands
4. Try `/chat Hello bot!` to test AI interaction

### Test 4: Check Database

```bash
# Verify database exists and has correct permissions
ls -la /opt/cohort-ai-vps-daemon/database.db

# Check database size (should grow as you use it)
du -h /opt/cohort-ai-vps-daemon/database.db
```

### Test 5: API Endpoints

```bash
# Get API status
curl http://localhost:8000/status

# Check API docs (open in browser)
# http://localhost:8000/docs
```

---

## Troubleshooting

### Issue: Service Won't Start

```bash
# Check detailed error logs
sudo journalctl -u splicer-cohort.service -xe

# Check Python environment
cd /opt/cohort-ai-vps-daemon
sudo -u cohort bash -c 'source venv/bin/activate && python --version'

# Verify dependencies
sudo -u cohort bash -c 'source venv/bin/activate && pip list'
```

### Issue: Bot Not Responding

```bash
# Check bot service logs
sudo journalctl -u splicer-cohort-bot.service -n 100

# Verify bot token
sudo cat /opt/cohort-ai-vps-daemon/.bot_token

# Test bot token manually
TOKEN=$(sudo cat /opt/cohort-ai-vps-daemon/.bot_token)
curl "https://api.telegram.org/bot${TOKEN}/getMe"
```

### Issue: Ollama Connection Failed

```bash
# Check Ollama service
systemctl status ollama

# Restart Ollama
sudo systemctl restart ollama

# Test Ollama connection
curl http://localhost:11434/api/tags

# Check Ollama logs
sudo journalctl -u ollama -n 50
```

### Issue: Database Errors

```bash
# Check database file permissions
ls -la /opt/cohort-ai-vps-daemon/database.db

# Fix permissions if needed
sudo chown cohort:cohort /opt/cohort-ai-vps-daemon/database.db
sudo chmod 640 /opt/cohort-ai-vps-daemon/database.db

# Reinitialize database (WARNING: destroys data)
cd /opt/cohort-ai-vps-daemon
sudo rm database.db
sudo -u cohort bash -c 'source venv/bin/activate && python -c "from database import initialize_db; import asyncio; asyncio.run(initialize_db())"'
```

### Issue: High Memory Usage

```bash
# Check resource usage
systemctl status splicer-cohort.service

# View memory usage
ps aux | grep python

# Adjust memory limits in service file
sudo nano /etc/systemd/system/splicer-cohort.service
# Edit MemoryLimit and MemoryHigh values

# Reload and restart
sudo systemctl daemon-reload
sudo systemctl restart splicer-cohort.service
```

### Issue: Permission Denied Errors

```bash
# Fix all permissions
sudo chown -R cohort:cohort /opt/cohort-ai-vps-daemon
sudo chown -R cohort:cohort /var/log/cohort-daemon
sudo chmod 750 /opt/cohort-ai-vps-daemon
sudo chmod 640 /opt/cohort-ai-vps-daemon/*.json
sudo chmod 600 /opt/cohort-ai-vps-daemon/.bot_token
```

---

## Advanced Configuration

### Using Cloud AI Providers

#### OpenAI (GPT)

1. Get API key from https://platform.openai.com/api-keys
2. Edit config:

```bash
sudo nano /opt/cohort-ai-vps-daemon/config.json
```

3. Update:

```json
"ai": {
  "default_provider": "openai",
  "providers": {
    "openai": {
      "api_key": "sk-your-actual-key-here",
      "model": "gpt-4",  // or "gpt-3.5-turbo"
      "enabled": true
    }
  }
}
```

4. Restart service:

```bash
sudo systemctl restart splicer-cohort.service
```

#### Anthropic (Claude)

1. Get API key from https://console.anthropic.com/
2. Edit config similar to OpenAI above
3. Set `"default_provider": "claude"`

### Enabling External API Access

```bash
# Edit config.json
sudo nano /opt/cohort-ai-vps-daemon/config.json

# Change host from 127.0.0.1 to 0.0.0.0
"api": {
  "host": "0.0.0.0",
  "port": 8000
}

# Allow through firewall
sudo ufw allow 8000/tcp

# Restart service
sudo systemctl restart splicer-cohort.service
```

### Webhook Mode for Telegram Bot

Instead of polling, use webhooks for better performance:

1. Get a domain name and SSL certificate
2. Edit `config.json`:

```json
"bot": {
  "telegram": {
    "enable_webhook": true,
    "webhook_url": "https://your-domain.com/webhook",
    "webhook_port": 8080
  }
}
```

3. Configure reverse proxy (nginx/caddy)
4. Restart bot service

---

## Maintenance

### Regular Maintenance Tasks

#### Daily Checks

```bash
# Check service status
sudo systemctl status splicer-cohort.service splicer-cohort-bot.service

# Check disk space
df -h

# Check logs for errors
sudo journalctl -u splicer-cohort.service --since today | grep -i error
```

#### Weekly Tasks

```bash
# Update system packages
sudo pacman -Syu

# Check log sizes
du -h /var/log/cohort-daemon/

# Review database size
du -h /opt/cohort-ai-vps-daemon/database.db
```

#### Monthly Tasks

```bash
# Update Python dependencies
cd /opt/cohort-ai-vps-daemon
sudo -u cohort bash -c 'source venv/bin/activate && pip list --outdated'
sudo -u cohort bash -c 'source venv/bin/activate && pip install --upgrade -r requirements.txt'

# Restart services
sudo systemctl restart splicer-cohort.service splicer-cohort-bot.service

# Backup database
sudo cp /opt/cohort-ai-vps-daemon/database.db \
       /opt/cohort-ai-vps-daemon/database.db.backup.$(date +%Y%m%d)
```

### Backup

```bash
# Create backup directory
sudo mkdir -p /backup/cohort-daemon

# Backup script
sudo tee /usr/local/bin/backup-cohort.sh > /dev/null << 'EOF'
#!/bin/bash
BACKUP_DIR="/backup/cohort-daemon"
DATE=$(date +%Y%m%d_%H%M%S)

# Stop services
systemctl stop splicer-cohort.service splicer-cohort-bot.service

# Create backup
tar -czf "$BACKUP_DIR/cohort-backup-$DATE.tar.gz" \
    /opt/cohort-ai-vps-daemon/database.db \
    /opt/cohort-ai-vps-daemon/config.json \
    /opt/cohort-ai-vps-daemon/api_config.json \
    /opt/cohort-ai-vps-daemon/bot_config.json \
    /opt/cohort-ai-vps-daemon/.bot_token

# Start services
systemctl start splicer-cohort.service splicer-cohort-bot.service

# Keep only last 7 backups
ls -t "$BACKUP_DIR"/cohort-backup-*.tar.gz | tail -n +8 | xargs rm -f

echo "Backup completed: cohort-backup-$DATE.tar.gz"
EOF

# Make executable
sudo chmod +x /usr/local/bin/backup-cohort.sh

# Run backup
sudo /usr/local/bin/backup-cohort.sh
```

---

## Uninstallation

### Complete Removal

```bash
# Stop and disable services
sudo systemctl stop splicer-cohort.service splicer-cohort-bot.service
sudo systemctl disable splicer-cohort.service splicer-cohort-bot.service

# Remove service files
sudo rm /etc/systemd/system/splicer-cohort.service
sudo rm /etc/systemd/system/splicer-cohort-bot.service
sudo systemctl daemon-reload

# Remove application directory
sudo rm -rf /opt/cohort-ai-vps-daemon

# Remove logs
sudo rm -rf /var/log/cohort-daemon

# Remove logrotate config
sudo rm /etc/logrotate.d/cohort-daemon

# Remove service user and group
sudo userdel cohort
sudo groupdel cohort

# Optional: Remove Ollama
sudo systemctl stop ollama
sudo systemctl disable ollama
sudo pacman -R ollama

# Optional: Remove Python packages
sudo pacman -R python python-pip python-virtualenv
```

---

## Additional Resources

- **README.md**: General project documentation
- **API Documentation**: http://localhost:8000/docs (when running)
- **Ollama Documentation**: https://ollama.ai/docs
- **Systemd Documentation**: https://www.freedesktop.org/software/systemd/man/
- **Arch Wiki**: https://wiki.archlinux.org/

---

## Support

For issues and questions:

1. Check logs: `sudo journalctl -u splicer-cohort.service -n 100`
2. Review this guide's troubleshooting section
3. Check the README.md file
4. Open an issue on GitHub

---

**Congratulations! Your Cohort AI Daemon is fully configured and running on Arch Linux! 🎉**
