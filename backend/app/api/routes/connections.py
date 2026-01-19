"""
Database connection management API routes.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import CurrentUser, get_auth_service
from app.auth.service import AuthService
from app.contracts.database import (
    ConnectionCreateRequest,
    ConnectionResponse,
    ConnectionTestRequest,
    ConnectionTestResponse,
)
from app.core.database import get_pool_manager

router = APIRouter(prefix="/connections", tags=["connections"])


@router.post("", response_model=ConnectionResponse, status_code=status.HTTP_201_CREATED)
async def create_connection(
    request: ConnectionCreateRequest,
    current_user: CurrentUser,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Create a new database connection."""
    # First test the connection
    pool_manager = get_pool_manager()
    test_url = pool_manager.build_connection_url(
        dialect=request.dialect.value,
        host=request.host,
        port=request.port,
        database=request.database,
        username=request.username,
        password=request.password.get_secret_value(),
        ssl_enabled=request.ssl_enabled,
    )

    test_result = await pool_manager.test_connection(test_url, timeout=request.connection_timeout)

    if not test_result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Connection failed: {test_result['error']}",
        )

    # Store the connection
    connection = await auth_service.create_connection(
        user_id=current_user.id,
        name=request.name,
        dialect=request.dialect.value,
        host=request.host,
        port=request.port,
        database=request.database,
        username=request.username,
        password=request.password.get_secret_value(),
        ssl_enabled=request.ssl_enabled,
    )

    return ConnectionResponse(
        id=connection.id,
        name=connection.name,
        dialect=request.dialect,
        host=connection.host,
        port=connection.port,
        database=connection.database,
        username=connection.username,
        ssl_enabled=connection.ssl_enabled,
        created_at=connection.created_at,
        last_used_at=connection.last_used_at,
    )


@router.get("", response_model=List[ConnectionResponse])
async def list_connections(
    current_user: CurrentUser,
    auth_service: AuthService = Depends(get_auth_service),
):
    """List all connections for the current user."""
    connections = await auth_service.get_user_connections(current_user.id)

    return [
        ConnectionResponse(
            id=conn.id,
            name=conn.name,
            dialect=conn.dialect,
            host=conn.host,
            port=conn.port,
            database=conn.database,
            username=conn.username,
            ssl_enabled=conn.ssl_enabled,
            created_at=conn.created_at,
            last_used_at=conn.last_used_at,
        )
        for conn in connections
    ]


@router.get("/{connection_id}", response_model=ConnectionResponse)
async def get_connection(
    connection_id: str,
    current_user: CurrentUser,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Get a specific connection."""
    connection = await auth_service.get_connection(connection_id, current_user.id)

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found",
        )

    return ConnectionResponse(
        id=connection.id,
        name=connection.name,
        dialect=connection.dialect,
        host=connection.host,
        port=connection.port,
        database=connection.database,
        username=connection.username,
        ssl_enabled=connection.ssl_enabled,
        created_at=connection.created_at,
        last_used_at=connection.last_used_at,
    )


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(
    connection_id: str,
    current_user: CurrentUser,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Delete a connection."""
    # Close any active pool
    pool_manager = get_pool_manager()
    await pool_manager.close_pool(connection_id)

    # Delete from database
    deleted = await auth_service.delete_connection(connection_id, current_user.id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found",
        )


@router.post("/{connection_id}/test", response_model=ConnectionTestResponse)
async def test_existing_connection(
    connection_id: str,
    current_user: CurrentUser,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Test an existing connection."""
    connection = await auth_service.get_connection(connection_id, current_user.id)

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found",
        )

    # Decrypt password and test
    password = auth_service.decrypt_connection_password(connection)
    pool_manager = get_pool_manager()

    test_url = pool_manager.build_connection_url(
        dialect=connection.dialect,
        host=connection.host,
        port=connection.port,
        database=connection.database,
        username=connection.username,
        password=password,
        ssl_enabled=connection.ssl_enabled,
    )

    result = await pool_manager.test_connection(test_url)

    return ConnectionTestResponse(
        success=result["success"],
        server_version=result["server_version"],
        error=result["error"],
    )


@router.post("/test", response_model=ConnectionTestResponse)
async def test_connection(
    request: ConnectionTestRequest,
    current_user: CurrentUser,
):
    """Test a database connection without saving it."""
    pool_manager = get_pool_manager()

    test_url = pool_manager.build_connection_url(
        dialect=request.dialect.value,
        host=request.host,
        port=request.port,
        database=request.database,
        username=request.username,
        password=request.password.get_secret_value(),
        ssl_enabled=request.ssl_enabled,
    )

    result = await pool_manager.test_connection(test_url, timeout=request.timeout)

    return ConnectionTestResponse(
        success=result["success"],
        server_version=result["server_version"],
        error=result["error"],
    )
