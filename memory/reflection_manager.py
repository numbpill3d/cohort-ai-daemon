"""
Reflection Manager for Cohort AI Daemon

This module handles AI-powered memory compression and reflection generation.
It integrates with the memory storage system and AI providers to analyze
user conversations and patterns, generate insights, and optimize memory usage.

Features:
- Automated reflection generation (daily, weekly, milestone-based)
- Memory compression using AI summarization
- Importance scoring algorithm
- Summary generation for conversations and patterns
- Cleanup and optimization routines
"""

import logging
import asyncio
import json
from typing import List, Dict, Any, Optional, AsyncIterator
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass

from memory.storage import memory_storage
from core.ai_integration import provider_manager, response_processor
from core.models import Memory
from memory.config import memory_config

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class ReflectionType(Enum):
    """Types of reflections that can be generated"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MILESTONE = "milestone"
    CONVERSATION = "conversation"

class SummaryFormat(Enum):
    """Formats for generated summaries"""
    BRIEF = "brief"
    DETAILED = "detailed"
    CONTEXTUAL = "contextual"

@dataclass
class Reflection:
    """Structured reflection with key insights"""
    user_id: int
    reflection_type: ReflectionType
    content: str
    insights: List[str]
    patterns: List[str]
    timestamp: datetime
    metadata: Optional[Dict[str, Any]] = None

class ImportanceScorer:
    """Handles importance scoring for memories"""
    
    def __init__(self):
        self.config = memory_config.get_importance_scoring_config()
    
    def calculate_importance_score(
        self,
        content: str,
        user_engagement: float = 0.0,
        emotional_significance: float = 0.0,
        recency_factor: float = 1.0,
        manual_override: Optional[int] = None
    ) -> int:
        """
        Calculate importance score for a memory (0-10 scale).
        
        Args:
            content: Memory content to analyze
            user_engagement: User engagement level (0.0-1.0)
            emotional_significance: Emotional significance (0.0-1.0)
            recency_factor: Recency weighting (0.0-1.0)
            manual_override: Manual importance score override
            
        Returns:
            Importance score (0-10)
        """
        # If manual override is provided, use it
        if manual_override is not None:
            return max(0, min(10, manual_override))
        
        # Get weights from configuration
        content_length_weight = self.config.get("content_length_weight", 0.3)
        keyword_weight = self.config.get("keyword_weight", 0.3)
        user_engagement_weight = self.config.get("user_engagement_weight", 2.0)
        emotional_significance_weight = self.config.get("emotional_significance_weight", 2.0)
        recency_weight = self.config.get("recency_weight", 3.0)
        
        # Base score from content analysis (simplified)
        content_length_score = min(10, len(content) / 100)
        keyword_score = self._analyze_keywords(content)
        
        # Weighted combination of factors
        importance = (
            content_length_score * content_length_weight +
            keyword_score * keyword_weight +
            user_engagement * user_engagement_weight +
            emotional_significance * emotional_significance_weight +
            recency_factor * recency_weight
        )
        
        return max(0, min(10, int(importance)))
    
    @staticmethod
    def _analyze_keywords(content: str) -> float:
        """
        Analyze content for important keywords.
        
        Args:
            content: Content to analyze
            
        Returns:
            Keyword significance score (0.0-1.0)
        """
        # Keywords that indicate importance
        important_keywords = [
            "important", "critical", "urgent", "significant", "priority",
            "goal", "plan", "decision", "consequence", "impact",
            "remember", "never forget", "always"
        ]
        
        content_lower = content.lower()
        keyword_matches = sum(1 for keyword in important_keywords if keyword in content_lower)
        
        # Normalize to 0-1 scale
        return min(1.0, keyword_matches / 3.0)

class SummaryGenerator:
    """Handles AI-powered summary generation"""
    
    def __init__(self):
        self.provider_manager = provider_manager
        self.response_processor = response_processor
    
    async def generate_summary(
        self,
        content: str,
        format_type: SummaryFormat = SummaryFormat.BRIEF,
        max_tokens: int = 500
    ) -> str:
        """
        Generate a summary of content using AI.
        
        Args:
            content: Content to summarize
            format_type: Format of the summary
            max_tokens: Maximum tokens for the summary
            
        Returns:
            Generated summary
        """
        try:
            # Get a healthy AI provider
            provider = await self.provider_manager.get_healthy_provider()
            if not provider:
                logger.warning("No healthy AI provider available, using basic summarization")
                return self._basic_summarize(content, format_type)
            
            # Create prompt based on format type
            prompt = self._create_summary_prompt(content, format_type)
            
            # Generate summary using AI
            summary = await provider.generate_response(
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=0.3  # Lower temperature for more consistent summaries
            )
            
            # Clean and return the summary
            return self.response_processor.clean_response(summary)
            
        except Exception as e:
            logger.error(f"Error generating summary: {str(e)}")
            # Fallback to basic summarization
            return self._basic_summarize(content, format_type)
    
    def _create_summary_prompt(self, content: str, format_type: SummaryFormat) -> str:
        """Create a prompt for summary generation based on format type."""
        base_prompt = f"Please provide a {format_type.value} summary of the following content:\n\n{content}\n\nSummary:"
        
        if format_type == SummaryFormat.BRIEF:
            return f"{base_prompt}\nKeep it concise and to the point."
        elif format_type == SummaryFormat.DETAILED:
            return f"{base_prompt}\nInclude key details and important points."
        elif format_type == SummaryFormat.CONTEXTUAL:
            return f"{base_prompt}\nConsider the context and relationships between ideas."
        
        return base_prompt
    
    def _basic_summarize(self, content: str, format_type: SummaryFormat) -> str:
        """
        Basic summarization fallback when AI is unavailable.
        
        Args:
            content: Content to summarize
            format_type: Format of the summary
            
        Returns:
            Basic summary
        """
        # Simple truncation-based summarization
        max_length = 200 if format_type == SummaryFormat.BRIEF else 500
        if len(content) <= max_length:
            return content
        
        # For brief summaries, take first part
        if format_type == SummaryFormat.BRIEF:
            return content[:max_length] + "..."
        
        # For detailed summaries, try to preserve more content
        return content[:max_length] + "..."

class ReflectionGenerator:
    """Handles automated reflection generation"""
    
    def __init__(self):
        self.provider_manager = provider_manager
        self.response_processor = response_processor
    
    async def generate_reflection(
        self,
        user_id: int,
        reflection_type: ReflectionType,
        memories: List[Memory],
        max_tokens: int = 1000
    ) -> Optional[Reflection]:
        """
        Generate a reflection based on user memories.
        
        Args:
            user_id: ID of the user
            reflection_type: Type of reflection to generate
            memories: List of memories to analyze
            max_tokens: Maximum tokens for the reflection
            
        Returns:
            Generated reflection or None if failed
        """
        try:
            # Get a healthy AI provider
            provider = await self.provider_manager.get_healthy_provider()
            if not provider:
                logger.warning("No healthy AI provider available for reflection generation")
                return None
            
            # Create prompt based on reflection type
            prompt = self._create_reflection_prompt(user_id, reflection_type, memories)
            
            # Generate reflection using AI
            response = await provider.generate_response(
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=0.7
            )
            
            # Parse the response into a structured reflection
            reflection = self._parse_reflection_response(user_id, reflection_type, response)
            return reflection
            
        except Exception as e:
            logger.error(f"Error generating reflection: {str(e)}")
            return None
    
    def _create_reflection_prompt(
        self,
        user_id: int,
        reflection_type: ReflectionType,
        memories: List[Memory]
    ) -> str:
        """Create a prompt for reflection generation based on type."""
        # Combine memory contents
        memory_contents = "\n".join([f"- {mem.content}" for mem in memories])
        
        base_prompt = f"Analyze the following memories for user {user_id} and provide a {reflection_type.value} reflection:\n\n{memory_contents}\n\n"
        
        if reflection_type == ReflectionType.DAILY:
            return f"{base_prompt}Provide insights on today's patterns, key themes, and important observations. Format as JSON with keys: content, insights, patterns."
        elif reflection_type == ReflectionType.WEEKLY:
            return f"{base_prompt}Provide a weekly overview with significant patterns, progress on goals, and important learnings. Format as JSON with keys: content, insights, patterns."
        elif reflection_type == ReflectionType.MILESTONE:
            return f"{base_prompt}Analyze significant milestones and achievements. Highlight key accomplishments and areas for improvement. Format as JSON with keys: content, insights, patterns."
        elif reflection_type == ReflectionType.CONVERSATION:
            return f"{base_prompt}Analyze conversation patterns, user preferences, and interaction themes. Format as JSON with keys: content, insights, patterns."
        
        return f"{base_prompt}Provide insights and analysis. Format as JSON with keys: content, insights, patterns."
    
    def _parse_reflection_response(
        self,
        user_id: int,
        reflection_type: ReflectionType,
        response: str
    ) -> Reflection:
        """
        Parse AI response into a structured reflection.
        
        Args:
            user_id: ID of the user
            reflection_type: Type of reflection
            response: AI response
            
        Returns:
            Parsed reflection
        """
        try:
            # Try to parse as JSON
            response_data = json.loads(response)
            
            return Reflection(
                user_id=user_id,
                reflection_type=reflection_type,
                content=response_data.get("content", ""),
                insights=response_data.get("insights", []),
                patterns=response_data.get("patterns", []),
                timestamp=datetime.now(),
                metadata={"source": "ai_generated"}
            )
        except json.JSONDecodeError:
            # If JSON parsing fails, create a basic reflection
            return Reflection(
                user_id=user_id,
                reflection_type=reflection_type,
                content=response,
                insights=[],
                patterns=[],
                timestamp=datetime.now(),
                metadata={"source": "ai_generated", "parse_failed": True}
            )

class MemoryCompressor:
    """Handles memory compression using AI summarization"""
    
    def __init__(self):
        self.summary_generator = SummaryGenerator()
        self.importance_scorer = ImportanceScorer()
        self.config = memory_config.get_compression_config()
    
    async def compress_memory(
        self,
        memory: Memory,
        format_type: SummaryFormat = SummaryFormat.BRIEF
    ) -> bool:
        """
        Compress a memory using AI summarization.
        
        Args:
            memory: Memory to compress
            format_type: Format for the summary
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Generate summary of the memory content
            summary = await self.summary_generator.generate_summary(
                memory.content,
                format_type=format_type
            )
            
            # Update memory with summary and compression timestamp
            success = await memory_storage.update_memory(
                memory_id=memory.memory_id,
                summary=summary,
                compressed_at=datetime.now()
            )
            
            if success:
                logger.info(f"Compressed memory {memory.memory_id} successfully")
                return True
            else:
                logger.error(f"Failed to update memory {memory.memory_id} after compression")
                return False
                
        except Exception as e:
            logger.error(f"Error compressing memory {memory.memory_id}: {str(e)}")
            return False
    
    async def compress_memories_batch(
        self,
        memories: List[Memory],
        format_type: SummaryFormat = SummaryFormat.BRIEF
    ) -> int:
        """
        Compress multiple memories in batch.
        
        Args:
            memories: List of memories to compress
            format_type: Format for the summaries
            
        Returns:
            Number of successfully compressed memories
        """
        compressed_count = 0
        
        # Process memories in batches to avoid overwhelming the system
        batch_size = self.config.get("max_compression_batch_size", 10)
        for i in range(0, len(memories), batch_size):
            batch = memories[i:i + batch_size]
            tasks = [self.compress_memory(memory, format_type) for memory in batch]
            
            # Execute compression tasks concurrently
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Count successful compressions
            for result in results:
                if result is True:
                    compressed_count += 1
                elif isinstance(result, Exception):
                    logger.error(f"Error in batch compression: {str(result)}")
        
        return compressed_count

