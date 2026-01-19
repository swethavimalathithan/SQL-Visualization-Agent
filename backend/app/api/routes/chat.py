"""
Chat API routes for SQL query conversations.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.agents.orchestrator import OrchestratorAgent
from app.auth.dependencies import CurrentUser, get_auth_service
from app.auth.service import AuthService
from app.contracts.orchestrator import ChatRequest, ChatResponse, OrchestratorInput
from app.core.database import get_pool_manager
from app.core.session import get_session_manager
from app.llm.gemini import get_gemini_client

router = APIRouter(prefix="/chat", tags=["chat"])


class SessionResponse(BaseModel):
    """Response for session info."""
    session_id: str
    connection_id: str
    message_count: int
    created_at: str
    last_activity: str


class SessionListResponse(BaseModel):
    """Response for listing sessions."""
    sessions: List[SessionResponse]


@router.post("", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    current_user: CurrentUser,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Send a chat message and get a response."""
    session_manager = get_session_manager()
    pool_manager = get_pool_manager()

    # Verify connection belongs to user
    connection = await auth_service.get_connection(request.connection_id, current_user.id)
    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found",
        )

    # Ensure connection pool exists
    if request.connection_id not in pool_manager._pools:
        # Create connection pool
        password = auth_service.decrypt_connection_password(connection)
        connection_url = pool_manager.build_connection_url(
            dialect=connection.dialect,
            host=connection.host,
            port=connection.port,
            database=connection.database,
            username=connection.username,
            password=password,
            ssl_enabled=connection.ssl_enabled,
        )
        await pool_manager.get_engine(request.connection_id, connection_url)

    # Get or create session
    if request.session_id:
        session = await session_manager.get_session(request.session_id)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found",
            )
        # Verify session belongs to user
        if session.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Session does not belong to user",
            )
    else:
        session = await session_manager.create_session(
            user_id=current_user.id,
            connection_id=request.connection_id,
        )

    # Add user message to session
    session.add_message("user", request.message)

    # Get conversation history
    history = session.get_history(limit=10)

    # Run orchestrator
    llm_client = get_gemini_client()
    orchestrator = OrchestratorAgent(llm_client)

    orchestrator_input = OrchestratorInput(
        session_id=session.session_id,
        connection_id=request.connection_id,
        user_message=request.message,
        conversation_history=history[:-1],  # Exclude current message
    )

    result = await orchestrator.run(orchestrator_input)

    if result.status.value == "failure":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.error.message if result.error else "Processing failed",
        )

    output = result.data

    # Add assistant response to session
    session.add_message("assistant", output.response_text)

    # Update connection last used
    await auth_service.update_connection_last_used(request.connection_id)

    return ChatResponse.from_orchestrator_output(output)


@router.get("/sessions", response_model=SessionListResponse)
async def list_sessions(
    current_user: CurrentUser,
):
    """List all chat sessions for the current user."""
    session_manager = get_session_manager()
    sessions = await session_manager.get_user_sessions(current_user.id)

    return SessionListResponse(
        sessions=[
            SessionResponse(
                session_id=s.session_id,
                connection_id=s.connection_id,
                message_count=len(s.messages),
                created_at=s.created_at.isoformat(),
                last_activity=s.last_activity.isoformat(),
            )
            for s in sessions
        ]
    )


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    current_user: CurrentUser,
):
    """Get a specific session with its history."""
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session does not belong to user",
        )

    return {
        "session_id": session.session_id,
        "connection_id": session.connection_id,
        "created_at": session.created_at.isoformat(),
        "last_activity": session.last_activity.isoformat(),
        "messages": [
            {
                "role": m.role,
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in session.messages
        ],
    }


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    current_user: CurrentUser,
):
    """Delete a chat session."""
    session_manager = get_session_manager()
    session = await session_manager.get_session(session_id)

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session does not belong to user",
        )

    await session_manager.delete_session(session_id)
