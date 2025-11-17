#!/bin/bash
# =============================================================================
# Splicer's Cohort AI Daemon - Arch Linux/EndeavourOS Installation Script
# =============================================================================
# Complete automated installation for Arch Linux and EndeavourOS
# This script handles all dependencies, configuration, and service setup
#
# Usage:
#   sudo ./install-arch.sh
#   sudo ./install-arch.sh --skip-ollama    # Skip Ollama installation
#   sudo ./install-arch.sh --help           # Show help
#
# Requirements:
#   - Arch Linux or EndeavourOS
#   - Root/sudo access
#   - Internet connection
# =============================================================================

set -e  # Exit on any error

# =============================================================================
# CONFIGURATION VARIABLES
# =============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_DIR="/opt/cohort-ai-vps-daemon"
SERVICE_USER="cohort"
SERVICE_GROUP="cohort"
LOG_DIR="/var/log/cohort-daemon"
INSTALL_OLLAMA=true
PYTHON_CMD="python"
PIP_CMD="pip"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
NC='\033[0m' # No Color

# =============================================================================
# LOGGING FUNCTIONS
# =============================================================================
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[✓ SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[⚠ WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[✗ ERROR]${NC} $1"
}

log_step() {
    echo -e "\n${CYAN}==>${NC} ${MAGENTA}$1${NC}\n"
}

# =============================================================================
# ARGUMENT PARSING
# =============================================================================
parse_arguments() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            --skip-ollama)
                INSTALL_OLLAMA=false
                log_info "Ollama installation will be skipped"
                shift
                ;;
            --help|-h)
                cat << EOF
Splicer's Cohort AI Daemon - Arch Linux Installation Script

Usage:
    sudo ./install-arch.sh [OPTIONS]

Options:
    --skip-ollama    Skip Ollama installation (use if already installed)
    --help, -h       Show this help message

Description:
    This script automatically installs and configures the Splicer's Cohort
    AI daemon on Arch Linux or EndeavourOS systems. It handles:

    - System package installation
    - Python dependencies
    - Ollama AI runtime (optional)
    - Service user and directory creation
    - Systemd service configuration
    - Security hardening
    - Database initialization

Requirements:
    - Arch Linux or EndeavourOS
    - Root/sudo privileges
    - Active internet connection
    - 4GB+ RAM (8GB recommended)

Examples:
    # Full installation with Ollama
    sudo ./install-arch.sh

    # Install without Ollama
    sudo ./install-arch.sh --skip-ollama

For more information, see README.md
EOF
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                log_info "Use --help for usage information"
                exit 1
                ;;
        esac
    done
}

# =============================================================================
# SYSTEM CHECKS
# =============================================================================
check_root() {
    log_step "Checking root privileges"
    if [[ $EUID -ne 0 ]]; then
        log_error "This script must be run as root"
        log_info "Please run: sudo $0"
        exit 1
    fi
    log_success "Running with root privileges"
}

detect_distro() {
    log_step "Detecting Linux distribution"

    if [ -f /etc/os-release ]; then
        . /etc/os-release
        DISTRO=$ID
        DISTRO_NAME=$NAME
        log_info "Detected: $DISTRO_NAME"

        if [[ "$DISTRO" != "arch" && "$DISTRO" != "endeavouros" ]]; then
            log_warning "This script is optimized for Arch Linux and EndeavourOS"
            log_warning "Detected: $DISTRO_NAME"
            log_info "Continuing anyway..."
        else
            log_success "Supported distribution detected"
        fi
    else
        log_error "Cannot detect distribution (/etc/os-release not found)"
        exit 1
    fi
}

check_internet() {
    log_step "Checking internet connectivity"

    if ping -c 1 archlinux.org &> /dev/null || ping -c 1 8.8.8.8 &> /dev/null; then
        log_success "Internet connection available"
    else
        log_error "No internet connection detected"
        log_info "Please check your network connection and try again"
        exit 1
    fi
}

# =============================================================================
# SYSTEM PREPARATION
# =============================================================================
update_system() {
    log_step "Updating system packages"

    log_info "Running pacman -Syu..."
    pacman -Syu --noconfirm
    log_success "System packages updated"
}

install_system_packages() {
    log_step "Installing required system packages"

    local packages=(
        "python"
        "python-pip"
        "python-virtualenv"
        "git"
        "curl"
        "wget"
        "ufw"
        "base-devel"
        "sqlite"
        "openssl"
    )

    log_info "Installing: ${packages[*]}"
    pacman -S --needed --noconfirm "${packages[@]}"
    log_success "System packages installed"
}