class CleanupManager:
    """Handles memory cleanup and optimization"""
    
    def __init__(self):
        self.importance_scorer = ImportanceScorer()
        self.config = memory_config.get_cleanup_config()
    
    async def cleanup_old_memories(
        self,
        user_id: int,
        max_age_days: Optional[int] = None,
        min_importance: Optional[int] = None,
        max_memories: Optional[int] = None
    ) -> int:
        """
        Clean up old/low-importance memories.
        
        Args:
            user_id: ID of the user
            max_age_days: Maximum age of memories to keep (uses config if None)
            min_importance: Minimum importance score to keep (uses config if None)
            max_memories: Maximum number of memories to process (uses config if None)
            
        Returns:
            Number of memories deleted
        """
        try:
            # Use configuration values if not provided
            if max_age_days is None:
                max_age_days = self.config.get("max_age_days", 30)
            
            if min_importance is None:
                min_importance = self.config.get("min_importance_score", 3)
            
            if max_memories is None:
                max_memories = self.config.get("max_memories_per_cleanup", 1000)
            
            # Calculate cutoff date
            cutoff_date = datetime.now() - timedelta(days=max_age_days)
            
            # Get old memories for the user
            old_memories = await memory_storage.get_memories(
                user_id=user_id,
                limit=max_memories
            )
            
            # Filter memories that are old enough and have low importance
            memories_to_delete = [
                mem for mem in old_memories
                if mem.created_at < cutoff_date and
                (mem.importance_score is None or mem.importance_score < min_importance)
            ]
            
            # Delete the filtered memories
            deleted_count = 0
            for memory in memories_to_delete:
                if await memory_storage.delete_memory(memory.memory_id):
                    deleted_count += 1
            
            logger.info(f"Cleaned up {deleted_count} old/low-importance memories for user {user_id}")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error during cleanup for user {user_id}: {str(e)}")
            return 0

