"""
FastAPI dependencies for authentication.
"""

from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.jwt import TokenData, get_jwt_handler
from app.auth.models import User
from app.auth.service import AuthService
from app.core.database import get_app_database
from app.core.logging import get_logger

logger = get_logger(__name__)

# HTTP Bearer token scheme
security = HTTPBearer()


async def get_auth_service():
    """Dependency to get auth service with database session."""
    db = get_app_database()
    session = db.get_session()
    try:
        yield AuthService(session)
    finally:
        await session.close()


async def get_current_token(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)]
) -> TokenData:
    """
    Dependency to validate and extract token data from Authorization header.

    Raises:
        HTTPException: If token is invalid or expired
    """
    jwt_handler = get_jwt_handler()
    token_data = jwt_handler.verify_token(credentials.credentials, expected_type="access")

    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return token_data


async def get_current_user(
    token_data: Annotated[TokenData, Depends(get_current_token)],
) -> User:
    """
    Dependency to get the current authenticated user.

    Raises:
        HTTPException: If user not found or inactive
    """
    db = get_app_database()
    session = db.get_session()

    try:
        auth_service = AuthService(session)
        user = await auth_service.get_user_by_id(token_data.user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is disabled",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return user
    finally:
        await session.close()


async def get_current_active_superuser(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """
    Dependency to get the current user and verify they are a superuser.

    Raises:
        HTTPException: If user is not a superuser
    """
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return current_user


# Optional authentication - returns None if no token provided
async def get_optional_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(HTTPBearer(auto_error=False))]
) -> Optional[User]:
    """
    Optional dependency that returns the current user if authenticated, None otherwise.
    Useful for endpoints that work both authenticated and unauthenticated.
    """
    if not credentials:
        return None

    jwt_handler = get_jwt_handler()
    token_data = jwt_handler.verify_token(credentials.credentials, expected_type="access")

    if not token_data:
        return None

    db = get_app_database()
    session = db.get_session()

    try:
        auth_service = AuthService(session)
        user = await auth_service.get_user_by_id(token_data.user_id)
        return user if user and user.is_active else None
    finally:
        await session.close()


# Type aliases for cleaner dependency injection
CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentSuperuser = Annotated[User, Depends(get_current_active_superuser)]
OptionalUser = Annotated[Optional[User], Depends(get_optional_current_user)]