install_ollama() {
    if [ "$INSTALL_OLLAMA" = false ]; then
        log_step "Skipping Ollama installation (--skip-ollama flag)"
        return
    fi

    log_step "Installing Ollama for local AI"

    if command -v ollama &> /dev/null; then
        log_warning "Ollama is already installed"
        ollama --version
    else
        log_info "Installing Ollama from official repositories..."
        pacman -S --needed --noconfirm ollama
        log_success "Ollama installed successfully"
    fi

    # Enable and start Ollama service
    log_info "Configuring Ollama service..."
    systemctl enable ollama
    systemctl start ollama

    # Wait for Ollama to start
    sleep 3

    if systemctl is-active --quiet ollama; then
        log_success "Ollama service is running"

        # Pull default model
        log_info "Pulling default model (llama2)... This may take several minutes"
        su - cohort -s /bin/bash -c "ollama pull llama2" 2>/dev/null || ollama pull llama2 || log_warning "Failed to pull llama2 model - you can do this manually later"
        log_success "Ollama setup complete"
    else
        log_warning "Ollama service failed to start - check logs with: journalctl -u ollama"
    fi
}

# =============================================================================
# USER AND DIRECTORY SETUP
# =============================================================================
create_service_user() {
    log_step "Creating service user and group"

    # Create group if it doesn't exist
    if ! getent group "$SERVICE_GROUP" &>/dev/null; then
        groupadd --system "$SERVICE_GROUP"
        log_info "Created group: $SERVICE_GROUP"
    else
        log_info "Group $SERVICE_GROUP already exists"
    fi

    # Create user if it doesn't exist
    if ! getent passwd "$SERVICE_USER" &>/dev/null; then
        useradd --system --shell /usr/sbin/nologin \
                --home-dir "$SERVICE_DIR" \
                --gid "$SERVICE_GROUP" \
                --comment "Splicer's Cohort Daemon" \
                "$SERVICE_USER"
        log_info "Created user: $SERVICE_USER"
    else
        log_info "User $SERVICE_USER already exists"
    fi

    log_success "Service user configured"
}

setup_directories() {
    log_step "Setting up directories and permissions"

    # Create service directory
    mkdir -p "$SERVICE_DIR"
    log_info "Created: $SERVICE_DIR"

    # Create log directory
    mkdir -p "$LOG_DIR"
    log_info "Created: $LOG_DIR"

    # Copy application files
    log_info "Copying application files..."
    rsync -av --exclude '.git' --exclude 'venv' --exclude '__pycache__' \
          --exclude '*.pyc' --exclude '.pytest_cache' \
          "$SCRIPT_DIR/" "$SERVICE_DIR/"

    # Set ownership
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR"
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$LOG_DIR"

    # Set permissions
    chmod 755 "$SERVICE_DIR"
    chmod 755 "$LOG_DIR"

    log_success "Directories configured"
}

# =============================================================================
# PYTHON ENVIRONMENT SETUP
# =============================================================================
setup_python_environment() {
    log_step "Setting up Python virtual environment"

    cd "$SERVICE_DIR"

    # Remove old venv if it exists
    if [ -d "venv" ]; then
        log_info "Removing old virtual environment..."
        rm -rf venv
    fi

    # Create new virtual environment
    log_info "Creating virtual environment..."
    su - "$SERVICE_USER" -s /bin/bash -c "cd $SERVICE_DIR && python -m venv venv"

    # Upgrade pip
    log_info "Upgrading pip..."
    su - "$SERVICE_USER" -s /bin/bash -c "cd $SERVICE_DIR && source venv/bin/activate && pip install --upgrade pip"

    # Install requirements
    log_info "Installing Python dependencies... This may take a few minutes"
    su - "$SERVICE_USER" -s /bin/bash -c "cd $SERVICE_DIR && source venv/bin/activate && pip install -r requirements.txt"

    log_success "Python environment configured"
}

