#!/bin/bash
# Security Hardening Script for Splicer's Cohort
# Applies additional security measures for production deployment

set -e  # Exit on error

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

# Secure file permissions
secure_permissions() {
    log_info "Securing file permissions..."

    # Service directory
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$SERVICE_DIR"
    find "$SERVICE_DIR" -type f -exec chmod 640 {} \;
    find "$SERVICE_DIR" -type d -exec chmod 750 {} \;

    # Make scripts executable if needed
    find "$SERVICE_DIR" -name "*.sh" -exec chmod 750 {} \;
    find "$SERVICE_DIR" -name "*.py" -exec chmod 750 {} \;

    # Secure configuration files
    chmod 600 "$SERVICE_DIR/config.json"
    chmod 600 "$SERVICE_DIR/bot_config.json"
    if [[ -f "$SERVICE_DIR/.bot_token" ]]; then
        chmod 600 "$SERVICE_DIR/.bot_token"
    fi

    # Secure log directory
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$LOG_DIR"
    chmod 750 "$LOG_DIR"

    log_success "File permissions secured"
}

# Configure firewall rules
configure_firewall() {
    log_info "Configuring firewall..."

    if command -v ufw &> /dev/null; then
        # UFW firewall
        ufw --force enable
        ufw default deny incoming
        ufw default allow outgoing

        # Allow SSH (assuming default port 22)
        ufw allow ssh

        # Allow HTTP for API
        ufw allow 8000/tcp

        # Allow HTTPS if needed
        # ufw allow 443/tcp

        ufw reload
        log_success "UFW firewall configured"

    elif command -v firewall-cmd &> /dev/null; then
        # Firewalld
        firewall-cmd --permanent --add-service=ssh
        firewall-cmd --permanent --add-port=8000/tcp
        firewall-cmd --reload
        log_success "Firewalld configured"

    else
        log_warning "No supported firewall found (ufw/firewalld)"
        log_warning "Please configure firewall manually"
    fi
}

# Disable unnecessary services
disable_services() {
    log_info "Disabling unnecessary services..."

    local services_to_disable=(
        "bluetooth.service"
        "cups.service"
        "avahi-daemon.service"
        "ModemManager.service"
    )

    for service in "${services_to_disable[@]}"; do
        if systemctl is-enabled --quiet "$service" 2>/dev/null; then
            systemctl disable "$service" || true
            log_info "Disabled $service"
        fi
    done

    log_success "Unnecessary services disabled"
}

# Configure SSH hardening
harden_ssh() {
    log_info "Hardening SSH configuration..."

    local ssh_config="/etc/ssh/sshd_config"

    if [[ -f "$ssh_config" ]]; then
        # Backup original config
        cp "$ssh_config" "${ssh_config}.backup.$(date +%Y%m%d_%H%M%S)"

        # Apply hardening settings
        sed -i 's/#PermitRootLogin yes/PermitRootLogin no/' "$ssh_config"
        sed -i 's/PermitRootLogin yes/PermitRootLogin no/' "$ssh_config"
        sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' "$ssh_config"
        sed -i 's/#PermitEmptyPasswords no/PermitEmptyPasswords no/' "$ssh_config"

        # Restart SSH service
        systemctl restart sshd
        log_success "SSH hardened"

    else
        log_warning "SSH config not found at $ssh_config"
    fi
}

# Configure kernel security settings
kernel_hardening() {
    log_info "Applying kernel security settings..."

    local sysctl_conf="/etc/sysctl.d/99-cohort-security.conf"

    cat > "$sysctl_conf" << EOF
# Kernel security hardening for Splicer's Cohort

# Disable IP forwarding
net.ipv4.ip_forward = 0
net.ipv6.conf.all.forwarding = 0

# Enable SYN flood protection
net.ipv4.tcp_syncookies = 1

# Disable ICMP redirects
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv6.conf.all.accept_redirects = 0
net.ipv6.conf.default.accept_redirects = 0

# Enable reverse path filtering
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1

# Disable source routing
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.default.accept_source_route = 0

# Ignore ICMP broadcast requests
net.ipv4.icmp_echo_ignore_broadcasts = 1

# Enable TCP SYN cookies
net.ipv4.tcp_syncookies = 1

# Log suspicious packets
net.ipv4.conf.all.log_martians = 1

# Memory randomization
kernel.randomize_va_space = 2

# Restrict dmesg access
kernel.dmesg_restrict = 1

# Hide kernel pointers
kernel.kptr_restrict = 1
EOF

    sysctl -p "$sysctl_conf"
    log_success "Kernel security settings applied"
}

# Install security updates
update_system() {
    log_info "Checking for security updates..."

    if command -v pacman &> /dev/null; then
        pacman -Syu --noconfirm
        log_success "System updated (pacman)"

    elif command -v apt-get &> /dev/null; then
        apt-get update && apt-get upgrade -y
        log_success "System updated (apt)"

    elif command -v yum &> /dev/null; then
        yum update -y
        log_success "System updated (yum)"

    elif command -v dnf &> /dev/null; then
        dnf update -y
        log_success "System updated (dnf)"

    else
        log_warning "Package manager not detected (pacman/apt/yum/dnf)"
        log_warning "Please update system manually"
    fi
}

# Configure audit logging
setup_audit() {
    log_info "Setting up audit logging..."

    if command -v auditctl &> /dev/null; then
        # Audit service directory access
        auditctl -w "$SERVICE_DIR" -p wa -k cohort_service

        # Audit service user actions
        auditctl -a always,exit -F arch=b64 -S execve -F uid="$SERVICE_USER" -k cohort_exec

        # Make audit rules persistent
        auditctl -l > /etc/audit/rules.d/cohort.rules

        log_success "Audit logging configured"

    else
        log_warning "auditd not installed"
        log_warning "Consider installing auditd for enhanced logging"
    fi
}

# Install intrusion detection (basic)
install_fail2ban() {
    log_info "Installing Fail2Ban..."

    if command -v pacman &> /dev/null; then
        pacman -S --noconfirm fail2ban || log_warning "Fail2Ban installation failed"
    elif command -v apt-get &> /dev/null; then
        apt-get install -y fail2ban
    elif command -v yum &> /dev/null; then
        yum install -y fail2ban
    elif command -v dnf &> /dev/null; then
        dnf install -y fail2ban
    fi

    if command -v fail2ban-client &> /dev/null; then
        systemctl enable fail2ban
        systemctl start fail2ban
        log_success "Fail2Ban installed and started"
    else
        log_warning "Fail2Ban installation failed or not available"
    fi
}

# Main hardening function
main() {
    log_info "Starting Security Hardening for Splicer's Cohort"

    check_root
    detect_distro
    secure_permissions
    configure_firewall
    disable_services
    harden_ssh
    kernel_hardening
    update_system
    setup_audit
    install_fail2ban

    log_success "Security hardening completed!"
    echo
    log_info "Security measures applied:"
    echo "  ✓ File permissions secured"
    echo "  ✓ Firewall configured"
    echo "  ✓ Unnecessary services disabled"
    echo "  ✓ SSH hardened"
    echo "  ✓ Kernel parameters set"
    echo "  ✓ System updated"
    echo "  ✓ Audit logging configured"
    echo "  ✓ Fail2Ban installed"
    echo
    log_info "Additional recommendations:"
    echo "  • Regularly update system packages"
    echo "  • Monitor logs with: journalctl -u splicer-cohort.service -f"
    echo "  • Use the service manager: ./cohort-service-manager.sh"
    echo "  • Consider installing additional monitoring tools"
}

# Run main function
main "$@"