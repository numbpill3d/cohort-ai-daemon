"""
Test file for Reflection Manager

This module demonstrates the usage of the reflection manager
and tests its core functionality.
"""

import asyncio
import logging
from datetime import datetime

from memory.reflection_manager import (
    reflection_manager,
    ReflectionType,
    SummaryFormat,
    ImportanceScorer
)
from memory.storage import memory_storage
from core.models import Memory

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_reflection_manager():
    """Test the reflection manager functionality"""
    logger.info("Starting reflection manager tests")
    
    # Test importance scoring
    logger.info("Testing importance scoring")
    scorer = ImportanceScorer()
    
    test_content = "This is an important memory about user preferences and goals."
    importance_score = scorer.calculate_importance_score(
        content=test_content,
        user_engagement=0.8,
        emotional_significance=0.6,
        recency_factor=0.9
    )
    logger.info(f"Importance score for test content: {importance_score}")
    
    # Test adding a memory
    logger.info("Testing memory addition")
    memory_id = await memory_storage.add_memory(
        user_id=1,
        memory_type="observation",
        content="User expressed interest in AI and machine learning topics. They mentioned wanting to learn more about neural networks.",
        importance_score=importance_score
    )
    logger.info(f"Added memory with ID: {memory_id}")
    
    # Test updating memory importance
    if memory_id:
        logger.info("Testing memory importance update")
        success = await reflection_manager.update_memory_importance(
            memory_id=memory_id,
            user_engagement=0.9,
            emotional_significance=0.7
        )
        logger.info(f"Memory importance update success: {success}")
    
    # Test generating a reflection
    logger.info("Testing reflection generation")
    reflection = await reflection_manager.generate_user_reflection(
        user_id=1,
        reflection_type=ReflectionType.DAILY,
        days_back=1
    )
    
    if reflection:
        logger.info(f"Generated reflection: {reflection.content}")
        logger.info(f"Reflection insights: {reflection.insights}")
        logger.info(f"Reflection patterns: {reflection.patterns}")
    else:
        logger.info("No reflection generated")
    
    # Test compressing memories
    logger.info("Testing memory compression")
    compressed_count = await reflection_manager.compress_user_memories(
        user_id=1,
        max_age_days=1,
        format_type=SummaryFormat.BRIEF
    )
    logger.info(f"Compressed {compressed_count} memories")
    
    # Test maintenance operations
    logger.info("Testing maintenance operations")
    maintenance_results = await reflection_manager.perform_maintenance(
        user_id=1,
        compress_old_memories=False,  # Skip compression for this test
        generate_reflections=True,
        cleanup_low_importance=False  # Skip cleanup for this test
    )
    logger.info(f"Maintenance results: {maintenance_results}")
    
    logger.info("Reflection manager tests completed")

async def main():
    """Main test function"""
    try:
        await test_reflection_manager()
    except Exception as e:
        logger.error(f"Error in tests: {str(e)}")
        raise

if __name__ == "__main__":
    asyncio.run(main())