# =============================================================================
# CONFIGURATION SETUP
# =============================================================================
setup_configuration() {
    log_step "Setting up configuration files"

    cd "$SERVICE_DIR"

    # Copy example configs if real ones don't exist
    if [ ! -f "config.json" ]; then
        if [ -f "config.json.example" ]; then
            log_info "Creating config.json from example..."
            cp config.json.example config.json
        else
            log_warning "config.json.example not found"
        fi
    else
        log_info "config.json already exists"
    fi

    if [ ! -f "api_config.json" ]; then
        if [ -f "api_config.json.example" ]; then
            log_info "Creating api_config.json from example..."
            cp api_config.json.example api_config.json
        else
            log_warning "api_config.json.example not found"
        fi
    else
        log_info "api_config.json already exists"
    fi

    if [ ! -f "bot_config.json" ]; then
        if [ -f "bot_config.json.example" ]; then
            log_info "Creating bot_config.json from example..."
            cp bot_config.json.example bot_config.json
        else
            log_warning "bot_config.json.example not found"
        fi
    else
        log_info "bot_config.json already exists"
    fi

    # Secure configuration files
    chmod 640 config.json api_config.json bot_config.json 2>/dev/null || true
    chown "$SERVICE_USER:$SERVICE_GROUP" config.json api_config.json bot_config.json 2>/dev/null || true

    log_success "Configuration files ready"
    log_warning "IMPORTANT: Edit configuration files in $SERVICE_DIR before starting services"
}

# =============================================================================
# DATABASE INITIALIZATION
# =============================================================================
initialize_database() {
    log_step "Initializing database"

    cd "$SERVICE_DIR"

    log_info "Running database initialization..."
    su - "$SERVICE_USER" -s /bin/bash -c "cd $SERVICE_DIR && source venv/bin/activate && python -c 'from database import initialize_db; import asyncio; asyncio.run(initialize_db())'" || log_warning "Database initialization failed - you may need to do this manually"

    # Set database permissions
    if [ -f "$SERVICE_DIR/database.db" ]; then
        chmod 640 "$SERVICE_DIR/database.db"
        chown "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR/database.db"
        log_success "Database initialized"
    else
        log_warning "Database file not created - check logs"
    fi
}

# =============================================================================
# SYSTEMD SERVICE INSTALLATION
# =============================================================================
install_systemd_services() {
    log_step "Installing systemd services"

    local service_files=("splicer-cohort.service" "splicer-cohort-bot.service")

    for service_file in "${service_files[@]}"; do
        if [[ -f "$SERVICE_DIR/$service_file" ]]; then
            log_info "Installing $service_file..."
            cp "$SERVICE_DIR/$service_file" "/etc/systemd/system/"
            chmod 644 "/etc/systemd/system/$service_file"
        else
            log_error "Service file not found: $SERVICE_DIR/$service_file"
            exit 1
        fi
    done

    # Reload systemd daemon
    systemctl daemon-reload
    log_success "Systemd services installed"

    # Enable services
    log_info "Enabling services..."
    systemctl enable splicer-cohort.service
    systemctl enable splicer-cohort-bot.service
    log_success "Services enabled"
}

# =============================================================================
# LOG ROTATION SETUP
# =============================================================================
setup_logrotate() {
    log_step "Configuring log rotation"

    cat > "/etc/logrotate.d/cohort-daemon" << EOF
$LOG_DIR/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 644 $SERVICE_USER $SERVICE_GROUP
    postrotate
        systemctl reload splicer-cohort.service 2>/dev/null || true
        systemctl reload splicer-cohort-bot.service 2>/dev/null || true
    endscript
}
EOF

    chmod 644 "/etc/logrotate.d/cohort-daemon"
    log_success "Log rotation configured"
}

# =============================================================================
# FIREWALL CONFIGURATION
# =============================================================================
setup_firewall() {
    log_step "Configuring firewall (UFW)"

    if command -v ufw &> /dev/null; then
        log_info "Enabling UFW firewall..."

        # Allow SSH
        ufw allow ssh

        # Allow API port (localhost only by default)
        # For external access, manually run: sudo ufw allow 8000/tcp

        # Enable UFW
        echo "y" | ufw enable || true

        log_success "Firewall configured"
        log_info "API is only accessible from localhost by default"
        log_info "To allow external access: sudo ufw allow 8000/tcp"
    else
        log_warning "UFW not found - firewall not configured"
    fi
}

