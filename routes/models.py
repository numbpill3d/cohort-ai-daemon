"""
API Models for Splicer's Cohort Daemon

This module defines Pydantic models for request/response validation
and data serialization in the REST API endpoints.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Dict, Any, Optional, Union
from datetime import datetime
from enum import Enum

# Authentication Models
class APIKeyAuth(BaseModel):
    """API key authentication model"""
    api_key: str = Field(..., description="API key for authentication")

# Common Response Models
class BaseResponse(BaseModel):
    """Base response model with common fields"""
    success: bool
    message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class ErrorResponse(BaseResponse):
    """Error response model"""
    success: bool = False
    error: str
    details: Optional[Dict[str, Any]] = None

class PaginationParams(BaseModel):
    """Pagination parameters"""
    limit: int = Field(default=50, ge=1, le=1000, description="Number of items per page")
    offset: int = Field(default=0, ge=0, description="Number of items to skip")

class PaginatedResponse(BaseResponse):
    """Paginated response model"""
    success: bool = True
    data: List[Any]
    total: int
    limit: int
    offset: int
    has_more: bool

# Chat Models
class ChatRequest(BaseModel):
    """Chat request model"""
    message: str = Field(..., min_length=1, max_length=4000, description="Message to send")
    user_id: Optional[int] = Field(None, description="User ID for conversation context")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="AI temperature setting")
    max_tokens: Optional[int] = Field(default=1000, ge=1, le=4000, description="Maximum response tokens")
    context: Optional[List[Dict[str, str]]] = Field(default=None, description="Additional context messages")

class ChatResponse(BaseResponse):
    """Chat response model"""
    response: str
    user_id: Optional[int] = None
    tokens_used: Optional[int] = None
    model_used: Optional[str] = None

class ConversationHistoryResponse(PaginatedResponse):
    """Conversation history response"""
    data: List[Dict[str, Any]]

class ChatStreamResponse(BaseModel):
    """Streaming chat response chunk"""
    chunk: str
    finished: bool = False
    tokens_used: Optional[int] = None

# Memory Models
class MemoryType(str, Enum):
    """Memory type enumeration"""
    OBSERVATION = "observation"
    REFLECTION = "reflection"
    PLAN = "plan"
    CONVERSATION = "conversation"
    EVENT = "event"

class MemoryRequest(BaseModel):
    """Memory creation request"""
    user_id: int = Field(..., description="User ID")
    memory_type: MemoryType = Field(..., description="Type of memory")
    content: str = Field(..., min_length=1, max_length=10000, description="Memory content")
    summary: Optional[str] = Field(None, max_length=1000, description="Memory summary")
    importance_score: Optional[int] = Field(None, ge=0, le=10, description="Importance score (0-10)")

class MemoryResponse(BaseModel):
    """Memory response model"""
    memory_id: int
    user_id: int
    memory_type: str
    content: str
    summary: Optional[str]
    importance_score: Optional[int]
    created_at: datetime
    compressed_at: Optional[datetime]

class MemoryUpdateRequest(BaseModel):
    """Memory update request"""
    content: Optional[str] = Field(None, max_length=10000)
    summary: Optional[str] = Field(None, max_length=1000)
    importance_score: Optional[int] = Field(None, ge=0, le=10)

class MemoryFilterParams(PaginationParams):
    """Memory filtering parameters"""
    user_id: Optional[int] = None
    memory_type: Optional[MemoryType] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None

class MemoryStatsResponse(BaseResponse):
    """Memory statistics response"""
    total_memories: int
    memory_types: Dict[str, int]
    average_importance: float
    compressed_count: int

class MemoryCompressionRequest(BaseModel):
    """Memory compression request"""
    user_id: int
    max_age_days: Optional[int] = Field(default=14, ge=1, description="Maximum age in days")
    format: str = Field(default="brief", description="Summary format")

# Reflection Models
class ReflectionType(str, Enum):
    """Reflection type enumeration"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MILESTONE = "milestone"
    CONVERSATION = "conversation"

class ReflectionRequest(BaseModel):
    """Reflection generation request"""
    user_id: int = Field(..., description="User ID")
    reflection_type: ReflectionType = Field(..., description="Type of reflection")
    days_back: int = Field(default=7, ge=1, le=365, description="Days to look back")

class ReflectionResponse(BaseModel):
    """Reflection response model"""
    reflection_id: Optional[int]
    user_id: int
    reflection_type: str
    content: str
    insights: List[str]
    patterns: List[str]
    timestamp: datetime
    stored_as_memory: bool

class ReflectionHistoryResponse(PaginatedResponse):
    """Reflection history response"""
    data: List[ReflectionResponse]

# Status Models
class ComponentStatus(str, Enum):
    """Component status enumeration"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

class HealthCheckResponse(BaseResponse):
    """Health check response"""
    status: ComponentStatus
    checks: Dict[str, Any]
    uptime: Optional[float] = None

class ComponentHealth(BaseModel):
    """Individual component health"""
    name: str
    status: ComponentStatus
    message: Optional[str] = None
    last_check: Optional[datetime] = None
    metrics: Optional[Dict[str, Any]] = None

class SystemStatusResponse(BaseResponse):
    """System status response"""
    overall_status: ComponentStatus
    components: List[ComponentHealth]
    uptime: Optional[float] = None
    version: Optional[str] = None

class SystemMetricsResponse(BaseResponse):
    """System metrics response"""
    memory_usage: Dict[str, float]
    api_requests: Dict[str, int]
    active_users: int
    total_conversations: int
    total_memories: int
    timestamp: datetime

class StatusComponentsResponse(BaseResponse):
    """Status components response"""
    components: Dict[str, ComponentHealth]

# WebSocket Models
class WebSocketMessage(BaseModel):
    """WebSocket message model"""
    type: str
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# Configuration Models
class APIConfigResponse(BaseResponse):
    """API configuration response"""
    rate_limits: Dict[str, Any]
    authentication: Dict[str, Any]
    features: Dict[str, bool]
    endpoints: List[str]

# Validation helpers
@validator('importance_score')
def validate_importance_score(cls, v):
    if v is not None and (v < 0 or v > 10):
        raise ValueError('Importance score must be between 0 and 10')
    return v

@validator('temperature')
def validate_temperature(cls, v):
    if v < 0.0 or v > 2.0:
        raise ValueError('Temperature must be between 0.0 and 2.0')
    return v