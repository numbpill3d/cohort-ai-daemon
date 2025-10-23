"""
Context Manager for Cohort AI Daemon

This module handles conversation context assembly and relevance scoring for 
Splicer's Cohort AI daemon. It integrates with memory storage and reflection 
manager systems to provide relevant context for AI conversations.

Features:
- Conversation context assembly with different context types
- Memory relevance scoring based on recency, importance, and context
- Context length management with token counting
- Multi-user context isolation
- Context caching for performance optimization
"""

import logging
import asyncio
import json
from typing import List, Dict, Any, Optional, Tuple, AsyncIterator
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from collections import OrderedDict
import hashlib
import time

from memory.storage import memory_storage
from memory.reflection_manager import reflection_manager, SummaryFormat
from core.models import Memory, Conversation
from core.ai_integration import TokenCounter
from memory.config import memory_config

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class ContextType(Enum):
    """Types of context assembly formats"""
    BRIEF = "brief"
    DETAILED = "detailed"
    FOCUSED = "focused"

class ContextFormat(Enum):
    """Formats for context presentation to AI providers"""
    CHAT = "chat"
    INSTRUCTION = "instruction"
    DOCUMENT = "document"

@dataclass
class ContextEntry:
    """Structured context entry with metadata"""
    content: str
    memory_type: str
    importance_score: int
    created_at: datetime
    relevance_score: float
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class AssembledContext:
    """Complete assembled context with metadata"""
    entries: List[ContextEntry]
    user_id: int
    context_type: ContextType
    total_tokens: int
    assembled_at: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

class LRUCache:
    """LRU Cache implementation for context caching"""
    
    def __init__(self, capacity: int = 100, ttl: int = 300):
        """
        Initialize LRU cache.
        
        Args:
            capacity: Maximum number of items to cache
            ttl: Time to live in seconds
        """
        self.capacity = capacity
        self.ttl = ttl
        self.cache = OrderedDict()
        self.timestamps = {}
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get item from cache if exists and not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached item or None if not found/expired
        """
        if key not in self.cache:
            return None
            
        # Check if expired
        if time.time() - self.timestamps[key] > self.ttl:
            self.cache.pop(key)
            self.timestamps.pop(key)
            return None
            
        # Move to end (most recently used)
        self.cache.move_to_end(key)
        return self.cache[key]
    
    def put(self, key: str, value: Any):
        """
        Put item in cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        # Remove expired entries
        current_time = time.time()
        expired_keys = [k for k, t in self.timestamps.items() if current_time - t > self.ttl]
        for k in expired_keys:
            self.cache.pop(k, None)
            self.timestamps.pop(k, None)
        
        # Add new entry
        self.cache[key] = value
        self.timestamps[key] = current_time
        self.cache.move_to_end(key)
        
        # Remove oldest if over capacity
        if len(self.cache) > self.capacity:
            oldest_key = next(iter(self.cache))
            self.cache.pop(oldest_key)
            self.timestamps.pop(oldest_key)
    
    def invalidate(self, key: str):
        """
        Remove item from cache.
        
        Args:
            key: Cache key to remove
        """
        self.cache.pop(key, None)
        self.timestamps.pop(key, None)
    
    def clear(self):
        """Clear all cached items."""
        self.cache.clear()
        self.timestamps.clear()