class ReflectionManager:
    """Main reflection manager coordinating all reflection and compression operations"""
    
    def __init__(self):
        self.importance_scorer = ImportanceScorer()
        self.summary_generator = SummaryGenerator()
        self.reflection_generator = ReflectionGenerator()
        self.memory_compressor = MemoryCompressor()
        self.cleanup_manager = CleanupManager()
        self.storage = memory_storage
        self.config = memory_config
    
    async def generate_user_reflection(
        self,
        user_id: int,
        reflection_type: ReflectionType,
        days_back: int = 7
    ) -> Optional[Reflection]:
        """
        Generate a reflection for a user based on their recent memories.
        
        Args:
            user_id: ID of the user
            reflection_type: Type of reflection to generate
            days_back: How many days back to analyze
            
        Returns:
            Generated reflection or None if failed
        """
        try:
            # Calculate cutoff date
            cutoff_date = datetime.now() - timedelta(days=days_back)
            
            # Get recent memories for the user
            recent_memories = await self.storage.get_memories(user_id=user_id)
            
            # Filter memories by date
            filtered_memories = [
                mem for mem in recent_memories
                if mem.created_at >= cutoff_date
            ]
            
            if not filtered_memories:
                logger.info(f"No recent memories found for user {user_id}")
                return None
            
            # Generate reflection
            reflection = await self.reflection_generator.generate_reflection(
                user_id=user_id,
                reflection_type=reflection_type,
                memories=filtered_memories
            )
            
            if reflection:
                # Store the reflection as a memory
                memory_id = await self.storage.add_memory(
                    user_id=user_id,
                    memory_type="reflection",
                    content=reflection.content,
                    summary=f"{reflection_type.value.capitalize()} reflection with {len(reflection.insights)} insights"
                )
                
                if memory_id:
                    logger.info(f"Stored {reflection_type.value} reflection for user {user_id} with memory ID {memory_id}")
                else:
                    logger.warning(f"Failed to store reflection for user {user_id}")
            
            return reflection
            
        except Exception as e:
            logger.error(f"Error generating user reflection for user {user_id}: {str(e)}")
            return None
    
    async def compress_user_memories(
        self,
        user_id: int,
        max_age_days: Optional[int] = None,
        format_type: Optional[SummaryFormat] = None
    ) -> int:
        """
        Compress old memories for a user.
        
        Args:
            user_id: ID of the user
            max_age_days: Maximum age of memories to compress (uses config if None)
            format_type: Format for compression summaries (uses config if None)
            
        Returns:
            Number of memories compressed
        """
        try:
            # Use configuration values if not provided
            if max_age_days is None:
                compression_config = self.config.get_compression_config()
                max_age_days = compression_config.get("compress_after_days", 14)
            
            if format_type is None:
                compression_config = self.config.get_compression_config()
                format_str = compression_config.get("default_summary_format", "brief")
                format_type = SummaryFormat(format_str)
            
            # Calculate cutoff date
            cutoff_date = datetime.now() - timedelta(days=max_age_days)
            
            # Get old memories that haven't been compressed yet
            old_memories = await self.storage.get_memories(user_id=user_id)
            
            # Filter memories that are old enough and not yet compressed
            memories_to_compress = [
                mem for mem in old_memories
                if mem.created_at < cutoff_date and mem.compressed_at is None
            ]
            
            if not memories_to_compress:
                logger.info(f"No memories to compress for user {user_id}")
                return 0
            
            # Compress memories in batch
            compressed_count = await self.memory_compressor.compress_memories_batch(
                memories_to_compress,
                format_type=format_type
            )
            
            logger.info(f"Compressed {compressed_count} memories for user {user_id}")
            return compressed_count
            
        except Exception as e:
            logger.error(f"Error compressing memories for user {user_id}: {str(e)}")
            return 0
    
    async def update_memory_importance(
        self,
        memory_id: int,
        content: Optional[str] = None,
        user_engagement: float = 0.0,
        emotional_significance: float = 0.0,
        manual_override: Optional[int] = None
    ) -> bool:
        """
        Update importance score for a memory.
        
        Args:
            memory_id: ID of the memory
            content: Content to analyze (if different from stored content)
            user_engagement: User engagement level
            emotional_significance: Emotional significance
            manual_override: Manual importance score override
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Get the memory if content is not provided
            if content is None:
                memories = await self.storage.get_memories()
                memory = next((mem for mem in memories if mem.memory_id == memory_id), None)
                if not memory:
                    logger.error(f"Memory {memory_id} not found")
                    return False
                content = memory.content
            
            # Calculate importance score
            importance_score = self.importance_scorer.calculate_importance_score(
                content=content,
                user_engagement=user_engagement,
                emotional_significance=emotional_significance,
                manual_override=manual_override
            )
            
            # Update memory with new importance score
            success = await self.storage.update_memory(
                memory_id=memory_id,
                importance_score=importance_score
            )
            
            if success:
                logger.info(f"Updated importance score for memory {memory_id} to {importance_score}")
            else:
                logger.error(f"Failed to update importance score for memory {memory_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error updating importance score for memory {memory_id}: {str(e)}")
            return False
    
    async def perform_maintenance(
        self,
        user_id: int,
        compress_old_memories: bool = True,
        generate_reflections: bool = True,
        cleanup_low_importance: bool = True
    ) -> Dict[str, Any]:
        """
        Perform maintenance operations for a user.
        
        Args:
            user_id: ID of the user
            compress_old_memories: Whether to compress old memories
            generate_reflections: Whether to generate reflections
            cleanup_low_importance: Whether to clean up low importance memories
            
        Returns:
            Dictionary with maintenance results
        """
        results = {
            "user_id": user_id,
            "compressed_count": 0,
            "reflection_generated": False,
            "cleaned_count": 0,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            # Compress old memories
            if compress_old_memories:
                results["compressed_count"] = await self.compress_user_memories(user_id)
            
            # Generate reflections
            if generate_reflections:
                # Generate daily reflection
                daily_reflection = await self.generate_user_reflection(
                    user_id=user_id,
                    reflection_type=ReflectionType.DAILY
                )
                results["reflection_generated"] = daily_reflection is not None
            
            # Clean up low importance memories
            if cleanup_low_importance:
                results["cleaned_count"] = await self.cleanup_manager.cleanup_old_memories(user_id)
            
            logger.info(f"Completed maintenance for user {user_id}: {results}")
            return results
            
        except Exception as e:
            logger.error(f"Error during maintenance for user {user_id}: {str(e)}")
            results["error"] = str(e)
            return results

# Global instance for easy access
reflection_manager = ReflectionManager()