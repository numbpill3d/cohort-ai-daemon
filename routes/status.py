"""
System Status and Health Endpoints

This module provides REST API endpoints for system monitoring including:
- Overall system status and health checks
- Component-specific health monitoring
- System metrics and performance data
- Real-time status updates via WebSocket
- System diagnostics and troubleshooting
"""

import logging
import psutil
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

from config import get_splicer_config, check_config_health
from config_validator import validate_configuration
from fastapi import APIRouter, HTTPException, Depends, status, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from .models import (
    SystemStatusResponse, HealthCheckResponse, SystemMetricsResponse,
    StatusComponentsResponse, BaseResponse, ComponentStatus, ComponentHealth
)
from .auth import APIKey, get_api_key, require_read
from core.ai_integration import provider_manager
from memory.storage import memory_storage
from scheduler.scheduler import scheduler
from database import AsyncSessionLocal

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

class StatusManager:
    """Manages system status and health monitoring"""

    def __init__(self):
        self.start_time = datetime.utcnow()
        self.websocket_connections: set = set()

    def get_uptime(self) -> float:
        """Get system uptime in seconds"""
        return (datetime.utcnow() - self.start_time).total_seconds()

    async def check_database_health(self) -> ComponentHealth:
        """Check database connectivity and health"""
        try:
            async with AsyncSessionLocal() as session:
                # Simple query to test database
                result = await session.execute("SELECT 1")
                await result.fetchone()

            return ComponentHealth(
                name="database",
                status=ComponentStatus.HEALTHY,
                message="Database connection successful",
                last_check=datetime.utcnow(),
                metrics={"connections": "active"}
            )
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return ComponentHealth(
                name="database",
                status=ComponentStatus.UNHEALTHY,
                message=f"Database connection failed: {str(e)}",
                last_check=datetime.utcnow()
            )

    async def check_ai_provider_health(self) -> ComponentHealth:
        """Check AI provider health"""
        try:
            # Check provider manager health
            await provider_manager.health_check()
            healthy_providers = sum(1 for status in provider_manager.health_status.values() if status)

            if healthy_providers > 0:
                return ComponentHealth(
                    name="ai_providers",
                    status=ComponentStatus.HEALTHY,
                    message=f"{healthy_providers} healthy AI providers",
                    last_check=datetime.utcnow(),
                    metrics={
                        "total_providers": len(provider_manager.providers),
                        "healthy_providers": healthy_providers
                    }
                )
            else:
                return ComponentHealth(
                    name="ai_providers",
                    status=ComponentStatus.UNHEALTHY,
                    message="No healthy AI providers available",
                    last_check=datetime.utcnow(),
                    metrics={
                        "total_providers": len(provider_manager.providers),
                        "healthy_providers": 0
                    }
                )
        except Exception as e:
            logger.error(f"AI provider health check failed: {e}")
            return ComponentHealth(
                name="ai_providers",
                status=ComponentStatus.UNHEALTHY,
                message=f"AI provider check failed: {str(e)}",
                last_check=datetime.utcnow()
            )

    async def check_scheduler_health(self) -> ComponentHealth:
        """Check scheduler health"""
        try:
            status_info = scheduler.get_status()

            if status_info["running"]:
                return ComponentHealth(
                    name="scheduler",
                    status=ComponentStatus.HEALTHY,
                    message=f"Scheduler running, {status_info['active_users']} active users",
                    last_check=datetime.utcnow(),
                    metrics=status_info
                )
            else:
                return ComponentHealth(
                    name="scheduler",
                    status=ComponentStatus.DEGRADED,
                    message="Scheduler not running",
                    last_check=datetime.utcnow(),
                    metrics=status_info
                )
        except Exception as e:
            logger.error(f"Scheduler health check failed: {e}")
            return ComponentHealth(
                name="scheduler",
                status=ComponentStatus.UNHEALTHY,
                message=f"Scheduler check failed: {str(e)}",
                last_check=datetime.utcnow()
            )

    async def check_memory_system_health(self) -> ComponentHealth:
        """Check memory system health"""
        try:
            # Try to get memory statistics
            stats = await memory_storage.get_memory_statistics(user_id=1)  # Test with dummy user

            return ComponentHealth(
                name="memory_system",
                status=ComponentStatus.HEALTHY,
                message="Memory system operational",
                last_check=datetime.utcnow(),
                metrics={"test_stats": bool(stats)}
            )
        except Exception as e:
            logger.error(f"Memory system health check failed: {e}")
            return ComponentHealth(
                name="memory_system",
                status=ComponentStatus.UNHEALTHY,
                message=f"Memory system check failed: {str(e)}",
                last_check=datetime.utcnow()
            )

    def get_system_metrics(self) -> Dict[str, Any]:
        """Get system resource metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)

            # Memory usage
            memory = psutil.virtual_memory()
            memory_usage = {
                "total": memory.total,
                "available": memory.available,
                "percent": memory.percent,
                "used": memory.used
            }

            # Disk usage
            disk = psutil.disk_usage('/')
            disk_usage = {
                "total": disk.total,
                "free": disk.free,
                "percent": disk.percent,
                "used": disk.used
            }

            # Network I/O
            network = psutil.net_io_counters()
            network_io = {
                "bytes_sent": network.bytes_sent,
                "bytes_recv": network.bytes_recv,
                "packets_sent": network.packets_sent,
                "packets_recv": network.packets_recv
            }

            return {
                "cpu_percent": cpu_percent,
                "memory": memory_usage,
                "disk": disk_usage,
                "network": network_io,
                "timestamp": datetime.utcnow().isoformat()
            }
        except Exception as e:
            logger.error(f"Error getting system metrics: {e}")
            return {"error": str(e)}
    async def check_config_health(self) -> ComponentHealth:
        """Check configuration system health"""
        try:
        # Check all components concurrently (including config)
        tasks = [
            self.check_database_health(),
            self.check_ai_provider_health(),
            self.check_scheduler_health(),
            self.check_memory_system_health(),
            self.check_config_health()
        ]
            # Get configuration health
            health_status = await check_config_health()
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                # Handle failed health checks
                component_names = ["database", "ai_providers", "scheduler", "memory_system", "configuration"]
                components.append(ComponentHealth(
                    name=component_names[i],
                    status=ComponentStatus.UNKNOWN,
                    message=f"Health check failed: {str(result)}",
                    last_check=datetime.utcnow()
                ))
            else:
                components.append(result)

            if health_status.get("status") == "healthy":
                return ComponentHealth(
                    name="configuration",
                    status=ComponentStatus.HEALTHY,
                    message="Configuration system healthy",
                    last_check=datetime.utcnow(),
                    metrics={
                        "auto_reload": health_status.get("details", {}).get("auto_reload_enabled", False),
                        "environment": health_status.get("details", {}).get("environment", "unknown")
                    }
                )
            else:
                return ComponentHealth(
                    name="configuration",
                    status=ComponentStatus.DEGRADED,
                    message=f"Configuration issues: {health_status.get('message', 'Unknown issues')}",
                    last_check=datetime.utcnow(),
                    metrics=health_status.get("details", {})
                )
        except Exception as e:
            logger.error(f"Configuration health check failed: {e}")
            return ComponentHealth(
                name="configuration",
                status=ComponentStatus.UNHEALTHY,
                message=f"Configuration check failed: {str(e)}",
                last_check=datetime.utcnow()
            )

    async def get_all_component_health(self) -> List[ComponentHealth]:
        """Get health status for all components"""
        components = []

        # Check all components concurrently
        tasks = [
            self.check_database_health(),
            self.check_ai_provider_health(),
            self.check_scheduler_health(),
            self.check_memory_system_health()
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                # Handle failed health checks
                component_names = ["database", "ai_providers", "scheduler", "memory_system"]
                components.append(ComponentHealth(
                    name=component_names[i],
                    status=ComponentStatus.UNKNOWN,
                    message=f"Health check failed: {str(result)}",
                    last_check=datetime.utcnow()
                ))
            else:
                components.append(result)

        return components

# Global status manager
status_manager = StatusManager()

@router.get("/", response_model=SystemStatusResponse, tags=["Status"])
@require_read
async def get_system_status(api_key: APIKey = Depends(get_api_key)) -> SystemStatusResponse:
    """
    Get overall system status.

    Returns comprehensive status information for all system components.
    """
    try:
        logger.info("System status request received")

        # Get component health
        components = await status_manager.get_all_component_health()

        # Determine overall status
        overall_status = ComponentStatus.HEALTHY
        for component in components:
            if component.status == ComponentStatus.UNHEALTHY:
                overall_status = ComponentStatus.UNHEALTHY
                break
            elif component.status == ComponentStatus.DEGRADED and overall_status == ComponentStatus.HEALTHY:
                overall_status = ComponentStatus.DEGRADED

        return SystemStatusResponse(
            success=True,
            overall_status=overall_status,
            components=components,
            uptime=status_manager.get_uptime(),
            version="1.0.0",
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error getting system status: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get system status: {str(e)}"
        )

@router.get("/health", response_model=HealthCheckResponse, tags=["Status"])
async def health_check() -> HealthCheckResponse:
    """
    Basic health check endpoint.

    No authentication required. Returns simple health status for load balancers.
    """
    try:
        # Quick health checks
        checks = {}

        # Database check
        try:
            async with AsyncSessionLocal() as session:
                await session.execute("SELECT 1")
            checks["database"] = "healthy"
        except:
            checks["database"] = "unhealthy"

        # AI provider check
        try:
            await provider_manager.health_check()
            healthy_count = sum(1 for status in provider_manager.health_status.values() if status)
            checks["ai_providers"] = f"{healthy_count}/{len(provider_manager.providers)} healthy"
        except:
            checks["ai_providers"] = "unhealthy"

        # Scheduler check
        try:
            scheduler_status = scheduler.get_status()
            checks["scheduler"] = "running" if scheduler_status["running"] else "stopped"
        except:
            checks["scheduler"] = "unknown"

        # Determine overall status
        overall_status = ComponentStatus.HEALTHY
        if any(check in ["unhealthy", "0/"] for check in checks.values()):
            overall_status = ComponentStatus.UNHEALTHY
        elif any("stopped" in str(check) for check in checks.values()):
            overall_status = ComponentStatus.DEGRADED

        return HealthCheckResponse(
            success=True,
            status=overall_status,
            checks=checks,
            uptime=status_manager.get_uptime(),
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Health check failed: {str(e)}", exc_info=True)
        return HealthCheckResponse(
            success=False,
            status=ComponentStatus.UNHEALTHY,
            checks={"error": str(e)},
            timestamp=datetime.utcnow()
        )

@router.get("/metrics", response_model=SystemMetricsResponse, tags=["Status"])
@require_read
async def get_system_metrics(api_key: APIKey = Depends(get_api_key)) -> SystemMetricsResponse:
    """
    Get detailed system metrics.

    Returns performance metrics, resource usage, and system statistics.
    """
    try:
        logger.info("System metrics request received")

        # Get system resource metrics
        system_metrics = status_manager.get_system_metrics()

        # Get API metrics (simplified - would need actual tracking)
        api_metrics = {
            "total_requests": 0,
            "requests_per_second": 0,
            "error_rate": 0
        }

        # Get component metrics
        components = await status_manager.get_all_component_health()

        # Count active users (simplified)
        active_users = len(scheduler.contact_history) if hasattr(scheduler, 'contact_history') else 0

        # Get memory and conversation counts (approximated)
        try:
            total_memories = len(await memory_storage.get_memories())
            total_conversations = len(await memory_storage.get_conversations(user_id=1))  # Test query
        except:
            total_memories = 0
            total_conversations = 0

        return SystemMetricsResponse(
            success=True,
            memory_usage=system_metrics.get("memory", {}),
            api_requests=api_metrics,
            active_users=active_users,
            total_conversations=total_conversations,
            total_memories=total_memories,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error getting system metrics: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get system metrics: {str(e)}"
        )

@router.get("/components", response_model=StatusComponentsResponse, tags=["Status"])
@require_read
async def get_component_status(api_key: APIKey = Depends(get_api_key)) -> StatusComponentsResponse:
    """
    Get individual component status.

    Returns detailed health information for each system component.
    """
    try:
        logger.info("Component status request received")

        components = await status_manager.get_all_component_health()

        return StatusComponentsResponse(
            success=True,
            components={comp.name: comp for comp in components},
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error getting component status: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get component status: {str(e)}"
        )

@router.websocket("/live")
async def websocket_status(websocket: WebSocket):
    """
    WebSocket endpoint for real-time status updates.

    Sends periodic status updates to connected clients.
    """
    await websocket.accept()
    status_manager.websocket_connections.add(websocket)

    try:
        while True:
            # Get current status
            components = await status_manager.get_all_component_health()

            status_data = {
                "overall_status": "healthy",
                "components": {comp.name: comp.dict() for comp in components},
                "uptime": status_manager.get_uptime(),
                "timestamp": datetime.utcnow().isoformat()
            }

            # Send status update
            await websocket.send_json(status_data)

            # Wait before next update
            await asyncio.sleep(5)

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
    finally:
@router.get("/config/health", response_model=BaseResponse, tags=["Status"])
@require_read
async def get_config_health(api_key: APIKey = Depends(get_api_key)) -> BaseResponse:
    """
    Get configuration health and validation status.

    Returns configuration health checks and validation results.
    """
    try:
        logger.info("Configuration health request received")

        # Get configuration health
        health_status = await check_config_health()

        return BaseResponse(
            success=True,
            message="Configuration health retrieved successfully",
            data=health_status,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error getting configuration health: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get configuration health: {str(e)}"
        )

@router.post("/config/validate", response_model=BaseResponse, tags=["Status"])
@require_read
async def validate_config(api_key: APIKey = Depends(get_api_key)) -> BaseResponse:
    """
    Validate current configuration.

    Returns detailed validation results for the current configuration.
    """
    try:
        logger.info("Configuration validation request received")

        # Get current configuration
        config = await get_splicer_config()

        # Validate configuration
        validation_result = validate_configuration(config)

        # Prepare response
        response_data = {
            "validation": validation_result,
            "config_loaded": config is not None
        }

        # Determine success based on validation
        success = validation_result.get("valid", False)
        message = "Configuration validation completed" + (" successfully" if success else " with errors")

        return BaseResponse(
            success=success,
            message=message,
            data=response_data,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error validating configuration: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to validate configuration: {str(e)}"
        )

@router.get("/config/status", response_model=BaseResponse, tags=["Status"])
@require_read
async def get_config_status(api_key: APIKey = Depends(get_api_key)) -> BaseResponse:
    """
    Get configuration status and summary.

    Returns configuration status, version, and key settings summary.
    """
    try:
        logger.info("Configuration status request received")

        # Get current configuration
        config = await get_splicer_config()

        if not config:
            return BaseResponse(
                success=False,
                message="Configuration not loaded",
                timestamp=datetime.utcnow()
            )

        # Create summary (without sensitive data)
        config_summary = {
            "environment": config.runtime.environment,
            "debug_mode": config.runtime.debug_mode,
            "auto_reload": config.runtime.auto_reload,
            "config_file": config.runtime.config_file,
            "components": {
                "database": "configured" if config.database.url and str(config.database.url) != "***masked***" else "not_configured",
                "ai_providers": {
                    "ollama": config.ai.ollama.enabled,
                    "openai": config.ai.openai.enabled,
                    "claude": config.ai.claude.enabled,
                    "default": config.ai.default_provider
                },
                "bot": {
                    "enabled": config.bot.telegram.bot_token is not None and str(config.bot.telegram.bot_token) != "***masked***",
                    "webhook_enabled": config.bot.telegram.enable_webhook
                },
                "scheduler": {
                    "enabled": config.scheduler.enabled,
                    "interval_range": f"{config.scheduler.interval_minutes_min}-{config.scheduler.interval_minutes_max}min"
                },
                "memory": {
                    "cleanup_enabled": config.memory.cleanup.auto_cleanup_enabled,
                    "compression_enabled": config.memory.compression.auto_compress_enabled
                },
                "api": {
                    "enabled": config.api.enabled,
                    "port": config.api.port
                },
                "logging": {
                    "level": config.logging.level,
                    "file_enabled": config.logging.enable_file
                },
                "health_checks": {
                    "enabled": config.health_check.enabled,
                    "interval": f"{config.health_check.interval_seconds}s"
                }
            }
        }

        return BaseResponse(
            success=True,
            message="Configuration status retrieved successfully",
            data=config_summary,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error getting configuration status: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get configuration status: {str(e)}"
        )
        status_manager.websocket_connections.discard(websocket)

@router.get("/diagnostics", response_model=BaseResponse, tags=["Status"])
@require_read
async def get_diagnostics(api_key: APIKey = Depends(get_api_key)) -> BaseResponse:
    """
    Get system diagnostics information.

    Returns detailed diagnostic information for troubleshooting.
    """
    try:
        logger.info("Diagnostics request received")

        # Get comprehensive system information
        diagnostics = {
            "system_metrics": status_manager.get_system_metrics(),
            "component_health": [comp.dict() for comp in await status_manager.get_all_component_health()],
            "scheduler_status": scheduler.get_status() if scheduler else {"error": "Scheduler not available"},
            "ai_providers": {
                "available": list(provider_manager.providers.keys()),
                "health_status": provider_manager.health_status
            },
            "uptime": status_manager.get_uptime(),
            "websocket_connections": len(status_manager.websocket_connections)
        }

        return BaseResponse(
            success=True,
            message="Diagnostics retrieved successfully",
            timestamp=datetime.utcnow()
        ).dict() | {"diagnostics": diagnostics}

    except Exception as e:
        logger.error(f"Error getting diagnostics: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get diagnostics: {str(e)}"
        )