class ContextManager:
    """Main context manager coordinating all context operations"""
    
    def __init__(self):
        self.storage = memory_storage
        self.reflection_mgr = reflection_manager
        self.config = memory_config
        self.token_counter = TokenCounter()
        
        # Initialize cache
        cache_config = self.config.get("context_cache", {
            "capacity": 100,
            "ttl": 300  # 5 minutes
        })
        self.cache = LRUCache(
            capacity=cache_config.get("capacity", 100),
            ttl=cache_config.get("ttl", 300)
        )
        
        # Token limits for different providers
        self.provider_token_limits = {
            "ollama": 8192,
            "openai": 4096,
            "anthropic": 100000,
            "default": 2048
        }
        
        # Performance monitoring
        self.stats = {
            "cache_hits": 0,
            "cache_misses": 0,
            "assembly_times": [],
            "errors": 0
        }
    
    async def assemble_context(
        self,
        user_id: int,
        context_type: ContextType = ContextType.BRIEF,
        max_tokens: Optional[int] = None,
        topic: Optional[str] = None,
        format_type: ContextFormat = ContextFormat.CHAT,
        conversation_thread_id: Optional[int] = None
    ) -> AssembledContext:
        """
        Assemble relevant memories for AI conversation prompts.
        
        Args:
            user_id: ID of the user
            context_type: Type of context to assemble
            max_tokens: Maximum tokens for context (uses provider default if None)
            topic: Optional topic to focus context on
            format_type: Format for context presentation
            conversation_thread_id: Optional conversation thread ID for context
            
        Returns:
            Assembled context with metadata
            
        Raises:
            ValueError: If user_id is invalid
            Exception: For other unexpected errors
        """
        start_time = time.time()
        try:
            # Validate user_id
            if not isinstance(user_id, int) or user_id <= 0:
                raise ValueError(f"Invalid user_id: {user_id}")
            
            logger.info(f"Starting context assembly for user {user_id} with context type {context_type.value}")
            
            # Check cache first
            cache_key = self._generate_cache_key(user_id, context_type, topic, conversation_thread_id)
            cached_context = self.cache.get(cache_key)
            if cached_context:
                logger.info(f"Retrieved context from cache for user {user_id}")
                self.stats["cache_hits"] += 1
                return cached_context
            else:
                self.stats["cache_misses"] += 1
            
            # Get relevant memories
            memories = await self._get_relevant_memories(user_id, context_type, topic)
            logger.debug(f"Retrieved {len(memories)} memories for user {user_id}")
            
            # If conversation thread specified, get conversation context
            conversation_context = []
            if conversation_thread_id:
                conversation_context = await self._get_conversation_context(
                    user_id, conversation_thread_id
                )
                logger.debug(f"Retrieved {len(conversation_context)} conversation entries for user {user_id}")
            
            # Include user preferences and personality traits
            user_preferences = await self._get_user_preferences_context(user_id)
            logger.debug(f"Retrieved user preferences for user {user_id}: {user_preferences is not None}")
            
            # Include recent activity context
            recent_activity_context = await self._get_recent_activity_context(user_id)
            logger.debug(f"Retrieved {len(recent_activity_context)} recent activity entries for user {user_id}")
            
            # Calculate relevance scores
            scored_memories = await self._calculate_relevance_scores(memories, user_id, topic)
            logger.debug(f"Calculated relevance scores for {len(scored_memories)} memories")
            
            # Sort by relevance
            scored_memories.sort(key=lambda x: x.relevance_score, reverse=True)
            
            # Create context entries
            context_entries = [
                ContextEntry(
                    content=memory.content,
                    memory_type=memory.memory_type,
                    importance_score=memory.importance_score or 0,
                    created_at=memory.created_at,
                    relevance_score=score,
                    metadata={"memory_id": memory.memory_id}
                )
                for memory, score in scored_memories
            ]
            
            # Add conversation context entries
            for conv_entry in conversation_context:
                context_entries.append(conv_entry)
            
            # Add user preferences context
            if user_preferences:
                context_entries.append(user_preferences)
            
            # Add recent activity context
            context_entries.extend(recent_activity_context)
            
            # Truncate based on token limit
            if max_tokens is None:
                max_tokens = self._get_provider_token_limit()
            
            truncated_entries, total_tokens = await self._truncate_context_by_tokens(
                context_entries, max_tokens, format_type
            )
            
            # Record assembly time
            assembly_time = time.time() - start_time
            self.stats["assembly_times"].append(assembly_time)
            
            # Create assembled context
            assembled_context = AssembledContext(
                entries=truncated_entries,
                user_id=user_id,
                context_type=context_type,
                total_tokens=total_tokens,
                assembled_at=datetime.now(),
                metadata={
                    "topic": topic,
                    "format_type": format_type.value,
                    "conversation_thread_id": conversation_thread_id,
                    "original_count": len(context_entries),
                    "assembly_time_seconds": round(assembly_time, 3)
                }
            )
            
            # Cache the result
            self.cache.put(cache_key, assembled_context)
            
            logger.info(f"Assembled context for user {user_id} with {len(truncated_entries)} entries in {assembly_time:.3f}s")
            return assembled_context
            
        except ValueError as ve:
            logger.error(f"Validation error assembling context for user {user_id}: {str(ve)}")
            self.stats["errors"] += 1
            raise
        except Exception as e:
            logger.error(f"Unexpected error assembling context for user {user_id}: {str(e)}", exc_info=True)
            self.stats["errors"] += 1
            # Return empty context as fallback
            return AssembledContext(
                entries=[],
                user_id=user_id,
                context_type=context_type,
                total_tokens=0,
                assembled_at=datetime.now(),
                metadata={"error": str(e)}
            )
    
    async def _get_relevant_memories(
        self,
        user_id: int,
        context_type: ContextType,
        topic: Optional[str] = None
    ) -> List[Memory]:
        """
        Get relevant memories based on context type and topic.
        
        Args:
            user_id: ID of the user
            context_type: Type of context to assemble
            topic: Optional topic to focus on
            
        Returns:
            List of relevant memories
        """
        # Get memories with different strategies based on context type
        if context_type == ContextType.BRIEF:
            # Get recent high-importance memories
            memories = await self.storage.get_memories(
                user_id=user_id,
                limit=20
            )
            # Filter for high importance (7+)
            memories = [m for m in memories if (m.importance_score or 0) >= 7]
        elif context_type == ContextType.DETAILED:
            # Get more memories with lower importance threshold
            memories = await self.storage.get_memories(
                user_id=user_id,
                limit=50
            )
        else:  # FOCUSED
            # Get memories related to specific topic
            memories = await self.storage.get_memories(
                user_id=user_id,
                limit=30
            )
            if topic:
                # Filter by topic keywords
                topic_keywords = topic.lower().split()
                filtered_memories = []
                for memory in memories:
                    content_lower = memory.content.lower()
                    if any(keyword in content_lower for keyword in topic_keywords):
                        filtered_memories.append(memory)
                memories = filtered_memories
        
        # Include reflection summaries for better context
        reflection_memories = await self.storage.get_memories(
            user_id=user_id,
            memory_type="reflection",
            limit=5
        )
        
        # Combine memories and reflections
        all_memories = memories + reflection_memories
        
        return all_memories
    
    async def _calculate_relevance_scores(
        self,
        memories: List[Memory],
        user_id: int,
        topic: Optional[str] = None
    ) -> List[Tuple[Memory, float]]:
        """
        Calculate relevance scores for memories.
        
        Args:
            memories: List of memories to score
            user_id: ID of the user
            topic: Optional topic to focus on
            
        Returns:
            List of (memory, relevance_score) tuples
        """
        scored_memories = []
        current_time = datetime.now()
        
        # Get user preferences for context
        user_preferences = await self.storage.get_user_preferences(user_id) or {}
        
        # Get recent conversations for context
        recent_conversations = await self.storage.get_conversations(
            user_id=user_id,
            limit=10
        )
        
        for memory in memories:
            # Calculate recency score (0-1)
            time_diff = current_time - memory.created_at
            hours_diff = time_diff.total_seconds() / 3600
            # More recent = higher score (exponential decay)
            recency_score = max(0.1, 1.0 - (hours_diff / 168))  # 168 hours = 1 week
            
            # Importance score (0-1)
            importance_score = (memory.importance_score or 5) / 10.0
            
            # Topic relevance (if topic provided)
            topic_score = 1.0
            if topic and memory.content:
                topic_keywords = topic.lower().split()
                content_lower = memory.content.lower()
                matches = sum(1 for keyword in topic_keywords if keyword in content_lower)
                topic_score = min(1.0, matches / len(topic_keywords) * 2)
            
            # Conversation context relevance
            conversation_score = 1.0
            if recent_conversations and memory.content:
                # Check if memory content relates to recent conversations
                recent_content = " ".join([conv.message + " " + conv.response
                                         for conv in recent_conversations])
                if memory.content.lower() in recent_content.lower():
                    conversation_score = 1.5  # Boost for conversation relevance
            
            # Reflection boost (reflections are generally more important)
            reflection_boost = 1.0
            if memory.memory_type == "reflection":
                reflection_boost = 1.3
            
            # User preference weighting
            preference_weight = 1.0
            if user_preferences and memory.memory_type:
                pref_weight = user_preferences.get("memory_type_weights", {}).get(
                    memory.memory_type, 1.0
                )
                preference_weight = pref_weight
            
            # Calculate final relevance score
            # Weighted combination: recency (25%), importance (30%), topic (15%),
            # conversation (10%), reflection (10%), preferences (10%)
            relevance_score = (
                recency_score * 0.25 +
                importance_score * 0.30 +
                topic_score * 0.15 +
                conversation_score * 0.10 +
                reflection_boost * 0.10 +
                preference_weight * 0.10
            )
            
            scored_memories.append((memory, relevance_score))
        
        return scored_memories
    
    async def _truncate_context_by_tokens(
        self,
        entries: List[ContextEntry],
        max_tokens: int,
        format_type: ContextFormat
    ) -> Tuple[List[ContextEntry], int]:
        """
        Truncate context entries based on token limit.
        
        Args:
            entries: List of context entries
            max_tokens: Maximum tokens allowed
            format_type: Format for token counting
            
        Returns:
            Tuple of (truncated_entries, total_tokens)
        """
        truncated_entries = []
        total_tokens = 0
        
        # Sort entries by relevance score (highest first) for intelligent truncation
        sorted_entries = sorted(entries, key=lambda x: x.relevance_score, reverse=True)
        
        # Format entries based on format type for accurate token counting
        for entry in sorted_entries:
            formatted_content = self._format_entry_content(entry, format_type)
            entry_tokens = self.token_counter.count_prompt_tokens(formatted_content)
            
            # Check if adding this entry would exceed token limit
            if total_tokens + entry_tokens > max_tokens and truncated_entries:
                break
                
            truncated_entries.append(entry)
            total_tokens += entry_tokens
        
        # Sort back by creation time for chronological presentation
        truncated_entries.sort(key=lambda x: x.created_at, reverse=True)
        
        return truncated_entries, total_tokens
    
    async def _get_conversation_context(
        self,
        user_id: int,
        conversation_thread_id: int
    ) -> List[ContextEntry]:
        """
        Get conversation context for a specific thread.
        
        Args:
            user_id: ID of the user
            conversation_thread_id: ID of the conversation thread
            
        Returns:
            List of context entries for the conversation
        """
        try:
            # Get the specific conversation
            conversations = await self.storage.get_conversations(user_id, limit=100)
            # Filter for the specific thread (in a real implementation, this would be more precise)
            thread_conversations = [conv for conv in conversations
                                  if hasattr(conv, 'thread_id') and conv.thread_id == conversation_thread_id]
            
            # For now, we'll just take recent conversations
            recent_conversations = conversations[:10]
            
            context_entries = []
            for conv in recent_conversations:
                context_entries.append(ContextEntry(
                    content=f"User: {conv.message}\nAssistant: {conv.response}",
                    memory_type="conversation",
                    importance_score=5,  # Default importance for conversations
                    created_at=conv.timestamp,
                    relevance_score=0.8,  # Default relevance
                    metadata={"conversation_id": conv.conversation_id}
                ))
            
            return context_entries
        except Exception as e:
            logger.error(f"Error getting conversation context for user {user_id}: {str(e)}")
            return []
    
    async def _get_user_preferences_context(self, user_id: int) -> Optional[ContextEntry]:
        """
        Get user preferences and personality traits as context.
        
        Args:
            user_id: ID of the user
            
        Returns:
            Context entry with user preferences or None
        """
        try:
            preferences = await self.storage.get_user_preferences(user_id)
            if not preferences:
                return None
            
            # Extract relevant preference information
            preference_content = "User Preferences:\n"
            if "communication_style" in preferences:
                preference_content += f"- Communication Style: {preferences['communication_style']}\n"
            if "topics_of_interest" in preferences:
                topics = ", ".join(preferences["topics_of_interest"])
                preference_content += f"- Topics of Interest: {topics}\n"
            if "preferred_memory_types" in preferences:
                types = ", ".join(preferences["preferred_memory_types"])
                preference_content += f"- Preferred Memory Types: {types}\n"
            
            return ContextEntry(
                content=preference_content.strip(),
                memory_type="user_preferences",
                importance_score=8,  # High importance for preferences
                created_at=datetime.now(),
                relevance_score=0.9,
                metadata={"preference_keys": list(preferences.keys())}
            )
        except Exception as e:
            logger.error(f"Error getting user preferences for user {user_id}: {str(e)}")
            return None
    
    async def _get_recent_activity_context(self, user_id: int) -> List[ContextEntry]:
        """
        Get recent activity context for the user.
        
        Args:
            user_id: ID of the user
            
        Returns:
            List of context entries for recent activities
        """
        try:
            context_entries = []
            
            # Get recent conversations
            recent_conversations = await self.storage.get_conversations(user_id, limit=5)
            for conv in recent_conversations:
                context_entries.append(ContextEntry(
                    content=f"Recent interaction: {conv.message[:50]}...",
                    memory_type="recent_activity",
                    importance_score=4,
                    created_at=conv.timestamp,
                    relevance_score=0.7,
                    metadata={"type": "conversation", "id": conv.conversation_id}
                ))
            
            # Get recent memories
            recent_memories = await self.storage.get_memories(user_id, limit=5)
            for memory in recent_memories:
                context_entries.append(ContextEntry(
                    content=f"Recent memory ({memory.memory_type}): {memory.content[:50]}...",
                    memory_type="recent_activity",
                    importance_score=memory.importance_score or 3,
                    created_at=memory.created_at,
                    relevance_score=0.6,
                    metadata={"type": "memory", "id": memory.memory_id}
                ))
            
            return context_entries
        except Exception as e:
            logger.error(f"Error getting recent activity context for user {user_id}: {str(e)}")
            return []
    
    def _format_entry_content(self, entry: ContextEntry, format_type: ContextFormat) -> str:
        """
        Format entry content based on format type.
        
        Args:
            entry: Context entry to format
            format_type: Format type
            
        Returns:
            Formatted content string
        """
        if format_type == ContextFormat.CHAT:
            timestamp = entry.created_at.strftime("%Y-%m-%d %H:%M")
            return f"[{timestamp}] [{entry.memory_type.upper()}] {entry.content}"
        elif format_type == ContextFormat.INSTRUCTION:
            timestamp = entry.created_at.strftime("%Y-%m-%d %H:%M")
            return f"Memory Type: {entry.memory_type}\nTimestamp: {timestamp}\nContent: {entry.content}\nImportance: {entry.importance_score}/10\nRelevance Score: {entry.relevance_score:.2f}"
        else:  # DOCUMENT
            timestamp = entry.created_at.strftime("%Y-%m-%d %H:%M")
            return f"=== {entry.memory_type.upper()} ({timestamp}) ===\n{entry.content}\n"
    
    def _get_provider_token_limit(self, provider: str = "default") -> int:
        """
        Get token limit for AI provider.
        
        Args:
            provider: Provider name
            
        Returns:
            Token limit
        """
        return self.provider_token_limits.get(provider, self.provider_token_limits["default"])
    
    def _generate_cache_key(self, user_id: int, context_type: ContextType, topic: Optional[str], conversation_thread_id: Optional[int] = None) -> str:
        """
        Generate cache key for context.
        
        Args:
            user_id: User ID
            context_type: Context type
            topic: Topic (optional)
            conversation_thread_id: Conversation thread ID (optional)
            
        Returns:
            Cache key string
        """
        key_string = f"{user_id}:{context_type.value}:{topic or 'none'}:{conversation_thread_id or 'none'}"
        return hashlib.md5(key_string.encode()).hexdigest()
    
    async def invalidate_user_cache(self, user_id: int):
        """
        Invalidate all cached contexts for a user.
        
        Args:
            user_id: ID of the user
        """
        # In a more sophisticated implementation, we would track user-specific cache keys
        # For now, we'll clear the entire cache
        self.cache.clear()
        logger.info(f"Invalidated context cache for user {user_id}")
    
    async def get_context_statistics(self, user_id: int) -> Dict[str, Any]:
        """
        Get context assembly statistics for a user.
        
        Args:
            user_id: ID of the user
            
        Returns:
            Dictionary with statistics
        """
        # This would typically track cache hit rates, assembly times, etc.
        # For now, return basic info
        return {
            "user_id": user_id,
            "cache_capacity": self.cache.capacity,
            "cache_size": len(self.cache.cache),
            "timestamp": datetime.now().isoformat()
        }

# Global instance for easy access
context_manager = ContextManager()