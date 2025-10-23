"""
Chat and Conversation Endpoints

This module provides REST API endpoints for chat functionality including:
- Direct AI conversation
- Conversation history retrieval
- Streaming chat responses
- Context management and session handling
"""

import json
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query, status
from fastapi.responses import StreamingResponse

from .models import (
    ChatRequest, ChatResponse, ConversationHistoryResponse,
    BaseResponse, ErrorResponse, PaginationParams
)
from .auth import APIKey, get_api_key, require_write, require_read
from core.ai_integration import provider_manager, response_processor
from memory.storage import memory_storage
from memory.context_manager import context_manager

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

@router.post("/", response_model=ChatResponse, tags=["Chat"])
@require_write
async def chat_with_ai(
    request: ChatRequest,
    api_key: APIKey = Depends(get_api_key)
) -> ChatResponse:
    """
    Send a message to the AI and get a response.

    This endpoint processes chat requests through the AI integration system
    and optionally stores conversations in the memory system.
    """
    try:
        logger.info(f"Chat request received from user {request.user_id}")

        # Get a healthy AI provider
        provider = await provider_manager.get_healthy_provider()
        if not provider:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No AI provider available"
            )

        # Assemble context if user_id provided
        context = ""
        if request.user_id:
            try:
                context_data = await context_manager.assemble_context(
                    request.user_id,
                    topic="recent_conversation"
                )
                if context_data.entries:
                    context = "\n".join([entry.content for entry in context_data.entries[-5:]])
            except Exception as e:
                logger.warning(f"Error assembling context for user {request.user_id}: {e}")

        # Prepare prompt with context
        full_prompt = request.message
        if context:
            full_prompt = f"Context:\n{context}\n\nUser: {request.message}\n\nAssistant:"

        # Generate response
        response_text = await provider.generate_response(
            prompt=full_prompt,
            max_tokens=request.max_tokens,
            temperature=request.temperature
        )

        # Process response
        clean_response = response_processor.clean_response(response_text)

        # Store conversation in memory if user_id provided
        if request.user_id:
            try:
                await memory_storage.log_conversation(
                    user_id=request.user_id,
                    message=request.message,
                    response=clean_response,
                    metadata={
                        "temperature": request.temperature,
                        "max_tokens": request.max_tokens,
                        "model_used": getattr(provider, 'current_model', 'unknown'),
                        "api_key_id": api_key.key_id
                    }
                )
                logger.info(f"Conversation logged for user {request.user_id}")
            except Exception as e:
                logger.error(f"Error logging conversation: {e}")

        # Calculate tokens used (estimate)
        tokens_used = len(full_prompt.split()) + len(clean_response.split())

        return ChatResponse(
            success=True,
            response=clean_response,
            user_id=request.user_id,
            tokens_used=tokens_used,
            model_used=getattr(provider, 'current_model', 'unknown'),
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat processing failed: {str(e)}"
        )

@router.post("/stream", tags=["Chat"])
@require_write
async def chat_stream(
    request: ChatRequest,
    api_key: APIKey = Depends(get_api_key)
):
    """
    Stream chat responses in real-time.

    Returns a streaming response that sends chunks of the AI response
    as they are generated for better user experience.
    """
    async def generate_response():
        try:
            logger.info(f"Chat stream request received from user {request.user_id}")

            # Get a healthy AI provider
            provider = await provider_manager.get_healthy_provider()
            if not provider:
                yield f"data: {json.dumps({'error': 'No AI provider available'})}\n\n"
                return

            # Assemble context if user_id provided
            context = ""
            if request.user_id:
                try:
                    context_data = await context_manager.assemble_context(
                        request.user_id,
                        topic="recent_conversation"
                    )
                    if context_data.entries:
                        context = "\n".join([entry.content for entry in context_data.entries[-5:]])
                except Exception as e:
                    logger.warning(f"Error assembling context for user {request.user_id}: {e}")

            # Prepare prompt with context
            full_prompt = request.message
            if context:
                full_prompt = f"Context:\n{context}\n\nUser: {request.message}\n\nAssistant:"

            # Stream response
            tokens_used = 0
            async for chunk in provider.stream_response(
                prompt=full_prompt,
                max_tokens=request.max_tokens,
                temperature=request.temperature
            ):
                tokens_used += len(chunk.split()) if chunk.strip() else 0

                response_data = {
                    "chunk": chunk,
                    "finished": False,
                    "tokens_used": tokens_used
                }

                yield f"data: {json.dumps(response_data)}\n\n"

            # Send completion signal
            completion_data = {
                "chunk": "",
                "finished": True,
                "tokens_used": tokens_used,
                "model_used": getattr(provider, 'current_model', 'unknown')
            }

            # Store conversation in memory if user_id provided
            if request.user_id:
                try:
                    # We need the full response for logging, but we don't have it here
                    # This is a limitation of streaming - we'll log with a note
                    await memory_storage.log_conversation(
                        user_id=request.user_id,
                        message=request.message,
                        response="[STREAMED_RESPONSE]",
                        metadata={
                            "temperature": request.temperature,
                            "max_tokens": request.max_tokens,
                            "model_used": getattr(provider, 'current_model', 'unknown'),
                            "api_key_id": api_key.key_id,
                            "streamed": True
                        }
                    )
                except Exception as e:
                    logger.error(f"Error logging streamed conversation: {e}")

            yield f"data: {json.dumps(completion_data)}\n\n"

        except Exception as e:
            logger.error(f"Error in chat stream: {str(e)}", exc_info=True)
            error_data = {"error": str(e)}
            yield f"data: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        generate_response(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@router.get("/history", response_model=ConversationHistoryResponse, tags=["Chat"])
