"""
Reflection and Introspection Endpoints

This module provides REST API endpoints for reflection operations including:
- Manual reflection generation
- Reflection history retrieval
- Topic analysis and insights
- Reflection pattern analysis
- AI-powered introspection
"""

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query, status

from .models import (
    ReflectionRequest, ReflectionResponse, ReflectionHistoryResponse,
    BaseResponse, PaginatedResponse, ReflectionType
)
from .auth import APIKey, get_api_key, require_write, require_read
from memory.storage import memory_storage
from memory.reflection_manager import reflection_manager, ReflectionType as RMReflectionType
from core.models import Memory

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

def convert_reflection_type(api_type: ReflectionType) -> RMReflectionType:
    """Convert API reflection type to reflection manager type"""
    mapping = {
        ReflectionType.DAILY: RMReflectionType.DAILY,
        ReflectionType.WEEKLY: RMReflectionType.WEEKLY,
        ReflectionType.MILESTONE: RMReflectionType.MILESTONE,
        ReflectionType.CONVERSATION: RMReflectionType.CONVERSATION
    }
    return mapping.get(api_type, RMReflectionType.DAILY)

@router.post("/", response_model=ReflectionResponse, tags=["Reflection"])
@require_write
async def generate_reflection(
    request: ReflectionRequest,
    api_key: APIKey = Depends(get_api_key)
) -> ReflectionResponse:
    """
    Generate a reflection for a user.

    Uses AI to analyze user memories and generate insights, patterns, and reflections.
    """
    try:
        logger.info(f"Reflection generation request for user {request.user_id}, type: {request.reflection_type}")

        # Convert reflection type
        rm_reflection_type = convert_reflection_type(request.reflection_type)

        # Generate reflection using reflection manager
        reflection = await reflection_manager.generate_user_reflection(
            user_id=request.user_id,
            reflection_type=rm_reflection_type,
            days_back=request.days_back
        )

        if not reflection:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No memories found to generate reflection or reflection generation failed"
            )

        # Store reflection as memory
        stored_as_memory = False
        memory_id = None
        try:
            memory_id = await memory_storage.add_memory(
                user_id=request.user_id,
                memory_type="reflection",
                content=reflection.content,
                summary=f"{request.reflection_type.value.capitalize()} reflection with {len(reflection.insights)} insights",
                importance_score=7  # Reflections are generally important
            )
            stored_as_memory = memory_id is not None
        except Exception as e:
            logger.warning(f"Failed to store reflection as memory: {e}")

        return ReflectionResponse(
            reflection_id=memory_id,
            user_id=reflection.user_id,
            reflection_type=reflection.reflection_type.value,
            content=reflection.content,
            insights=reflection.insights,
            patterns=reflection.patterns,
            timestamp=reflection.timestamp,
            stored_as_memory=stored_as_memory
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating reflection: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate reflection: {str(e)}"
        )

@router.get("/history", response_model=ReflectionHistoryResponse, tags=["Reflection"])
@require_read
async def get_reflection_history(
    user_id: int = Query(..., description="User ID to get reflection history for"),
    limit: int = Query(default=50, ge=1, le=1000, description="Number of reflections to retrieve"),
    offset: int = Query(default=0, ge=0, description="Number of reflections to skip"),
    reflection_type: Optional[ReflectionType] = Query(None, description="Filter by reflection type"),
    api_key: APIKey = Depends(get_api_key)
) -> ReflectionHistoryResponse:
    """
    Retrieve reflection history for a user.

    Returns paginated reflection history with optional filtering.
    """
    try:
        logger.info(f"Reflection history request for user {user_id}")

        # Get reflection memories from storage
        reflection_memories = await memory_storage.get_memories(
            user_id=user_id,
            memory_type="reflection",
            limit=limit,
            offset=offset
        )

        # Convert to response format
        reflection_data = []
        for memory in reflection_memories:
            # Parse reflection data from memory content if possible
            reflection_info = {
                "reflection_id": memory.memory_id,
                "user_id": memory.user_id,
                "reflection_type": "unknown",
                "content": memory.content,
                "insights": [],
                "patterns": [],
                "timestamp": memory.created_at,
                "stored_as_memory": True
            }

            # Try to extract structured data from summary
            if memory.summary:
                if "daily" in memory.summary.lower():
                    reflection_info["reflection_type"] = "daily"
                elif "weekly" in memory.summary.lower():
                    reflection_info["reflection_type"] = "weekly"
                elif "milestone" in memory.summary.lower():
                    reflection_info["reflection_type"] = "milestone"
                elif "conversation" in memory.summary.lower():
                    reflection_info["reflection_type"] = "conversation"

            reflection_data.append(reflection_info)

        total_count = len(reflection_data)

        return ReflectionHistoryResponse(
            success=True,
            data=reflection_data,
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=offset + limit < total_count,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error retrieving reflection history: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve reflection history: {str(e)}"
        )

