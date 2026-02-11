#!/bin/bash
# Splicer's Cohort Service Management Script
# Provides utilities for managing the systemd services

set -e  # Exit on error

# Configuration
MAIN_SERVICE="splicer-cohort.service"
BOT_SERVICE="splicer-cohort-bot.service"
SERVICES=("$MAIN_SERVICE" "$BOT_SERVICE")

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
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

log_header() {
    echo -e "${PURPLE}=== $1 ===${NC}"
}

# Check if systemctl is available
check_systemctl() {
    if ! command -v systemctl &> /dev/null; then
        log_error "systemctl not found. This script requires systemd."
        exit 1
    fi
}

# Show service status
show_status() {
    log_header "Service Status"
    for service in "${SERVICES[@]}"; do
        echo -n "Service: $service - "
        if systemctl is-active --quiet "$service"; then
            echo -e "${GREEN}ACTIVE${NC}"
        elif systemctl is-failed --quiet "$service"; then
            echo -e "${RED}FAILED${NC}"
        else
            echo -e "${YELLOW}INACTIVE${NC}"
        fi
    done
    echo
}

# Start services
start_services() {
    log_header "Starting Services"
    for service in "${SERVICES[@]}"; do
        log_info "Starting $service..."
        if sudo systemctl start "$service"; then
            log_success "$service started successfully"
        else
            log_error "Failed to start $service"
            return 1
        fi
    done
}

# Stop services
stop_services() {
    log_header "Stopping Services"
    for service in "${SERVICES[@]}"; do
        log_info "Stopping $service..."
        if sudo systemctl stop "$service"; then
            log_success "$service stopped successfully"
        else
            log_error "Failed to stop $service"
            return 1
        fi
    done
}

# Restart services
restart_services() {
    log_header "Restarting Services"
    for service in "${SERVICES[@]}"; do
        log_info "Restarting $service..."
        if sudo systemctl restart "$service"; then
            log_success "$service restarted successfully"
        else
            log_error "Failed to restart $service"
            return 1
        fi
    done
}

# Enable services
enable_services() {
    log_header "Enabling Services"
    for service in "${SERVICES[@]}"; do
        log_info "Enabling $service..."
        if sudo systemctl enable "$service"; then
            log_success "$service enabled successfully"
        else
            log_error "Failed to enable $service"
            return 1
        fi
    done
}

# Disable services
disable_services() {
    log_header "Disabling Services"
    for service in "${SERVICES[@]}"; do
        log_info "Disabling $service..."
        if sudo systemctl disable "$service"; then
            log_success "$service disabled successfully"
        else
            log_error "Failed to disable $service"
            return 1
        fi
    done
}

# Show logs
show_logs() {
    local service="$1"
    local lines="${2:-50}"
    local follow="${3:-false}"

    if [[ -z "$service" ]]; then
        log_error "Service name required for logs command"
        echo "Usage: $0 logs <service> [lines] [--follow]"
        exit 1
    fi

    log_header "Logs for $service (last $lines lines)"
    if [[ "$follow" == "true" ]]; then
        sudo journalctl -u "$service" -n "$lines" -f
    else
        sudo journalctl -u "$service" -n "$lines"
    fi
}

# Show detailed status
show_detailed_status() {
    log_header "Detailed Service Status"
    for service in "${SERVICES[@]}"; do
        echo "Service: $service"
        sudo systemctl status "$service" --no-pager
        echo
    done
}

# Health check
health_check() {
    log_header "Health Check"

    # Check if services are active
    for service in "${SERVICES[@]}"; do
        if ! systemctl is-active --quiet "$service"; then
            log_error "$service is not active"
            return 1
        fi
    done

    # Check if API is responding (basic check)
    if command -v curl &> /dev/null; then
        log_info "Checking API health..."
        if curl -s -f http://localhost:8000/health &>/dev/null; then
            log_success "API health check passed"
        else
            log_warning "API health check failed (might not have health endpoint)"
        fi
    fi

    log_success "All services appear healthy"
}

# Show usage
show_usage() {
    cat << EOF
Splicer's Cohort Service Manager

USAGE:
    $0 <command> [options]

COMMANDS:
    status              Show service status
    status-detailed     Show detailed service status
    start               Start all services
    stop                Stop all services
    restart             Restart all services
    enable              Enable services for auto-start
    disable             Disable auto-start
    logs <service> [lines] [--follow]
                        Show logs for service (default: 50 lines)
    health              Run health checks
    help                Show this help message

SERVICES:
    $MAIN_SERVICE       Main daemon service
    $BOT_SERVICE        Telegram bot service

EXAMPLES:
    $0 status
    $0 start
    $0 logs splicer-cohort.service
    $0 logs splicer-cohort.service 100 --follow
    $0 health

EOF
}

# Main function
main() {
    check_systemctl

    case "${1:-help}" in
        status)
            show_status
            ;;
        status-detailed)
            show_detailed_status
            ;;
        start)
            start_services
            ;;
        stop)
            stop_services
            ;;
        restart)
            restart_services
            ;;
        enable)
            enable_services
            ;;
        disable)
            disable_services
            ;;
        logs)
            shift
            local follow=false
            local lines=50

            while [[ $# -gt 0 ]]; do
                case $1 in
                    --follow)
                        follow=true
                        shift
                        ;;
                    *)
                        if [[ -z "$service" ]]; then
                            service="$1"
                        else
                            lines="$1"
                        fi
                        shift
                        ;;
                esac
            done

            show_logs "$service" "$lines" "$follow"
            ;;
        health)
            health_check
            ;;
        help|--help|-h)
            show_usage
            ;;
        *)
            log_error "Unknown command: $1"
            echo
            show_usage
            exit 1
            ;;
    esac
}

# Run main function
main "$@"