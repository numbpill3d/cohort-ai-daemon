"""
Memory Validation System for Cohort AI Daemon

This module provides validation functions for all memory types and data integrity measures.
"""

import re
from typing import Dict, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Valid memory types
VALID_MEMORY_TYPES = {
    'observation',    # Direct observations from interactions
    'reflection',     # Reflections on past experiences
    'plan',           # Future plans or intentions
    'fact',           # General facts about the user or world
    'preference',     # User preferences and settings
    'relationship',   # Relationship information
    'skill',          # Learned skills or abilities
    'goal'            # User goals and objectives
}

# Valid event types
VALID_EVENT_TYPES = {
    'memory_created',     # When a new memory is created
    'memory_updated',     # When a memory is updated
    'memory_deleted',     # When a memory is deleted
    'conversation_start', # When a new conversation starts
    'conversation_end',   # When a conversation ends
    'system_error',       # When a system error occurs
    'user_action',        # When a user performs an action
    'model_response'      # When the model generates a response
}

def validate_memory_type(memory_type: str) -> bool:
    """
    Validate if the memory type is valid.
    
    Args:
        memory_type: The memory type to validate
        
    Returns:
        True if valid, False otherwise
    """
    is_valid = memory_type in VALID_MEMORY_TYPES
    if not is_valid:
        logger.warning(f"Invalid memory type: {memory_type}")
    return is_valid

def validate_importance_score(score: Optional[int]) -> bool:
    """
    Validate if the importance score is valid (0-10).
    
    Args:
        score: The importance score to validate
        
    Returns:
        True if valid, False otherwise
    """
    if score is None:
        return True  # None is acceptable
    
    is_valid = isinstance(score, int) and 0 <= score <= 10
    if not is_valid:
        logger.warning(f"Invalid importance score: {score}")
    return is_valid

def validate_content(content: str) -> bool:
    """
    Validate memory content.
    
    Args:
        content: The content to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not content or not content.strip():
        logger.warning("Memory content cannot be empty")
        return False
    
    # Check for reasonable length (not too short, not too long)
    content_length = len(content)
    if content_length < 1:
        logger.warning("Memory content is too short")
        return False
    
    if content_length > 10000:  # 10KB limit
        logger.warning("Memory content is too long")
        return False
    
    return True

def validate_user_id(user_id: int) -> bool:
    """
    Validate user ID.
    
    Args:
        user_id: The user ID to validate
        
    Returns:
        True if valid, False otherwise
    """
    is_valid = isinstance(user_id, int) and user_id > 0
    if not is_valid:
        logger.warning(f"Invalid user ID: {user_id}")
    return is_valid

def validate_event_type(event_type: str) -> bool:
    """
    Validate if the event type is valid.
    
    Args:
        event_type: The event type to validate
        
    Returns:
        True if valid, False otherwise
    """
    is_valid = event_type in VALID_EVENT_TYPES
    if not is_valid:
        logger.warning(f"Invalid event type: {event_type}")
    return is_valid

def sanitize_metadata(metadata: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Sanitize metadata to prevent injection attacks.
    
    Args:
        metadata: The metadata to sanitize
        
    Returns:
        Sanitized metadata
    """
    if metadata is None:
        return None
    
    if not isinstance(metadata, dict):
        logger.warning("Metadata must be a dictionary")
        return None
    
    # Create a copy to avoid modifying the original
    sanitized = {}
    
    for key, value in metadata.items():
        # Validate key
        if not isinstance(key, str):
            logger.warning(f"Metadata key must be a string: {key}")
            continue
            
        # Limit key length
        if len(key) > 100:
            logger.warning(f"Metadata key too long: {key}")
            continue
            
        # Validate value type
        if not isinstance(value, (str, int, float, bool, list, dict, type(None))):
            logger.warning(f"Invalid metadata value type for key {key}: {type(value)}")
            continue
            
        # For string values, limit length and remove dangerous characters
        if isinstance(value, str):
            if len(value) > 1000:
                logger.warning(f"Metadata value too long for key {key}")
                continue
            # Remove null bytes which can cause issues
            value = value.replace('\x00', '')
            
        sanitized[key] = value
    
    return sanitized

def validate_conversation_data(message: str, response: str) -> bool:
    """
    Validate conversation data.
    
    Args:
        message: User message
        response: System response
        
    Returns:
        True if valid, False otherwise
    """
    if not message or not message.strip():
        logger.warning("Conversation message cannot be empty")
        return False
        
    if not response or not response.strip():
        logger.warning("Conversation response cannot be empty")
        return False
        
    # Check length limits
    if len(message) > 5000:
        logger.warning("Conversation message too long")
        return False
        
    if len(response) > 10000:
        logger.warning("Conversation response too long")
        return False
    
    return True

def validate_preferences(preferences: Dict[str, Any]) -> bool:
    """
    Validate user preferences.
    
    Args:
        preferences: The preferences to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not isinstance(preferences, dict):
        logger.warning("Preferences must be a dictionary")
        return False
    
    # Check that preferences aren't too large
    if len(str(preferences)) > 10000:
        logger.warning("Preferences data too large")
        return False
    
    return True