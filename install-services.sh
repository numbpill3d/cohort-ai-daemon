#!/bin/bash
# Splicer's Cohort Service Installation Script
# This script installs and configures systemd services for the Splicer's Cohort daemon

set -e  # Exit on any error

# Configuration
SERVICE_DIR="/opt/cohort-ai-vps-daemon"
SERVICE_USER="cohort"
SERVICE_GROUP="cohort"
LOG_DIR="/var/log/cohort-daemon"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "This script must be run as root"
        exit 1
    fi
}

# Detect distribution
detect_distro() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        DISTRO=$ID
        log_info "Detected distribution: $NAME"
    else
        log_warning "Cannot detect distribution, assuming Ubuntu/Debian"
        DISTRO="ubuntu"
    fi
}

# Validate system requirements
validate_system() {
    log_info "Validating system requirements..."

    # Check if systemd is available
    if ! command -v systemctl &> /dev/null; then
        log_error "systemctl not found. This script requires systemd."
        exit 1
    fi

    # Check Python (both python3 and python)
    if command -v python3 &> /dev/null; then
        PYTHON_CMD="python3"
        log_info "Found python3"
    elif command -v python &> /dev/null; then
        PYTHON_CMD="python"
        log_info "Found python"
    else
        log_error "Python not found. Please install Python 3.9+"
        log_info "For Ubuntu/Debian: sudo apt install python3"
        log_info "For Arch/EndeavourOS: sudo pacman -S python"
        exit 1
    fi

    # Check Python version
    PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
    log_info "Python version: $PYTHON_VERSION"

    # Check pip (both pip3 and pip)
    if command -v pip3 &> /dev/null; then
        PIP_CMD="pip3"
        log_info "Found pip3"
    elif command -v pip &> /dev/null; then
        PIP_CMD="pip"
        log_info "Found pip"
    else
        log_error "pip not found. Please install pip."
        log_info "For Ubuntu/Debian: sudo apt install python3-pip"
        log_info "For Arch/EndeavourOS: sudo pacman -S python-pip"
        exit 1
    fi

    log_success "System requirements validated"
}

# Create service user and group
create_service_user() {
    log_info "Creating service user and group..."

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

    log_success "Service user and group configured"
}

# Create directories and set permissions
setup_directories() {
    log_info "Setting up directories..."

    # Create service directory
    mkdir -p "$SERVICE_DIR"
    chown "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR"
    chmod 755 "$SERVICE_DIR"

    # Create log directory
    mkdir -p "$LOG_DIR"
    chown "$SERVICE_USER:$SERVICE_GROUP" "$LOG_DIR"
    chmod 755 "$LOG_DIR"

    log_success "Directories configured"
}

# Validate configuration files
validate_config() {
    log_info "Validating configuration files..."

    local config_files=("config.json" "api_config.json" "bot_config.json")

    for config_file in "${config_files[@]}"; do
        if [[ ! -f "$SERVICE_DIR/$config_file" ]]; then
            log_warning "Configuration file $config_file not found in $SERVICE_DIR"
            log_warning "Please ensure configuration files are in place before starting services"
        else
            # Basic JSON validation
            if python3 -m json.tool "$SERVICE_DIR/$config_file" &>/dev/null; then
                log_success "Configuration file $config_file is valid JSON"
            else
                log_error "Configuration file $config_file contains invalid JSON"
                exit 1
            fi
        fi
    done
}

# Install systemd services
install_services() {
    log_info "Installing systemd services..."

    local service_files=("splicer-cohort.service" "splicer-cohort-bot.service")

    for service_file in "${service_files[@]}"; do
        if [[ ! -f "$service_file" ]]; then
            log_error "Service file $service_file not found in current directory"
            exit 1
        fi

        cp "$service_file" "/etc/systemd/system/"
        chmod 644 "/etc/systemd/system/$service_file"
        log_info "Installed service file: $service_file"
    done

    # Reload systemd daemon
    systemctl daemon-reload
    log_success "Systemd services installed and daemon reloaded"
}

# Configure log rotation
setup_logrotate() {
    log_info "Setting up log rotation..."

    cat > "/etc/logrotate.d/cohort-daemon" << EOF
/var/log/cohort-daemon/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 644 $SERVICE_USER $SERVICE_GROUP
    postrotate
        systemctl reload splicer-cohort.service || true
        systemctl reload splicer-cohort-bot.service || true
    endscript
}
EOF

    chmod 644 "/etc/logrotate.d/cohort-daemon"
    log_success "Log rotation configured"
}

# Set up security hardening
security_hardening() {
    log_info "Applying security hardening..."

    # Set secure permissions on service directory
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR"
    chmod -R 750 "$SERVICE_DIR"

    # Secure configuration files
    if [[ -f "$SERVICE_DIR/config.json" ]]; then
        chmod 640 "$SERVICE_DIR/config.json"
    fi
    if [[ -f "$SERVICE_DIR/bot_config.json" ]]; then
        chmod 640 "$SERVICE_DIR/bot_config.json"
    fi

    # Create .bot_token file if bot token environment variable exists
    if [[ -n "$TELEGRAM_BOT_TOKEN" ]]; then
        echo "$TELEGRAM_BOT_TOKEN" > "$SERVICE_DIR/.bot_token"
        chown "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR/.bot_token"
        chmod 600 "$SERVICE_DIR/.bot_token"
        log_info "Bot token file created from environment variable"
    fi

    log_success "Security hardening applied"
}

# Enable and start services
enable_services() {
    log_info "Enabling and starting services..."

    systemctl enable splicer-cohort.service
    systemctl enable splicer-cohort-bot.service

    log_success "Services enabled"
    log_warning "Services will be started after configuration validation"
    log_warning "Use 'systemctl start splicer-cohort.service' to start the main daemon"
    log_warning "Use 'systemctl start splicer-cohort-bot.service' to start the bot service"
}

# Main installation function
main() {
    log_info "Starting Splicer's Cohort Service Installation"

    check_root
    detect_distro
    validate_system
    create_service_user
    setup_directories
    validate_config
    install_services
    setup_logrotate
    security_hardening
    enable_services

    log_success "Installation completed successfully!"
    echo
    log_info "Next steps:"
    echo "  1. Copy your application files to $SERVICE_DIR"
    echo "  2. Ensure configuration files are properly set up"
    echo "  3. Set the TELEGRAM_BOT_TOKEN environment variable or create $SERVICE_DIR/.bot_token"
    echo "  4. Start services: systemctl start splicer-cohort.service splicer-cohort-bot.service"
    echo "  5. Check status: systemctl status splicer-cohort.service"
    echo
    log_info "Service management commands:"
    echo "  Start: systemctl start splicer-cohort{,-bot}.service"
    echo "  Stop: systemctl stop splicer-cohort{,-bot}.service"
    echo "  Restart: systemctl restart splicer-cohort{,-bot}.service"
    echo "  Status: systemctl status splicer-cohort{,-bot}.service"
    echo "  Logs: journalctl -u splicer-cohort{,-bot}.service -f"
}

# Run main function
main "$@"