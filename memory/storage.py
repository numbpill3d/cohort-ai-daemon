"""
Memory Storage System for Cohort AI Daemon

This module provides async database operations for all memory types including:
- Memory operations (add, retrieve, update, delete)
- Conversation logging
- User preference management
- Event logging
- Memory statistics
"""

import logging
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.exc import SQLAlchemyError
from core.models import Memory, Conversation, User, Event
from database import AsyncSessionLocal, engine
from memory.validation import (
    validate_memory_type, validate_importance_score, validate_content,
    validate_user_id, validate_event_type, sanitize_metadata,
    validate_conversation_data, validate_preferences
)
import asyncio
from contextlib import asynccontextmanager

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class MemoryStorage:
    """Async memory storage system with full CRUD operations and management features."""
    
    def __init__(self):
        """Initialize the memory storage system."""
        self.session_factory = AsyncSessionLocal
        self.engine = engine
    
    @asynccontextmanager
    async def get_session(self):
        """Context manager for database sessions with proper cleanup."""
        session = self.session_factory()
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session error: {str(e)}")
            raise
        finally:
            await session.close()
    
    async def execute_with_retry(self, operation, max_retries=3):
        """Execute database operation with retry logic."""
        for attempt in range(max_retries):
            try:
                return await operation()
            except SQLAlchemyError as e:
                if attempt == max_retries - 1:
                    raise
                logger.warning(f"Database operation failed (attempt {attempt + 1}): {str(e)}")
                await asyncio.sleep(0.1 * (2 ** attempt))  # Exponential backoff
    
    async def add_memory(
        self,
        user_id: int,
        memory_type: str,
        content: str,
        summary: Optional[str] = None,
        importance_score: Optional[int] = None
    ) -> Optional[int]:
        """
        Add a new memory with full validation.
        
        Args:
            user_id: ID of the user associated with the memory
            memory_type: Type of memory (e.g., 'observation', 'reflection', 'plan')
            content: Full content of the memory
            summary: Optional summary of the memory
            importance_score: Optional importance score (0-10)
            
        Returns:
            Memory ID if successful, None otherwise
        """
        # Validate inputs
        if not validate_content(content):
            return None
            
        if not validate_user_id(user_id):
            return None
            
        if not validate_memory_type(memory_type):
            return None
            
        if not validate_importance_score(importance_score):
            return None
            
        async def _add_memory():
            async with self.get_session() as session:
                memory = Memory(
                    user_id=user_id,
                    memory_type=memory_type,
                    content=content,
                    summary=summary,
                    importance_score=importance_score
                )
                session.add(memory)
                await session.commit()
                await session.refresh(memory)
                logger.info(f"Added memory with ID {memory.memory_id}")
                return memory.memory_id
                
        try:
            return await self.execute_with_retry(_add_memory)
        except Exception as e:
            logger.error(f"Failed to add memory after retries: {str(e)}")
            return None
    
    async def get_memories(
        self,
        user_id: Optional[int] = None,
        memory_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Memory]:
        """
        Retrieve memories with filtering and pagination.
        
        Args:
            user_id: Filter by user ID (optional)
            memory_type: Filter by memory type (optional)
            limit: Maximum number of results (default: 100)
            offset: Pagination offset (default: 0)
            
        Returns:
            List of Memory objects
        """
        # Validate inputs
        if user_id is not None and not validate_user_id(user_id):
            return []
            
        if memory_type is not None and not validate_memory_type(memory_type):
            return []
            
        async def _get_memories():
            async with self.get_session() as session:
                query = select(Memory)
                
                if user_id is not None:
                    query = query.where(Memory.user_id == user_id)
                    
                if memory_type is not None:
                    query = query.where(Memory.memory_type == memory_type)
                    
                query = query.order_by(Memory.created_at.desc()).offset(offset).limit(limit)
                
                result = await session.execute(query)
                memories = result.scalars().all()
                logger.info(f"Retrieved {len(memories)} memories")
                return memories
                
        try:
            return await self.execute_with_retry(_get_memories)
        except Exception as e:
            logger.error(f"Failed to retrieve memories after retries: {str(e)}")
            return []
    
    async def update_memory(
        self,
        memory_id: int,
        content: Optional[str] = None,
        summary: Optional[str] = None,
        importance_score: Optional[int] = None,
        compressed_at: Optional[Any] = None
    ) -> bool:
        """
        Update memory fields.
        
        Args:
            memory_id: ID of the memory to update
            content: New content (optional)
            summary: New summary (optional)
            importance_score: New importance score (optional)
            compressed_at: Compression timestamp (optional)
            
        Returns:
            True if successful, False otherwise
        """
        # Validate importance score if provided
        if not validate_importance_score(importance_score):
            return False
            
        # Validate content if provided
        if content is not None and not validate_content(content):
            return False
            
        # Build update values
        values = {}
        if content is not None:
            values['content'] = content
        if summary is not None:
            values['summary'] = summary
        if importance_score is not None:
            values['importance_score'] = importance_score
        if compressed_at is not None:
            values['compressed_at'] = compressed_at
            
        if not values:
            logger.warning("No fields to update")
            return True
            
        async def _update_memory():
            async with self.get_session() as session:
                query = update(Memory).where(Memory.memory_id == memory_id)
                query = query.values(**values)
                result = await session.execute(query)
                await session.commit()
                
                if result.rowcount > 0:
                    logger.info(f"Updated memory with ID {memory_id}")
                    return True
                else:
                    logger.warning(f"No memory found with ID {memory_id}")
                    return False
                    
        try:
            return await self.execute_with_retry(_update_memory)
        except Exception as e:
            logger.error(f"Failed to update memory after retries: {str(e)}")
            return False
    
    async def delete_memory(self, memory_id: int) -> bool:
        """
        Delete a memory with cascade handling.
        
        Args:
            memory_id: ID of the memory to delete
            
        Returns:
            True if successful, False otherwise
        """
        async def _delete_memory():
            async with self.get_session() as session:
                query = delete(Memory).where(Memory.memory_id == memory_id)
                result = await session.execute(query)
                await session.commit()
                
                if result.rowcount > 0:
                    logger.info(f"Deleted memory with ID {memory_id}")
                    return True
                else:
                    logger.warning(f"No memory found with ID {memory_id}")
                    return False
                    
        try:
            return await self.execute_with_retry(_delete_memory)
        except Exception as e:
            logger.error(f"Failed to delete memory after retries: {str(e)}")
            return False
    
    async def get_memory_statistics(self, user_id: int) -> Dict[str, Any]:
        """
        Get memory statistics for a user.
        
        Args:
            user_id: ID of the user
            
        Returns:
            Dictionary with statistics
        """
        if not validate_user_id(user_id):
            return {}
            
        async def _get_memory_statistics():
            async with self.get_session() as session:
                # Count memories by type
                type_query = select(
                    Memory.memory_type,
                    func.count(Memory.memory_id).label('count')
                ).where(Memory.user_id == user_id).group_by(Memory.memory_type)
                
                type_result = await session.execute(type_query)
                type_stats = {row[0]: row[1] for row in type_result.all()}
                
                # Get average importance score
                avg_query = select(func.avg(Memory.importance_score)).where(Memory.user_id == user_id)
                avg_result = await session.execute(avg_query)
                avg_importance = avg_result.scalar()
                
                # Get total memory count
                total_query = select(func.count(Memory.memory_id)).where(Memory.user_id == user_id)
                total_result = await session.execute(total_query)
                total_count = total_result.scalar()
                
                stats = {
                    'total_memories': total_count or 0,
                    'memory_types': type_stats,
                    'average_importance': float(avg_importance) if avg_importance else 0.0
                }
                
                logger.info(f"Retrieved memory statistics for user {user_id}")
                return stats
                
        try:
            return await self.execute_with_retry(_get_memory_statistics)
        except Exception as e:
            logger.error(f"Failed to get memory statistics after retries: {str(e)}")
            return {}
    
    async def log_conversation(
        self,
        user_id: int,
        message: str,
        response: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[int]:
        """
        Log a conversation with full context preservation.
        
        Args:
            user_id: ID of the user
            message: User's message
            response: System's response
            metadata: Optional metadata
            
        Returns:
            Conversation ID if successful, None otherwise
        """
        async with self.session_factory() as session:
            try:
                # Validate inputs
                if not validate_user_id(user_id):
                    return None
                    
                if not validate_conversation_data(message, response):
                    return None
                    
                sanitized_metadata = sanitize_metadata(metadata)
                
                conversation = Conversation(
                    user_id=user_id,
                    message=message,
                    response=response,
                    metadata=sanitized_metadata
                )
                session.add(conversation)
                await session.commit()
                await session.refresh(conversation)
                logger.info(f"Logged conversation with ID {conversation.conversation_id}")
                return conversation.conversation_id
            except SQLAlchemyError as e:
                await session.rollback()
                logger.error(f"Failed to log conversation: {str(e)}")
                return None
    
    async def get_conversations(
        self,
        user_id: int,
        limit: int = 50,
        offset: int = 0
    ) -> List[Conversation]:
        """
        Retrieve conversation history.
        
        Args:
            user_id: ID of the user
            limit: Maximum number of results (default: 50)
            offset: Pagination offset (default: 0)
            
        Returns:
            List of Conversation objects
        """
        if not validate_user_id(user_id):
            return []
            
        async def _get_conversations():
            async with self.get_session() as session:
                query = select(Conversation).where(
                    Conversation.user_id == user_id
                ).order_by(Conversation.timestamp.desc()).offset(offset).limit(limit)
                
                result = await session.execute(query)
                conversations = result.scalars().all()
                logger.info(f"Retrieved {len(conversations)} conversations for user {user_id}")
                return conversations
                
        try:
            return await self.execute_with_retry(_get_conversations)
        except Exception as e:
            logger.error(f"Failed to retrieve conversations after retries: {str(e)}")
            return []
    
    async def update_user_preferences(
        self,
        user_id: int,
        preferences: Dict[str, Any]
    ) -> bool:
        """
        Update user preferences.
        
        Args:
            user_id: ID of the user
            preferences: New preferences dictionary
            
        Returns:
            True if successful, False otherwise
        """
        async with self.session_factory() as session:
            try:
                if not validate_user_id(user_id):
                    return False
                    
                if not validate_preferences(preferences):
                    return False
                
                # Check if user exists
                user_query = select(User).where(User.user_id == user_id)
                user_result = await session.execute(user_query)
                user = user_result.scalar_one_or_none()
                
                if not user:
                    logger.error(f"User with ID {user_id} not found")
                    return False
                
                # Update preferences
                query = update(User).where(User.user_id == user_id).values(
                    preferences=preferences
                )
                result = await session.execute(query)
                await session.commit()
                
                if result.rowcount > 0:
                    logger.info(f"Updated preferences for user {user_id}")
                    return True
                else:
                    logger.warning(f"No user found with ID {user_id}")
                    return False
            except SQLAlchemyError as e:
                await session.rollback()
                logger.error(f"Failed to update user preferences: {str(e)}")
                return False
    
    async def get_user_preferences(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Get user preferences.
        
        Args:
            user_id: ID of the user
            
        Returns:
            Preferences dictionary if successful, None otherwise
        """
        if not validate_user_id(user_id):
            return None
            
        async def _get_user_preferences():
            async with self.get_session() as session:
                query = select(User.preferences).where(User.user_id == user_id)
                result = await session.execute(query)
                preferences = result.scalar_one_or_none()
                logger.info(f"Retrieved preferences for user {user_id}")
                return preferences
                
        try:
            return await self.execute_with_retry(_get_user_preferences)
        except Exception as e:
            logger.error(f"Failed to get user preferences after retries: {str(e)}")
            return None
    
    async def log_event(
        self,
        event_type: str,
        description: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[int]:
        """
        Log an event for system transparency.
        
        Args:
            event_type: Type of event
            description: Event description
            metadata: Optional metadata
            
        Returns:
            Event ID if successful, None otherwise
        """
        async with self.session_factory() as session:
            try:
                # Validate inputs
                if not validate_event_type(event_type):
                    return None
                    
                if not description or not description.strip():
                    logger.error("Event description cannot be empty")
                    return None
                    
                sanitized_metadata = sanitize_metadata(metadata)
                
                event = Event(
                    event_type=event_type,
                    description=description,
                    metadata=sanitized_metadata
                )
                session.add(event)
                await session.commit()
                await session.refresh(event)
                logger.info(f"Logged event with ID {event.event_id}")
                return event.event_id
            except SQLAlchemyError as e:
                await session.rollback()
                logger.error(f"Failed to log event: {str(e)}")
                return None
    
    async def get_events(
        self,
        event_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Event]:
        """
        Retrieve events with filtering.
        
        Args:
            event_type: Filter by event type (optional)
            limit: Maximum number of results (default: 100)
            offset: Pagination offset (default: 0)
            
        Returns:
            List of Event objects
        """
        if event_type is not None and not validate_event_type(event_type):
            return []
            
        async def _get_events():
            async with self.get_session() as session:
                query = select(Event)
                
                if event_type is not None:
                    query = query.where(Event.event_type == event_type)
                    
                query = query.order_by(Event.timestamp.desc()).offset(offset).limit(limit)
                
                result = await session.execute(query)
                events = result.scalars().all()
                logger.info(f"Retrieved {len(events)} events")
                return events
                
        try:
            return await self.execute_with_retry(_get_events)
        except Exception as e:
            logger.error(f"Failed to retrieve events after retries: {str(e)}")
            return []
    
    async def bulk_update_memories(
        self,
        memory_updates: List[Dict[str, Any]]
    ) -> bool:
        """
        Perform bulk memory updates for performance.
        
        Args:
            memory_updates: List of dictionaries with memory_id and update fields
            
        Returns:
            True if successful, False otherwise
        """
        async def _bulk_update_memories():
            async with self.get_session() as session:
                for update_data in memory_updates:
                    memory_id = update_data.pop('memory_id', None)
                    if not memory_id:
                        continue
                        
                    query = update(Memory).where(Memory.memory_id == memory_id).values(**update_data)
                    await session.execute(query)
                
                await session.commit()
                logger.info(f"Performed bulk update on {len(memory_updates)} memories")
                return True
                
        try:
            return await self.execute_with_retry(_bulk_update_memories)
        except Exception as e:
            logger.error(f"Failed to perform bulk memory update after retries: {str(e)}")
            return False


# Global instance for easy access
memory_storage = MemoryStorage()