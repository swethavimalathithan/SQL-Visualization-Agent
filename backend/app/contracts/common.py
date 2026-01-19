"""
Common types shared across all agent contracts.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class AgentStatus(str, Enum):
    """Status of an agent execution."""

    SUCCESS = "success"
    FAILURE = "failure"
    BLOCKED = "blocked"  # Used by safety gate when query is rejected


class AgentError(BaseModel):
    """Error details from an agent execution."""

    code: str
    message: str
    details: Optional[dict[str, Any]] = None


class AgentResult(BaseModel, Generic[T]):
    """
    Standard wrapper for all agent outputs.
    Provides consistent structure for success/failure handling.
    """

    status: AgentStatus
    data: Optional[T] = None
    error: Optional[AgentError] = None
    execution_time_ms: float
    agent_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        arbitrary_types_allowed = True


class ConversationMessage(BaseModel):
    """A single message in conversation history."""

    role: str  # "user" or "assistant"
    content: str


class ConversationContext(BaseModel):
    """Shared context passed through the agent pipeline."""

    session_id: str
    connection_id: str
    user_query: str
    conversation_history: list[ConversationMessage] = Field(default_factory=list)
    schema_cache: Optional[dict[str, Any]] = None
