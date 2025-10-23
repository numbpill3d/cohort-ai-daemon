"""
Test Context Manager for Cohort AI Daemon

This module provides tests for the context manager functionality.
"""

import asyncio
import unittest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from context_manager import (
    ContextManager,
    ContextType,
    ContextFormat,
    ContextEntry,
    AssembledContext,
    LRUCache
)


class TestLRUCache(unittest.TestCase):
    """Test cases for LRU cache functionality"""

    def setUp(self):
        self.cache = LRUCache(capacity=3, ttl=30)

    def test_put_and_get(self):
        """Test basic put and get operations"""
        self.cache.put("key1", "value1")
        self.assertEqual(self.cache.get("key1"), "value1")

    def test_capacity_limit(self):
        """Test cache capacity limits"""
        self.cache.put("key1", "value1")
        self.cache.put("key2", "value2")
        self.cache.put("key3", "value3")
        self.cache.put("key4", "value4")  # Should evict key1

        self.assertIsNone(self.cache.get("key1"))
        self.assertEqual(self.cache.get("key2"), "value2")
        self.assertEqual(self.cache.get("key3"), "value3")
        self.assertEqual(self.cache.get("key4"), "value4")

    def test_ttl_expiration(self):
        """Test TTL expiration"""
        self.cache.put("key1", "value1")
        with patch('time.time', return_value=100):
            self.assertEqual(self.cache.get("key1"), "value1")

        # Simulate time passing beyond TTL
        with patch('time.time', return_value=131):  # 31 seconds later
            self.assertIsNone(self.cache.get("key1"))


class TestContextManager(unittest.TestCase):
    """Test cases for context manager functionality"""

    def setUp(self):
        """Set up test fixtures"""
        self.context_manager = ContextManager()

        # Mock memory storage
        self.mock_storage = MagicMock()
        self.context_manager.storage = self.mock_storage

        # Mock reflection manager
        self.mock_reflection_mgr = MagicMock()
        self.context_manager.reflection_mgr = self.mock_reflection_mgr

        # Mock config
        self.mock_config = MagicMock()
        self.context_manager.config = self.mock_config

    async def asyncSetUp(self):
        """Async setup if needed"""
        pass

    def test_assemble_context_validation(self):
        """Test context assembly validation"""
        # Test invalid user_id
        with self.assertRaises(ValueError):
            asyncio.run(self.context_manager.assemble_context(user_id=0))

        with self.assertRaises(ValueError):
            asyncio.run(self.context_manager.assemble_context(user_id=-1))

    @patch('context_manager.time.time')
    def test_assemble_context_basic(self, mock_time):
        """Test basic context assembly functionality"""
        mock_time.return_value = 1000

        # Mock storage responses
        self.mock_storage.get_memories.return_value = [
            MagicMock(
                memory_id=1,
                user_id=1,
                memory_type="observation",
                content="Test memory content",
                importance_score=8,
                created_at=datetime.now()
            )
        ]

        self.mock_storage.get_user_preferences.return_value = {
            "communication_style": "formal"
        }

        self.mock_storage.get_conversations.return_value = []

        # Run assembly
        result = asyncio.run(self.context_manager.assemble_context(user_id=1))

        # Verify result structure
        self.assertIsInstance(result, AssembledContext)
        self.assertEqual(result.user_id, 1)
        self.assertEqual(result.context_type, ContextType.BRIEF)
        self.assertIsInstance(result.entries, list)
        self.assertGreaterEqual(result.total_tokens, 0)

    def test_format_entry_content(self):
        """Test entry content formatting"""
        entry = ContextEntry(
            content="Test content",
            memory_type="observation",
            importance_score=7,
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            relevance_score=0.8
        )

        # Test CHAT format
        chat_format = self.context_manager._format_entry_content(entry, ContextFormat.CHAT)
        self.assertIn("[2024-01-01 12:00]", chat_format)
        self.assertIn("[OBSERVATION]", chat_format)
        self.assertIn("Test content", chat_format)

        # Test INSTRUCTION format
        inst_format = self.context_manager._format_entry_content(entry, ContextFormat.INSTRUCTION)
        self.assertIn("Memory Type: observation", inst_format)
        self.assertIn("Importance: 7/10", inst_format)
        self.assertIn("Relevance Score: 0.80", inst_format)

        # Test DOCUMENT format
        doc_format = self.context_manager._format_entry_content(entry, ContextFormat.DOCUMENT)
        self.assertIn("=== observation (2024-01-01 12:00) ===", doc_format)

    def test_cache_key_generation(self):
        """Test cache key generation"""
        key1 = self.context_manager._generate_cache_key(1, ContextType.BRIEF, "topic")
        key2 = self.context_manager._generate_cache_key(1, ContextType.BRIEF, "topic")
        key3 = self.context_manager._generate_cache_key(2, ContextType.BRIEF, "topic")

        # Same parameters should generate same key
        self.assertEqual(key1, key2)
        # Different user should generate different key
        self.assertNotEqual(key1, key3)

    def test_token_limits(self):
        """Test provider token limits"""
        self.assertEqual(self.context_manager._get_provider_token_limit("ollama"), 8192)
        self.assertEqual(self.context_manager._get_provider_token_limit("openai"), 4096)
        self.assertEqual(self.context_manager._get_provider_token_limit("anthropic"), 100000)
        self.assertEqual(self.context_manager._get_provider_token_limit("unknown"), 2048)


if __name__ == '__main__':
    # Run tests
    unittest.main()