#!/usr/bin/env python3
"""
Splicer's Cohort API Server

This script runs the FastAPI server for the Splicer's Cohort daemon API endpoints.
It provides a REST API interface for web clients and external integrations.

Usage:
    python run_api.py --host 0.0.0.0 --port 8000
    python run_api.py --config api_config.json
    python run_api.py --help
"""

import argparse
import asyncio
import logging
import sys
import os
from typing import Optional

import uvicorn
from fastapi import FastAPI

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_app() -> FastAPI:
    """Create and configure the FastAPI application"""
    try:
        from routes.api import app
        return app
    except ImportError as e:
        logger.error(f"Failed to import API routes: {e}")
        logger.error("Make sure all route modules are properly implemented")
        sys.exit(1)

async def initialize_database():
    """Initialize the database if needed"""
    try:
        from database import initialize_db
        logger.info("Initializing database...")
        await initialize_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        # Don't exit - the API might work without database

async def initialize_scheduler():
    """Initialize the scheduler if needed"""
    try:
        from scheduler.scheduler import scheduler
        logger.info("Starting scheduler...")
        await scheduler.start()
        logger.info("Scheduler started successfully")
    except Exception as e:
        logger.error(f"Scheduler initialization failed: {e}")
        # Don't exit - the API might work without scheduler

def main():
    """Main application entry point"""
    parser = argparse.ArgumentParser(description="Splicer's Cohort API Server")

    # Server configuration
    parser.add_argument('--host', type=str, default='127.0.0.1',
                       help='Host to bind to (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=8000,
                       help='Port to bind to (default: 8000)')
    parser.add_argument('--workers', type=int, default=1,
                       help='Number of workers (default: 1)')

    # Configuration
    parser.add_argument('--config', type=str,
                       help='API configuration file path')
    parser.add_argument('--api-config', type=str, default='api_config.json',
                       help='API configuration file path (default: api_config.json)')

    # Development options
    parser.add_argument('--reload', action='store_true',
                       help='Enable auto-reload for development')
    parser.add_argument('--debug', action='store_true',
                       help='Enable debug mode')

    # Logging
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       default='INFO', help='Log level (default: INFO)')

    args = parser.parse_args()

    # Set log level
    logging.getLogger().setLevel(getattr(logging, args.log_level))

    # Set API configuration path
    if args.config:
        os.environ['API_CONFIG_PATH'] = args.config

    # Create FastAPI app
    app = create_app()

    # Set debug mode
    if args.debug:
        app.debug = True
        logger.setLevel(logging.DEBUG)

    # Initialize components
    async def startup():
        """Initialize components on startup"""
        await initialize_database()
        await initialize_scheduler()

    @app.on_event("startup")
    async def startup_event():
        """FastAPI startup event"""
        await startup()

    @app.on_event("shutdown")
    async def shutdown_event():
        """FastAPI shutdown event"""
        try:
            from scheduler.scheduler import scheduler
            await scheduler.stop()
            logger.info("Scheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}")

    # Server configuration
    server_config = {
        "host": args.host,
        "port": args.port,
        "workers": args.workers,
        "log_level": args.log_level.lower(),
    }

    if args.reload:
        server_config["reload"] = True
        server_config["reload_dirs"] = ["routes", "core", "memory", "scheduler"]

    # Print startup information
    logger.info("Starting Splicer's Cohort API Server...")
    logger.info(f"Host: {args.host}")
    logger.info(f"Port: {args.port}")
    logger.info(f"Workers: {args.workers}")
    logger.info(f"Debug mode: {args.debug}")
    logger.info(f"Auto-reload: {args.reload}")
    logger.info(f"Log level: {args.log_level}")
    logger.info("API Documentation available at: http://localhost:8000/docs")
    logger.info("Alternative docs at: http://localhost:8000/redoc")

    try:
        # Start the server
        uvicorn.run("run_api:app", **server_config)
    except KeyboardInterrupt:
        logger.info("Server shutdown requested")
    except Exception as e:
        logger.error(f"Server error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()