# =============================================================================
# SECURITY HARDENING
# =============================================================================
apply_security_hardening() {
    log_step "Applying security hardening"

    # Set secure permissions on service directory
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR"
    chmod -R 750 "$SERVICE_DIR"

    # Secure configuration files
    chmod 640 "$SERVICE_DIR"/config.json 2>/dev/null || true
    chmod 640 "$SERVICE_DIR"/api_config.json 2>/dev/null || true
    chmod 640 "$SERVICE_DIR"/bot_config.json 2>/dev/null || true

    # Create secure .bot_token file placeholder
    if [ ! -f "$SERVICE_DIR/.bot_token" ]; then
        echo "YOUR_BOT_TOKEN_HERE" > "$SERVICE_DIR/.bot_token"
        chmod 600 "$SERVICE_DIR/.bot_token"
        chown "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR/.bot_token"
        log_info "Created .bot_token placeholder file"
    fi

    log_success "Security hardening applied"
}

# =============================================================================
# POST-INSTALLATION SUMMARY
# =============================================================================
print_summary() {
    log_step "Installation Complete!"

    cat << EOF

${GREEN}╔══════════════════════════════════════════════════════════════════╗
║                   INSTALLATION SUCCESSFUL!                       ║
╚══════════════════════════════════════════════════════════════════╝${NC}

${CYAN}📁 Installation Directory:${NC} $SERVICE_DIR
${CYAN}📊 Log Directory:${NC} $LOG_DIR
${CYAN}👤 Service User:${NC} $SERVICE_USER
${CYAN}🐍 Python:${NC} $(python --version 2>&1)

${YELLOW}⚠️  IMPORTANT NEXT STEPS:${NC}

${MAGENTA}1. Configure Your Telegram Bot Token:${NC}
   Edit: $SERVICE_DIR/.bot_token
   Or set in: $SERVICE_DIR/config.json

${MAGENTA}2. Configure API Keys (Optional):${NC}
   Edit: $SERVICE_DIR/config.json
   - OpenAI API key (for GPT models)
   - Anthropic API key (for Claude models)

${MAGENTA}3. Review Configuration:${NC}
   Edit: $SERVICE_DIR/config.json
   - Adjust AI provider settings
   - Configure memory and scheduler settings
   - Set security parameters

${MAGENTA}4. Start Services:${NC}
   ${CYAN}sudo systemctl start splicer-cohort.service${NC}
   ${CYAN}sudo systemctl start splicer-cohort-bot.service${NC}

${MAGENTA}5. Check Service Status:${NC}
   ${CYAN}sudo systemctl status splicer-cohort.service${NC}
   ${CYAN}sudo systemctl status splicer-cohort-bot.service${NC}

${MAGENTA}6. View Logs:${NC}
   ${CYAN}sudo journalctl -u splicer-cohort.service -f${NC}
   ${CYAN}sudo journalctl -u splicer-cohort-bot.service -f${NC}

${MAGENTA}7. Test API:${NC}
   ${CYAN}curl http://localhost:8000/health${NC}

${GREEN}📚 For detailed documentation, see:${NC}
   - README.md
   - API Documentation: http://localhost:8000/docs (after starting)

${GREEN}🔧 Service Management Commands:${NC}
   Start:   ${CYAN}sudo systemctl start splicer-cohort{,-bot}.service${NC}
   Stop:    ${CYAN}sudo systemctl stop splicer-cohort{,-bot}.service${NC}
   Restart: ${CYAN}sudo systemctl restart splicer-cohort{,-bot}.service${NC}
   Status:  ${CYAN}sudo systemctl status splicer-cohort{,-bot}.service${NC}
   Logs:    ${CYAN}sudo journalctl -u splicer-cohort.service -f${NC}

${GREEN}🎉 Your Cohort AI Daemon is ready to start!${NC}

EOF
}

# =============================================================================
# MAIN INSTALLATION FLOW
# =============================================================================
main() {
    clear
    cat << "EOF"
╔════════════════════════════════════════════════════════════════════╗
║                                                                    ║
║           Splicer's Cohort AI Daemon - Installation                ║
║                Arch Linux / EndeavourOS Edition                    ║
║                                                                    ║
╚════════════════════════════════════════════════════════════════════╝
EOF

    parse_arguments "$@"

    # System checks
    check_root
    detect_distro
    check_internet

    # Installation steps
    update_system
    install_system_packages
    install_ollama
    create_service_user
    setup_directories
    setup_python_environment
    setup_configuration
    initialize_database
    install_systemd_services
    setup_logrotate
    setup_firewall
    apply_security_hardening

    # Complete
    print_summary
}

# =============================================================================
# ERROR HANDLING
# =============================================================================
trap 'log_error "Installation failed at line $LINENO. Check the error above."' ERR

# Run main installation
main "$@"