@require_read
async def get_conversation_history(
    user_id: int = Query(..., description="User ID to get history for"),
    limit: int = Query(default=50, ge=1, le=1000, description="Number of conversations to retrieve"),
    offset: int = Query(default=0, ge=0, description="Number of conversations to skip"),
    api_key: APIKey = Depends(get_api_key)
) -> ConversationHistoryResponse:
    """
    Retrieve conversation history for a user.

    Returns paginated conversation history with filtering options.
    """
    try:
        logger.info(f"Conversation history request for user {user_id}")

        # Get conversations from memory storage
        conversations = await memory_storage.get_conversations(
            user_id=user_id,
            limit=limit,
            offset=offset
        )

        # Convert to response format
        conversation_data = []
        for conv in conversations:
            conversation_data.append({
                "conversation_id": conv.conversation_id,
                "user_id": conv.user_id,
                "message": conv.message,
                "response": conv.response,
                "timestamp": conv.timestamp.isoformat(),
                "metadata": conv.metadata
            })

        total_count = len(conversation_data)  # This is approximate since we don't have total count

        return ConversationHistoryResponse(
            success=True,
            data=conversation_data,
            total=total_count,
            limit=limit,
            offset=offset,
            has_more=offset + limit < total_count,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Error retrieving conversation history: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve conversation history: {str(e)}"
        )

@router.delete("/history", response_model=BaseResponse, tags=["Chat"])
@require_write
async def clear_conversation_history(
    user_id: int = Query(..., description="User ID to clear history for"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Clear conversation history for a user.

    This will remove all conversation logs for the specified user.
    Use with caution as this action cannot be undone.
    """
    try:
        logger.info(f"Clear conversation history request for user {user_id}")

        # Note: The current memory storage doesn't have a method to delete conversations
        # This would need to be implemented in the storage layer
        # For now, we'll return a message indicating this feature needs implementation

        return BaseResponse(
            success=False,
            message="Conversation deletion not yet implemented. Please contact administrator.",
            timestamp=datetime.utcnow()
        )

        # Future implementation would be:
        # await memory_storage.clear_conversations(user_id=user_id)

        # return BaseResponse(
        #     success=True,
        #     message=f"Cleared conversation history for user {user_id}",
        #     timestamp=datetime.utcnow()
        # )

    except Exception as e:
        logger.error(f"Error clearing conversation history: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear conversation history: {str(e)}"
        )

@router.get("/context", response_model=BaseResponse, tags=["Chat"])
@require_read
async def get_user_context(
    user_id: int = Query(..., description="User ID to get context for"),
    topic: str = Query(default="recent", description="Context topic to retrieve"),
    api_key: APIKey = Depends(get_api_key)
) -> BaseResponse:
    """
    Get context information for a user.

    Retrieves contextual information that can be used for better AI responses.
    """
    try:
        logger.info(f"Context request for user {user_id}, topic: {topic}")

        # Get context from context manager
        context_data = await context_manager.assemble_context(
            user_id=user_id,
            topic=topic
        )

        # Format context entries
        context_entries = []
        for entry in context_data.entries:
            context_entries.append({
                "content": entry.content,
                "timestamp": entry.timestamp.isoformat(),
                "importance": entry.importance,
                "metadata": entry.metadata
            })

        return BaseResponse(
            success=True,
            message=f"Context retrieved for user {user_id}",
            timestamp=datetime.utcnow()
        ).dict() | {
            "context": {
                "topic": topic,
                "entries": context_entries,
                "total_entries": len(context_entries)
            }
        }

    except Exception as e:
        logger.error(f"Error retrieving user context: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve user context: {str(e)}"
        )