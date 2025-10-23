#!/usr/bin/env python3
"""
API Integration Tests for Splicer's Cohort Daemon

This script tests the basic functionality of the API endpoints to ensure
proper integration with the existing memory, AI, and scheduler systems.
"""

import asyncio
import sys
import os
from typing import Dict, Any

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_database_connection():
    """Test database connectivity"""
    try:
        from database import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            result = await session.execute("SELECT 1")
            await result.fetchone()
        print("✅ Database connection successful")
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False

async def test_memory_storage():
    """Test memory storage functionality"""
    try:
        from memory.storage import memory_storage

        # Test getting memories (should not fail even if empty)
        memories = await memory_storage.get_memories()
        print(f"✅ Memory storage accessible, found {len(memories)} memories")

        # Test adding a memory
        memory_id = await memory_storage.add_memory(
            user_id=1,
            memory_type="test",
            content="Test memory for API integration"
        )

        if memory_id:
            print(f"✅ Memory creation successful, ID: {memory_id}")

            # Test retrieving the memory
            test_memories = await memory_storage.get_memories(user_id=1)
            if test_memories:
                print(f"✅ Memory retrieval successful, found {len(test_memories)} memories for user 1")

            # Clean up test memory
            await memory_storage.delete_memory(memory_id)
            print("✅ Test memory cleanup successful")
        else:
            print("⚠️ Memory creation returned None (may be due to validation)")

        return True
    except Exception as e:
        print(f"❌ Memory storage test failed: {e}")
        return False

async def test_ai_integration():
    """Test AI integration"""
    try:
        from core.ai_integration import provider_manager

        # Test provider manager initialization
        await provider_manager.health_check()
        print(f"✅ AI provider manager initialized, providers: {list(provider_manager.providers.keys())}")

        # Test getting a provider
        provider = await provider_manager.get_healthy_provider()
        if provider:
            print(f"✅ Healthy AI provider found: {getattr(provider, 'current_model', 'unknown')}")
        else:
            print("⚠️ No healthy AI provider available (may be expected if Ollama not running)")

        return True
    except Exception as e:
        print(f"❌ AI integration test failed: {e}")
        return False

async def test_scheduler():
    """Test scheduler functionality"""
    try:
        from scheduler.scheduler import scheduler

        # Test scheduler status
        status = scheduler.get_status()
        print(f"✅ Scheduler status retrieved: {status['state']}")

        return True
    except Exception as e:
        print(f"❌ Scheduler test failed: {e}")
        return False

async def test_reflection_manager():
    """Test reflection manager"""
    try:
        from memory.reflection_manager import reflection_manager

        # Test reflection manager initialization
        print("✅ Reflection manager imported successfully")

        return True
    except Exception as e:
        print(f"❌ Reflection manager test failed: {e}")
        return False

async def test_api_imports():
    """Test API module imports"""
    try:
        from routes.api import app
        from routes.models import BaseResponse, ChatRequest
        from routes.auth import auth_manager
        print("✅ All API modules imported successfully")
        print(f"✅ FastAPI app created: {app.title}")
        return True
    except Exception as e:
        print(f"❌ API import test failed: {e}")
        return False

async def test_context_manager():
    """Test context manager"""
    try:
        from memory.context_manager import context_manager
        print("✅ Context manager imported successfully")
        return True
    except Exception as e:
        print(f"❌ Context manager test failed: {e}")
        return False

async def test_api_config():
    """Test API configuration"""
    try:
        # Test default API key
        from routes.auth import auth_manager

        # Check if default key exists
        api_key = auth_manager.api_keys.get('default')
        if api_key:
            print(f"✅ Default API key configured: {api_key.name}")
        else:
            print("⚠️ No default API key found")

        return True
    except Exception as e:
        print(f"❌ API config test failed: {e}")
        return False

async def run_integration_tests():
    """Run all integration tests"""
    print("🚀 Starting API Integration Tests for Splicer's Cohort Daemon")
    print("=" * 60)

    tests = [
        ("Database Connection", test_database_connection),
        ("Memory Storage", test_memory_storage),
        ("AI Integration", test_ai_integration),
        ("Scheduler", test_scheduler),
        ("Reflection Manager", test_reflection_manager),
        ("API Module Imports", test_api_imports),
        ("Context Manager", test_context_manager),
        ("API Configuration", test_api_config),
    ]

    results = []
    for test_name, test_func in tests:
        print(f"\n🧪 Testing {test_name}...")
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} crashed: {e}")
            results.append((test_name, False))

    # Summary
    print("\n" + "=" * 60)
    print("📊 Test Results Summary:")
    print("=" * 60)

    passed = 0
    total = len(results)

    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
        if result:
            passed += 1

    print(f"\n🎯 Overall: {passed}/{total} tests passed")

    if passed == total:
        print("🎉 All integration tests passed! API is ready to run.")
        return True
    else:
        print("⚠️ Some tests failed. Check the output above for details.")
        print("💡 The API may still work, but some features might be limited.")
        return False

async def quick_api_test():
    """Quick test to verify the API can start"""
    try:
        print("\n🔥 Quick API Startup Test...")
        from routes.api import app

        # Check if the app has the expected attributes
        if hasattr(app, 'routes') and len(app.routes) > 0:
            print(f"✅ FastAPI app has {len(app.routes)} routes configured")
        else:
            print("⚠️ FastAPI app has no routes")

        # Check if authentication is working
        from routes.auth import auth_manager
        if auth_manager.api_keys:
            print(f"✅ Authentication configured with {len(auth_manager.api_keys)} API keys")
        else:
            print("⚠️ No API keys configured")

        return True
    except Exception as e:
        print(f"❌ Quick API test failed: {e}")
        return False

async def main():
    """Main test function"""
    print("Splicer's Cohort Daemon - API Integration Test Suite")
    print(f"Python version: {sys.version}")
    print(f"Working directory: {os.getcwd()}")

    # Run integration tests
    success = await run_integration_tests()

    # Quick API test
    await quick_api_test()

    print("\n" + "=" * 60)
    if success:
        print("🎉 Integration tests completed successfully!")
        print("\n🚀 To start the API server, run:")
        print("   python run_api.py --host 0.0.0.0 --port 8000")
        print("\n📖 API documentation will be available at:")
        print("   http://localhost:8000/docs")
        print("   http://localhost:8000/redoc")
        return 0
    else:
        print("⚠️ Some integration tests failed.")
        print("\n🔧 Check the following:")
        print("   - Database connectivity")
        print("   - AI provider configuration")
        print("   - Required dependencies")
        print("   - File permissions")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)