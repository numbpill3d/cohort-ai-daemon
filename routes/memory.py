"""
Memory Management Endpoints

This module provides REST API endpoints for memory system operations including:
- Memory retrieval with filtering
- Memory creation and updates
- Memory compression and optimization
- Memory statistics and analytics
- Memory cleanup operations
"""

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query, status

from .models import (
    MemoryRequest, MemoryResponse, MemoryUpdateRequest,
    MemoryStatsResponse, BaseResponse, PaginatedResponse,
    MemoryFilterParams, MemoryCompressionRequest,
    MemoryType, ComponentStatus
)
from .auth import APIKey, get_api_key, require_write, require_read
from memory.storage import memory_storage
from memory.reflection_manager import reflection_manager

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

@router.get("/", response_model=PaginatedResponse, tags=["Memory"])
@require_read
async def get_memories(
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    memory_type: Optional[MemoryType] = Query(None, description="Filter by memory type"),
    limit: int = Query(default=50, ge=1, le=1000, description="Number of memories to retrieve"),
    offset: int = Query(default=0, ge=0, description="Number of memories to skip"),
    api_key: APIKey = Depends(get_api_key)
) -> PaginatedResponse:
    """
    Retrieve memories with filtering and pagination.

    Returns a paginated list of memories with optional filtering by user and type.
    """
    try:
        logger.info(f"Memory retrieval request - user: {user_id}, type: {memory_type}")

        # Get memories from storage
        memories = await memory_storage.get_memories(
            user_id=user_id,
            memory_type=memory_type.value if memory_type else None,
            limit=limit,
            offset=offset
        )

        # Convert to response format
        memory_data = []
        for memory in memories:
            memory_data.append({
                "memory_id": memory.memory_id,
                "user_id": memory.user_id,
                "memory_type": memory.memory_type,
                "content": memory.content,
                "summary": memory.summary,
                "importance_score": memory.importance_score,
                "created_at": memory.created_at.isoformat(),
                "compressed_at": memory.compressed_at.isoformat() if memory.compressed_at else None
            })

        # Get total count (approximate)
        total_count = len(memory_data)

        return PaginatedResponse(
            success=True,
            data=memory_data,
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=offset + limit < total_count,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error retrieving memories: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve memories: {str(e)}"
        )

@router.post("/", response_model=BaseResponse, tags=["Memory"])
@require_write
async def create_memory(
    request: MemoryRequest,
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Create a new memory.

    Adds a new memory to the system with the specified content and metadata.
    """
    try:
        logger.info(f"Memory creation request for user {request.user_id}")

        # Create memory in storage
        memory_id = await memory_storage.add_memory(
            user_id=request.user_id,
            memory_type=request.memory_type.value,
            content=request.content,
            summary=request.summary,
            importance_score=request.importance_score
        )

        if memory_id:
            return BaseResponse(
                success=True,
                message=f"Memory created successfully with ID {memory_id}",
                timestamp=datetime.utcnow()
            ).dict() | {"memory_id": memory_id}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to create memory"
            )

    except Exception as e:
        logger.error(f"Error creating memory: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create memory: {str(e)}"
        )

@router.get("/{memory_id}", response_model=MemoryResponse, tags=["Memory"])
@require_read
async def get_memory(
    memory_id: int,
    api_key: APIKey = Depends(get_api_key)
) -> MemoryResponse:
    """
    Get a specific memory by ID.

    Returns detailed information about a single memory.
    """
    try:
        logger.info(f"Memory retrieval request for ID {memory_id}")

        # Get all memories and find the specific one
        memories = await memory_storage.get_memories()
        memory = next((mem for mem in memories if mem.memory_id == memory_id), None)

        if not memory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Memory with ID {memory_id} not found"
            )

        return MemoryResponse(
            memory_id=memory.memory_id,
            user_id=memory.user_id,
            memory_type=memory.memory_type,
            content=memory.content,
            summary=memory.summary,
            importance_score=memory.importance_score,
            created_at=memory.created_at,
            compressed_at=memory.compressed_at
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving memory {memory_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve memory: {str(e)}"
        )

@router.put("/{memory_id}", response_model=BaseResponse, tags=["Memory"])
@require_write
async def update_memory(
    memory_id: int,
    request: MemoryUpdateRequest,
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Update a memory.

    Updates the content, summary, or importance score of an existing memory.
    """
    try:
        logger.info(f"Memory update request for ID {memory_id}")

        # Update memory in storage
        success = await memory_storage.update_memory(
            memory_id=memory_id,
            content=request.content,
            summary=request.summary,
            importance_score=request.importance_score
        )

        if success:
            return BaseResponse(
                success=True,
                message=f"Memory {memory_id} updated successfully",
                timestamp=datetime.utcnow()
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Memory with ID {memory_id} not found or update failed"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating memory {memory_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update memory: {str(e)}"
        )

@router.delete("/{memory_id}", response_model=BaseResponse, tags=["Memory"])
@require_write
async def delete_memory(
    memory_id: int,
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Delete a memory.

    Permanently removes a memory from the system. Use with caution.
    """
    try:
        logger.info(f"Memory deletion request for ID {memory_id}")

        # Delete memory from storage
        success = await memory_storage.delete_memory(memory_id)

        if success:
            return BaseResponse(
                success=True,
                message=f"Memory {memory_id} deleted successfully",
                timestamp=datetime.utcnow()
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Memory with ID {memory_id} not found or deletion failed"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting memory {memory_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete memory: {str(e)}"
        )

@router.get("/stats/{user_id}", response_model=MemoryStatsResponse, tags=["Memory"])
@require_read
async def get_memory_stats(
    user_id: int,
    api_key: APIKey = Depends(get_api_key)
) -> MemoryStatsResponse:
    """
    Get memory statistics for a user.

    Returns comprehensive statistics about a user's memory usage and patterns.
    """
    try:
        logger.info(f"Memory stats request for user {user_id}")

        # Get statistics from storage
        stats = await memory_storage.get_memory_statistics(user_id)

        # Get additional statistics
        all_memories = await memory_storage.get_memories(user_id=user_id)
        compressed_count = len([mem for mem in all_memories if mem.compressed_at is not None])

        # Enhance stats with additional information
        enhanced_stats = {
            "total_memories": stats.get("total_memories", 0),
            "memory_types": stats.get("memory_types", {}),
            "average_importance": stats.get("average_importance", 0.0),
            "compressed_count": compressed_count,
            "compression_ratio": (compressed_count / max(stats.get("total_memories", 1), 1)) * 100
        }

        return MemoryStatsResponse(
            success=True,
            total_memories=enhanced_stats["total_memories"],
            memory_types=enhanced_stats["memory_types"],
            average_importance=enhanced_stats["average_importance"],
            timestamp=datetime.utcnow()
        ).dict() | {"compressed_count": enhanced_stats["compressed_count"]}

    except Exception as e:
        logger.error(f"Error retrieving memory stats for user {user_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve memory statistics: {str(e)}"
        )

@router.post("/compress", response_model=BaseResponse, tags=["Memory"])
@require_write
async def compress_memories(
    request: MemoryCompressionRequest,
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Trigger memory compression for a user.

    Compresses old memories using AI summarization to optimize storage.
    """
    try:
        logger.info(f"Memory compression request for user {request.user_id}")

        # Compress memories using reflection manager
        compressed_count = await reflection_manager.compress_user_memories(
            user_id=request.user_id,
            max_age_days=request.max_age_days
        )

        return BaseResponse(
            success=True,
            message=f"Compressed {compressed_count} memories for user {request.user_id}",
            timestamp=datetime.utcnow()
        ).dict() | {"compressed_count": compressed_count}

    except Exception as e:
        logger.error(f"Error compressing memories for user {request.user_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compress memories: {str(e)}"
        )

@router.post("/cleanup", response_model=BaseResponse, tags=["Memory"])
@require_write
async def cleanup_memories(
    user_id: int = Query(..., description="User ID to cleanup memories for"),
    max_age_days: Optional[int] = Query(None, description="Maximum age of memories to keep"),
    min_importance: Optional[int] = Query(None, description="Minimum importance score to keep"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Clean up old or low-importance memories.

    Removes memories that are too old or have low importance scores.
    """
    try:
        logger.info(f"Memory cleanup request for user {user_id}")

        # Perform cleanup using reflection manager
        cleaned_count = await reflection_manager.cleanup_manager.cleanup_old_memories(
            user_id=user_id,
            max_age_days=max_age_days,
            min_importance=min_importance
        )

        return BaseResponse(
            success=True,
            message=f"Cleaned up {cleaned_count} memories for user {user_id}",
            timestamp=datetime.utcnow()
        ).dict() | {"cleaned_count": cleaned_count}

    except Exception as e:
        logger.error(f"Error cleaning up memories for user {user_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cleanup memories: {str(e)}"
        )

@router.post("/summary", response_model=BaseResponse, tags=["Memory"])
@require_read
async def generate_memory_summary(
    user_id: int = Query(..., description="User ID to generate summary for"),
    memory_type: Optional[MemoryType] = Query(None, description="Filter by memory type"),
    days_back: int = Query(default=7, description="Days back to include in summary"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Generate a summary of user memories.

    Uses AI to create a comprehensive summary of the user's memory patterns.
    """
    try:
        logger.info(f"Memory summary request for user {user_id}")

        # Get memories for the user
        memories = await memory_storage.get_memories(
            user_id=user_id,
            memory_type=memory_type.value if memory_type else None
        )

        # Filter by date if needed (simplified - would need date filtering in storage)
        # For now, we'll use all memories

        if not memories:
            return BaseResponse(
                success=False,
                message=f"No memories found for user {user_id}",
                timestamp=datetime.utcnow()
            )

        # Generate summary using reflection manager
        # Note: This would need to be implemented in reflection_manager
        # For now, return a basic summary

        return BaseResponse(
            success=True,
            message=f"Generated summary for {len(memories)} memories",
            timestamp=datetime.utcnow()
        ).dict() | {
            "summary": f"User has {len(memories)} memories of types: {set(m.memory_type for m in memories)}",
            "total_memories": len(memories)
        }

    except Exception as e:
        logger.error(f"Error generating memory summary for user {user_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate memory summary: {str(e)}"
        )