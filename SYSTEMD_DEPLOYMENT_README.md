# Systemd Service Deployment Guide for Splicer's Cohort

## Overview

This guide provides complete instructions for deploying Splicer's Cohort daemon as systemd services on a VPS. The deployment includes automatic startup, process management, resource limits, and security hardening for production use.

## Architecture

The deployment consists of two systemd services:

1. **`splicer-cohort.service`** - Main FastAPI daemon providing REST API endpoints
2. **`splicer-cohort-bot.service`** - Telegram bot service for user interactions

## Prerequisites

### System Requirements
- Ubuntu/Debian, Arch Linux, EndeavourOS, or RHEL/CentOS Linux distribution
- systemd (most modern Linux distributions)
- Python 3.9 or higher (Python 3.11+ for Arch/EndeavourOS)
- Root or sudo access for installation

### Network Requirements
- Outbound internet access for AI providers and Telegram API
- Inbound access on port 8000 (configurable) for API
- SSH access for management (port 22)

## Quick Start

### 1. Prepare Your VPS

**For Ubuntu/Debian:**
```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install required packages
sudo apt install -y python3 python3-pip python3-venv ufw curl

# Install Python dependencies (adjust paths as needed)
cd /path/to/your/cohort/project
pip3 install -r requirements.txt
```

**For Arch Linux/EndeavourOS:**
```bash
# Update system
sudo pacman -Syu

# Install required packages
sudo pacman -S --needed python python-pip python-virtualenv ufw curl base-devel

# Install Python dependencies (adjust paths as needed)
cd /path/to/your/cohort/project
pip install -r requirements.txt
```

### 2. Configure Application

```bash
# Copy service files to project directory
cp splicer-cohort.service /path/to/your/project/
cp splicer-cohort-bot.service /path/to/your/project/

# Set up configuration files
# Ensure config.json, api_config.json, and bot_config.json exist
# Set your Telegram bot token in environment or .bot_token file
```

### 3. Run Installation Script

```bash
# Run as root (or with sudo)
sudo ./install-services.sh

# Or run individual steps if needed
sudo ./security-hardening.sh
```

### 4. Start Services

```bash
# Start services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service

# Check status
sudo systemctl status splicer-cohort.service
sudo systemctl status splicer-cohort-bot.service
```

## Detailed Installation

### Service File Configuration

#### splicer-cohort.service
```ini
[Unit]
Description=Splicer's Cohort AI Daemon
After=network.target
Wants=network.target

[Service]
Type=exec
User=cohort
Group=cohort
WorkingDirectory=/opt/cohort-ai-vps-daemon
Environment=PYTHONPATH=/opt/cohort-ai-vps-daemon
Environment=CONFIG_FILE=/opt/cohort-ai-vps-daemon/config.json
ExecStart=/usr/bin/python3 /opt/cohort-ai-vps-daemon/run_api.py --host 0.0.0.0 --port 8000 --workers 2
Restart=on-failure
CPUQuota=400%
MemoryLimit=8G
# Security and logging settings...

[Install]
WantedBy=multi-user.target
```

#### Key Configuration Options

- **Resource Limits**: CPU quota 400% (4 cores), Memory limit 8GB for VPS constraints
- **Security**: Non-root execution, restricted permissions, systemd security features
- **Restart Policy**: Automatic restart on failure with backoff
- **Environment**: Proper Python path and configuration file paths

### Directory Structure

```
/opt/cohort-ai-vps-daemon/
├── run_api.py                 # Main FastAPI application
├── bot/
│   └── main.py               # Telegram bot entry point
├── config.json               # Main configuration
├── api_config.json           # API-specific settings
├── bot_config.json           # Bot configuration
└── .bot_token                # Bot token (secure file)
```

### User and Permissions Setup

The installation script creates a dedicated `cohort` user with restricted permissions:

```bash
# Created during installation
useradd --system --shell /usr/sbin/nologin \
        --home-dir /opt/cohort-ai-vps-daemon \
        --gid cohort --comment "Splicer's Cohort Daemon" \
        cohort
```

## Service Management

### Using the Management Script

A comprehensive management script is provided:

```bash
# Make executable
chmod +x cohort-service-manager.sh

# Show status
./cohort-service-manager.sh status

# Start services
./cohort-service-manager.sh start

# Stop services
./cohort-service-manager.sh stop

# Restart services
./cohort-service-manager.sh restart

# View logs
./cohort-service-manager.sh logs splicer-cohort.service
./cohort-service-manager.sh logs splicer-cohort-bot.service --follow

# Health check
./cohort-service-manager.sh health
```

### Manual Systemd Commands

```bash
# Enable auto-start
sudo systemctl enable splicer-cohort.service
sudo systemctl enable splicer-cohort-bot.service

# Start services
sudo systemctl start splicer-cohort.service
sudo systemctl start splicer-cohort-bot.service

# Check status
sudo systemctl status splicer-cohort.service
sudo systemctl status splicer-cohort-bot.service

# View logs
sudo journalctl -u splicer-cohort.service -f
sudo journalctl -u splicer-cohort-bot.service -n 50

# Restart on configuration changes
sudo systemctl restart splicer-cohort.service
```

## Configuration

### Environment Variables

Services support environment variable configuration:

```bash
# Set before starting services
export TELEGRAM_BOT_TOKEN="your_bot_token_here"
export CONFIG_FILE="/opt/cohort-ai-vps-daemon/config.json"

# Or create .bot_token file
echo "your_bot_token_here" > /opt/cohort-ai-vps-daemon/.bot_token
chmod 600 /opt/cohort-ai-vps-daemon/.bot_token
```

### Configuration Files

Ensure these files exist and are properly configured:

- `config.json` - Main application configuration
- `api_config.json` - API-specific settings
- `bot_config.json` - Telegram bot configuration

## Security Features

### Applied Security Measures

1. **Service Isolation**: Dedicated user with minimal permissions
2. **File System Restrictions**: Limited read/write access
3. **Network Restrictions**: Restricted address families
4. **Kernel Hardening**: Security-focused sysctl parameters
5. **Firewall Configuration**: UFW/Firewalld rules
6. **SSH Hardening**: Disabled root login, key-only authentication
7. **Audit Logging**: Service access monitoring

### Security Hardening Script

Run additional security hardening:

```bash
sudo ./security-hardening.sh
```

This applies:
- Kernel security parameters
- Firewall rules
- SSH hardening
- Service disabling
- Audit logging setup
- Fail2Ban installation

## Monitoring and Troubleshooting

### Health Checks

```bash
# Service status
systemctl status splicer-cohort.service

# Resource usage
systemctl show splicer-cohort.service --property=CPUUsageNS,MemoryCurrent

# Journal logs
journalctl -u splicer-cohort.service --since "1 hour ago"

# API health check
curl http://localhost:8000/health
```

### Common Issues

#### Service Won't Start
```bash
# Check service logs
journalctl -u splicer-cohort.service -n 50

# Validate configuration
python3 -m json.tool config.json

# Check permissions
ls -la /opt/cohort-ai-vps-daemon/
```

#### Permission Denied
```bash
# Fix ownership
sudo chown -R cohort:cohort /opt/cohort-ai-vps-daemon/

# Check user exists
id cohort
```

#### Port Already in Use
```bash
# Check what's using the port
sudo netstat -tlnp | grep :8000

# Change port in service file or application config
sudo systemctl edit splicer-cohort.service
```

#### Database Connection Issues
```bash
# Check database service
sudo systemctl status postgresql

# Test connection
python3 -c "import database; print('DB OK')"
```

## Log Management

### Log Rotation

Automatic log rotation is configured via logrotate:

```bash
/etc/logrotate.d/cohort-daemon
```

### Viewing Logs

```bash
# Real-time logs
journalctl -u splicer-cohort.service -f

# Recent logs
journalctl -u splicer-cohort.service --since "today"

# Search logs
journalctl -u splicer-cohort.service | grep "ERROR"
```

## Backup and Recovery

### Configuration Backup
```bash
# Backup configurations
tar -czf backup-config-$(date +%Y%m%d).tar.gz \
    /opt/cohort-ai-vps-daemon/config.json \
    /opt/cohort-ai-vps-daemon/bot_config.json \
    /etc/systemd/system/splicer-cohort*.service
```

### Service Recovery
```bash
# Reload systemd after service file changes
sudo systemctl daemon-reload

# Reset failed services
sudo systemctl reset-failed
```

## Performance Tuning

### Resource Limits

For VPS with 4 cores and 16GB RAM:

```ini
# In service file
CPUQuota=400%        # 4 CPU cores
MemoryLimit=8G       # 8GB memory limit
MemoryHigh=6G        # Soft memory limit
TasksMax=100         # Max processes/threads
```

### Worker Configuration

Adjust FastAPI workers based on load:

```bash
# Edit service file
ExecStart=/usr/bin/python3 run_api.py --workers 4

# Reload and restart
sudo systemctl daemon-reload
sudo systemctl restart splicer-cohort.service
```

## Production Checklist

- [ ] System updated and hardened
- [ ] Services installed and enabled
- [ ] Configuration files validated
- [ ] Bot token configured securely
- [ ] Firewall configured
- [ ] Log rotation active
- [ ] Monitoring set up
- [ ] Backup strategy in place
- [ ] SSL/TLS configured (if needed)

## Support

### Useful Commands Summary

```bash
# Quick status check
./cohort-service-manager.sh status

# View all logs
journalctl -u splicer-cohort* --since "yesterday" | less

# Monitor resources
htop  # or top

# Test API
curl -X GET http://localhost:8000/status

# Check service dependencies
systemctl list-dependencies splicer-cohort.service
```

### Logs to Monitor

- `/var/log/syslog` - System logs
- `journalctl` - Service logs
- Application-specific logs (if configured)

## Advanced Configuration

### Custom Service Options

Edit service files for custom requirements:

```bash
sudo systemctl edit splicer-cohort.service
```

### Environment Overrides

```bash
# Override in service file
Environment=API_HOST=0.0.0.0
Environment=API_PORT=8000
Environment=DEBUG=false
```

### Multiple Instances

For load balancing or testing:

```bash
# Copy and modify service files
sudo cp splicer-cohort.service splicer-cohort-test.service
sudo systemctl edit splicer-cohort-test.service
```

---

**Note**: This deployment supports Ubuntu/Debian, Arch Linux, and EndeavourOS systems. Package manager commands are provided for both apt (Ubuntu/Debian) and pacman (Arch/EndeavourOS). For RHEL/CentOS, use yum or dnf instead and adjust paths as needed.