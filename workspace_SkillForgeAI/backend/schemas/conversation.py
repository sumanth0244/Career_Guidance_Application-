"""Conversation schemas."""
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class MessageRole(str, Enum):
    AI = "ai"
    STUDENT = "student"
    SYSTEM = "system"


class ConversationStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"
    ABANDONED = "abandoned"


class ConversationStartRequest(BaseModel):
    """Request to start a conversation session."""
    profile_id: int


class ConversationStartResponse(BaseModel):
    """Response after starting conversation."""
    session_id: int
    profile_id: int
    first_question: Optional[str] = None
    missing_fields: List[str] = []
    total_missing: int = 0
    is_essential: bool = True
    skippable: bool = False
    extracted_context: Dict[str, Any] = {}
    message: str


class ConversationMessageRequest(BaseModel):
    """Student message in conversation."""
    session_id: int
    content: str = Field(..., min_length=1, max_length=5000)
    field_addressed: Optional[str] = None
    is_skip: bool = False


class ConversationMessageResponse(BaseModel):
    """AI response in conversation."""
    message: str
    field_addressed: Optional[str] = None
    validation_error: Optional[str] = None
    is_complete: bool = False
    next_question: Optional[str] = None
    next_field: Optional[str] = None
    is_essential: bool = True
    skippable: bool = False
    progress: int = 0  # 0-100
    missing_remaining: int = 0


class ConversationMessageHistory(BaseModel):
    """Message in conversation history."""
    id: int
    role: MessageRole
    content: str
    field_addressed: Optional[str] = None
    is_skip: bool = False
    validation_error: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationHistoryResponse(BaseModel):
    """Full conversation history."""
    session_id: int
    profile_id: int
    status: ConversationStatus
    messages: List[ConversationMessageHistory]
    turn_count: int
    missing_fields: List[str] = []
    started_at: datetime
    completed_at: Optional[datetime] = None


class ConversationResumeRequest(BaseModel):
    """Request to resume a conversation."""
    session_id: int