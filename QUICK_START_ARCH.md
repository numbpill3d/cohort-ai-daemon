# Cohort AI Daemon - Arch Linux Quick Start

> **Get up and running in 5 minutes on Arch Linux/EndeavourOS**

## 🚀 Fastest Installation

### One-Command Install

```bash
# Clone, install, and set up everything automatically
git clone https://github.com/your-repo/COHORT-AI-VPS-DAEMON.git && \
cd COHORT-AI-VPS-DAEMON && \
sudo ./install-arch.sh
```

### Configure Bot Token

```bash
# Get your bot token from @BotFather on Telegram, then:
sudo nano /opt/cohort-ai-vps-daemon/.bot_token
# Paste your token, save (Ctrl+X, Y, Enter)
```

### Start Services

```bash
sudo systemctl start splicer-cohort.service splicer-cohort-bot.service
```

### Verify

```bash
# Check status
sudo systemctl status splicer-cohort.service

# Test API
curl http://localhost:8000/health

# Test bot - send /start to your bot on Telegram
```

## 🎯 Essential Commands

### Service Management

```bash
# Start
sudo systemctl start splicer-cohort{,-bot}.service

# Stop
sudo systemctl stop splicer-cohort{,-bot}.service

# Restart
sudo systemctl restart splicer-cohort{,-bot}.service

# Status
sudo systemctl status splicer-cohort{,-bot}.service
```

### View Logs

```bash
# Live logs
sudo journalctl -u splicer-cohort.service -f

# Bot logs
sudo journalctl -u splicer-cohort-bot.service -f

# Last 50 lines
sudo journalctl -u splicer-cohort.service -n 50
```

### Configuration

```bash
# Main config
sudo nano /opt/cohort-ai-vps-daemon/config.json

# Bot token
sudo nano /opt/cohort-ai-vps-daemon/.bot_token

# After changes, restart:
sudo systemctl restart splicer-cohort{,-bot}.service
```

## 🔧 Common Tasks

### Add OpenAI Support

```bash
# Edit config
sudo nano /opt/cohort-ai-vps-daemon/config.json

# Find and update:
"ai": {
  "default_provider": "openai",
  "providers": {
    "openai": {
      "api_key": "sk-your-key-here",
      "enabled": true
    }
  }
}

# Restart
sudo systemctl restart splicer-cohort.service
```

### Check Ollama Models

```bash
# List models
ollama list

# Pull a model
ollama pull llama2

# Test a model
ollama run llama2 "Hello!"
```

### Backup Database

```bash
sudo cp /opt/cohort-ai-vps-daemon/database.db \
       /opt/cohort-ai-vps-daemon/database.db.backup
```

## 🐛 Quick Troubleshooting

### Service won't start

```bash
# Check logs for errors
sudo journalctl -u splicer-cohort.service -xe

# Verify config is valid JSON
python -m json.tool /opt/cohort-ai-vps-daemon/config.json
```

### Bot not responding

```bash
# Check bot logs
sudo journalctl -u splicer-cohort-bot.service -n 100

# Verify token
sudo cat /opt/cohort-ai-vps-daemon/.bot_token

# Test token
TOKEN=$(sudo cat /opt/cohort-ai-vps-daemon/.bot_token)
curl "https://api.telegram.org/bot${TOKEN}/getMe"
```

### Ollama issues

```bash
# Restart Ollama
sudo systemctl restart ollama

# Check status
systemctl status ollama

# Test connection
curl http://localhost:11434/api/tags
```

## 📚 Next Steps

1. **Configure AI providers** - Add OpenAI or Claude API keys
2. **Customize settings** - Adjust memory, scheduler, rate limits
3. **Review security** - Set up firewall rules, secure API keys
4. **Read full guide** - See ARCH_LINUX_GUIDE.md for detailed docs

## 📖 Full Documentation

- **Complete Guide**: [ARCH_LINUX_GUIDE.md](ARCH_LINUX_GUIDE.md)
- **General README**: [README.md](README.md)
- **API Docs**: http://localhost:8000/docs (when running)

## 💡 Key Locations

- **Install Directory**: `/opt/cohort-ai-vps-daemon`
- **Logs**: `/var/log/cohort-daemon` and `journalctl`
- **Database**: `/opt/cohort-ai-vps-daemon/database.db`
- **Config**: `/opt/cohort-ai-vps-daemon/config.json`
- **Service Files**: `/etc/systemd/system/splicer-cohort*.service`

---

**That's it! You're ready to go! 🎉**

For detailed information, see [ARCH_LINUX_GUIDE.md](ARCH_LINUX_GUIDE.md)