@router.post("/analyze", response_model=BaseResponse, tags=["Reflection"])
@require_read
async def analyze_topic(
    user_id: int = Query(..., description="User ID to analyze"),
    topic: str = Query(..., description="Topic to analyze"),
    days_back: int = Query(default=30, description="Days back to analyze"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Analyze a specific topic from user memories.

    Uses AI to analyze memories related to a specific topic and provide insights.
    """
    try:
        logger.info(f"Topic analysis request for user {user_id}, topic: {topic}")

        # Get memories related to the topic (simplified search)
        all_memories = await memory_storage.get_memories(user_id=user_id)

        # Filter memories that might be related to the topic
        # This is a simple keyword search - could be enhanced with AI
        related_memories = [
            mem for mem in all_memories
            if topic.lower() in mem.content.lower() or
               (mem.summary and topic.lower() in mem.summary.lower())
        ]

        if not related_memories:
            return BaseResponse(
                success=False,
                message=f"No memories found related to topic '{topic}' for user {user_id}",
                timestamp=datetime.utcnow()
            )

        # Generate analysis using reflection manager
        # Note: This would need a specific analysis method in reflection_manager
        # For now, return basic analysis

        analysis = {
            "topic": topic,
            "related_memories_count": len(related_memories),
            "memory_types": list(set(mem.memory_type for mem in related_memories)),
            "date_range": {
                "earliest": min(mem.created_at for mem in related_memories).isoformat(),
                "latest": max(mem.created_at for mem in related_memories).isoformat()
            },
            "importance_range": {
                "min": min((mem.importance_score or 0) for mem in related_memories),
                "max": max((mem.importance_score or 0) for mem in related_memories),
                "average": sum((mem.importance_score or 0) for mem in related_memories) / len(related_memories)
            }
        }

        return BaseResponse(
            success=True,
            message=f"Analysis completed for topic '{topic}'",
            timestamp=datetime.utcnow()
        ).dict() | {"analysis": analysis}

    except Exception as e:
        logger.error(f"Error analyzing topic: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to analyze topic: {str(e)}"
        )

@router.post("/trigger", response_model=BaseResponse, tags=["Reflection"])
@require_write
async def trigger_reflection_cycle(
    user_id: int = Query(..., description="User ID to trigger reflection for"),
    reflection_type: ReflectionType = Query(default=ReflectionType.DAILY, description="Type of reflection to trigger"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Manually trigger a reflection cycle.

    Forces the system to generate a reflection regardless of normal scheduling.
    """
    try:
        logger.info(f"Manual reflection trigger for user {user_id}, type: {reflection_type}")

        # Convert reflection type
        rm_reflection_type = convert_reflection_type(reflection_type)

        # Generate reflection using reflection manager
        reflection = await reflection_manager.generate_user_reflection(
            user_id=user_id,
            reflection_type=rm_reflection_type
        )

        if reflection:
            return BaseResponse(
                success=True,
                message=f"Reflection cycle completed for user {user_id}",
                timestamp=datetime.utcnow()
            ).dict() | {
                "reflection_type": reflection_type.value,
                "insights_count": len(reflection.insights),
                "patterns_count": len(reflection.patterns)
            }
        else:
            return BaseResponse(
                success=False,
                message=f"No reflection generated for user {user_id} - no memories found",
                timestamp=datetime.utcnow()
            )

    except Exception as e:
        logger.error(f"Error triggering reflection cycle: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger reflection cycle: {str(e)}"
        )

@router.get("/insights", response_model=BaseResponse, tags=["Reflection"])
@require_read
async def get_user_insights(
    user_id: int = Query(..., description="User ID to get insights for"),
    days_back: int = Query(default=30, description="Days back to analyze for insights"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Get AI-generated insights about a user.

    Analyzes user patterns and provides actionable insights.
    """
    try:
        logger.info(f"Insights request for user {user_id}")

        # Get recent memories for analysis
        recent_memories = await memory_storage.get_memories(user_id=user_id)

        if not recent_memories:
            return BaseResponse(
                success=False,
                message=f"No memories found for user {user_id}",
                timestamp=datetime.utcnow()
            )

        # Generate insights using reflection manager
        # Note: This would need a specific insights method in reflection_manager
        # For now, return basic insights

        # Analyze patterns
        memory_types = {}
        total_importance = 0
        importance_count = 0

        for memory in recent_memories:
            memory_types[memory.memory_type] = memory_types.get(memory.memory_type, 0) + 1
            if memory.importance_score:
                total_importance += memory.importance_score
                importance_count += 1

        avg_importance = total_importance / importance_count if importance_count > 0 else 0

        insights = {
            "memory_distribution": memory_types,
            "average_importance": round(avg_importance, 2),
            "total_memories": len(recent_memories),
            "most_common_type": max(memory_types.items(), key=lambda x: x[1])[0] if memory_types else None,
            "insights": [
                f"User has {len(recent_memories)} memories in the last {days_back} days",
                f"Average memory importance: {round(avg_importance, 2)}/10",
                f"Most active memory type: {max(memory_types.items(), key=lambda x: x[1])[0] if memory_types else 'None'}"
            ]
        }

        return BaseResponse(
            success=True,
            message=f"Generated insights for user {user_id}",
            timestamp=datetime.utcnow()
        ).dict() | {"insights": insights}

    except Exception as e:
        logger.error(f"Error generating insights: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate insights: {str(e)}"
        )

@router.post("/maintenance", response_model=BaseResponse, tags=["Reflection"])
@require_write
async def perform_maintenance(
    user_id: int = Query(..., description="User ID to perform maintenance for"),
    compress_memories: bool = Query(default=True, description="Whether to compress old memories"),
    generate_reflection: bool = Query(default=True, description="Whether to generate reflection"),
    cleanup_memories: bool = Query(default=False, description="Whether to cleanup low-importance memories"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Perform maintenance operations for a user.

    Runs compression, reflection generation, and cleanup operations.
    """
    try:
        logger.info(f"Maintenance request for user {user_id}")

        # Perform maintenance using reflection manager
        results = await reflection_manager.perform_maintenance(
            user_id=user_id,
            compress_old_memories=compress_memories,
            generate_reflections=generate_reflection,
            cleanup_low_importance=cleanup_memories
        )

        return BaseResponse(
            success=True,
            message=f"Maintenance completed for user {user_id}",
            timestamp=datetime.utcnow()
        ).dict() | {"results": results}

    except Exception as e:
        logger.error(f"Error performing maintenance: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to perform maintenance: {str(e)}"
        )