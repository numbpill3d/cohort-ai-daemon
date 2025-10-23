"""
Test module for the Memory Storage System
"""

import asyncio
import logging
from memory.storage import MemoryStorage
from memory.validation import (
    validate_memory_type, validate_importance_score, validate_content,
    validate_user_id, validate_event_type, sanitize_metadata
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_memory_storage():
    """Test the memory storage system."""
    storage = MemoryStorage()
    
    # Test adding a memory
    logger.info("Testing add_memory...")
    memory_id = await storage.add_memory(
        user_id=1,
        memory_type="observation",
        content="This is a test memory",
        summary="Test memory summary",
        importance_score=5
    )
    
    if memory_id:
        logger.info(f"Successfully added memory with ID: {memory_id}")
    else:
        logger.error("Failed to add memory")
        return
    
    # Test retrieving memories
    logger.info("Testing get_memories...")
    memories = await storage.get_memories(user_id=1, memory_type="observation")
    logger.info(f"Retrieved {len(memories)} memories")
    
    # Test updating a memory
    logger.info("Testing update_memory...")
    success = await storage.update_memory(
        memory_id=memory_id,
        content="This is an updated test memory",
        importance_score=8
    )
    
    if success:
        logger.info("Successfully updated memory")
    else:
        logger.error("Failed to update memory")
    
    # Test getting memory statistics
    logger.info("Testing get_memory_statistics...")
    stats = await storage.get_memory_statistics(user_id=1)
    logger.info(f"Memory statistics: {stats}")
    
    # Test logging a conversation
    logger.info("Testing log_conversation...")
    conversation_id = await storage.log_conversation(
        user_id=1,
        message="Hello, how are you?",
        response="I'm doing well, thank you for asking!",
        metadata={"topic": "greeting"}
    )
    
    if conversation_id:
        logger.info(f"Successfully logged conversation with ID: {conversation_id}")
    else:
        logger.error("Failed to log conversation")
    
    # Test updating user preferences
    logger.info("Testing update_user_preferences...")
    success = await storage.update_user_preferences(
        user_id=1,
        preferences={"theme": "dark", "notifications": True}
    )
    
    if success:
        logger.info("Successfully updated user preferences")
    else:
        logger.error("Failed to update user preferences")
    
    # Test logging an event
    logger.info("Testing log_event...")
    event_id = await storage.log_event(
        event_type="memory_created",
        description="Created a new memory for testing",
        metadata={"test": True}
    )
    
    if event_id:
        logger.info(f"Successfully logged event with ID: {event_id}")
    else:
        logger.error("Failed to log event")
    
    # Test bulk updates
    logger.info("Testing bulk_update_memories...")
    success = await storage.bulk_update_memories([
        {"memory_id": memory_id, "importance_score": 10}
    ])
    
    if success:
        logger.info("Successfully performed bulk memory update")
    else:
        logger.error("Failed to perform bulk memory update")
    
    # Test deleting a memory
    logger.info("Testing delete_memory...")
    success = await storage.delete_memory(memory_id)
    
    if success:
        logger.info("Successfully deleted memory")
    else:
        logger.error("Failed to delete memory")

async def test_validation():
    """Test the validation functions."""
    logger.info("Testing validation functions...")
    
    # Test memory type validation
    assert validate_memory_type("observation") == True
    assert validate_memory_type("invalid_type") == False
    logger.info("Memory type validation tests passed")
    
    # Test importance score validation
    assert validate_importance_score(5) == True
    assert validate_importance_score(15) == False
    assert validate_importance_score(None) == True
    logger.info("Importance score validation tests passed")
    
    # Test content validation
    assert validate_content("Valid content") == True
    assert validate_content("") == False
    logger.info("Content validation tests passed")
    
    # Test user ID validation
    assert validate_user_id(1) == True
    assert validate_user_id(-1) == False
    logger.info("User ID validation tests passed")
    
    # Test event type validation
    assert validate_event_type("memory_created") == True
    assert validate_event_type("invalid_event") == False
    logger.info("Event type validation tests passed")
    
    # Test metadata sanitization
    clean_metadata = sanitize_metadata({"key": "value", "number": 42})
    assert clean_metadata == {"key": "value", "number": 42}
    logger.info("Metadata sanitization tests passed")

async def main():
    """Run all tests."""
    logger.info("Starting memory storage tests...")
    
    # Test validation functions
    await test_validation()
    
    # Test storage functions
    await test_memory_storage()
    
    logger.info("All tests completed!")

if __name__ == "__main__":
    asyncio.run(main())