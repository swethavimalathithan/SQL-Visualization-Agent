"""
In-memory session and conversation state management.
Manages chat sessions, schema caches, and conversation history.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from app.core.logging import get_logger
from app.core.security import generate_secure_id

logger = get_logger(__name__)


@dataclass
class Message:
    """A single message in a conversation."""

    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatSession:
    """Represents a chat session with a database connection."""

    session_id: str
    user_id: str
    connection_id: str
    messages: List[Message] = field(default_factory=list)
    schema_cache: Optional[Dict[str, Any]] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_message(self, role: str, content: str, metadata: Optional[Dict[str, Any]] = None) -> Message:
        """Add a message to the conversation history."""
        message = Message(
            role=role,
            content=content,
            metadata=metadata or {},
        )
        self.messages.append(message)
        self.last_activity = datetime.utcnow()
        return message

    def get_history(self, limit: Optional[int] = None) -> List[Dict[str, str]]:
        """Get conversation history in a format suitable for LLM context."""
        messages = self.messages[-limit:] if limit else self.messages
        return [{"role": m.role, "content": m.content} for m in messages]

    def set_schema_cache(self, schema: Dict[str, Any]) -> None:
        """Cache the database schema for this session."""
        self.schema_cache = schema
        self.last_activity = datetime.utcnow()

    def clear_schema_cache(self) -> None:
        """Clear the cached schema."""
        self.schema_cache = None


class SessionManager:
    """
    Manages chat sessions in memory.
    Includes automatic cleanup of expired sessions.
    """

    def __init__(
        self,
        session_ttl_minutes: int = 60,
        max_sessions_per_user: int = 10,
        cleanup_interval_minutes: int = 5,
    ):
        self._sessions: Dict[str, ChatSession] = {}
        self._user_sessions: Dict[str, List[str]] = {}  # user_id -> [session_ids]
        self._lock = asyncio.Lock()
        self._session_ttl = timedelta(minutes=session_ttl_minutes)
        self._max_sessions_per_user = max_sessions_per_user
        self._cleanup_interval = cleanup_interval_minutes
        self._cleanup_task: Optional[asyncio.Task] = None

    async def start_cleanup_task(self) -> None:
        """Start the background cleanup task."""
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
            logger.info("Started session cleanup task")

    async def stop_cleanup_task(self) -> None:
        """Stop the background cleanup task."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None
            logger.info("Stopped session cleanup task")

    async def _cleanup_loop(self) -> None:
        """Periodically clean up expired sessions."""
        while True:
            try:
                await asyncio.sleep(self._cleanup_interval * 60)
                await self._cleanup_expired_sessions()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in session cleanup: {e}")

    async def _cleanup_expired_sessions(self) -> None:
        """Remove sessions that have exceeded their TTL."""
        async with self._lock:
            now = datetime.utcnow()
            expired = [
                session_id
                for session_id, session in self._sessions.items()
                if now - session.last_activity > self._session_ttl
            ]

            for session_id in expired:
                session = self._sessions.pop(session_id)
                if session.user_id in self._user_sessions:
                    self._user_sessions[session.user_id] = [
                        sid for sid in self._user_sessions[session.user_id]
                        if sid != session_id
                    ]

            if expired:
                logger.info(f"Cleaned up {len(expired)} expired sessions")

    async def create_session(
        self,
        user_id: str,
        connection_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ChatSession:
        """
        Create a new chat session.

        Args:
            user_id: The user's ID
            connection_id: The database connection ID
            metadata: Optional session metadata

        Returns:
            New ChatSession instance
        """
        async with self._lock:
            # Enforce max sessions per user
            user_session_ids = self._user_sessions.get(user_id, [])
            if len(user_session_ids) >= self._max_sessions_per_user:
                # Remove oldest session
                oldest_id = user_session_ids[0]
                if oldest_id in self._sessions:
                    del self._sessions[oldest_id]
                user_session_ids = user_session_ids[1:]

            # Create new session
            session_id = generate_secure_id(prefix="sess_")
            session = ChatSession(
                session_id=session_id,
                user_id=user_id,
                connection_id=connection_id,
                metadata=metadata or {},
            )

            self._sessions[session_id] = session
            self._user_sessions.setdefault(user_id, []).append(session_id)

            logger.info(f"Created session {session_id} for user {user_id}")
            return session

    async def get_session(self, session_id: str) -> Optional[ChatSession]:
        """Get a session by ID."""
        async with self._lock:
            session = self._sessions.get(session_id)
            if session:
                session.last_activity = datetime.utcnow()
            return session

    async def get_user_sessions(self, user_id: str) -> List[ChatSession]:
        """Get all sessions for a user."""
        async with self._lock:
            session_ids = self._user_sessions.get(user_id, [])
            return [
                self._sessions[sid]
                for sid in session_ids
                if sid in self._sessions
            ]

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        async with self._lock:
            if session_id not in self._sessions:
                return False

            session = self._sessions.pop(session_id)
            if session.user_id in self._user_sessions:
                self._user_sessions[session.user_id] = [
                    sid for sid in self._user_sessions[session.user_id]
                    if sid != session_id
                ]

            logger.info(f"Deleted session {session_id}")
            return True

    async def delete_user_sessions(self, user_id: str) -> int:
        """Delete all sessions for a user."""
        async with self._lock:
            session_ids = self._user_sessions.pop(user_id, [])
            for session_id in session_ids:
                self._sessions.pop(session_id, None)

            if session_ids:
                logger.info(f"Deleted {len(session_ids)} sessions for user {user_id}")
            return len(session_ids)

    def get_stats(self) -> Dict[str, Any]:
        """Get session manager statistics."""
        return {
            "total_sessions": len(self._sessions),
            "total_users_with_sessions": len(self._user_sessions),
            "session_ttl_minutes": self._session_ttl.total_seconds() / 60,
            "max_sessions_per_user": self._max_sessions_per_user,
        }


# Singleton instance
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get the singleton session manager."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager
