"""
FastAPI dependencies for the API layer.
"""

from app.auth.dependencies import (
    CurrentUser,
    CurrentSuperuser,
    OptionalUser,
    get_auth_service,
    get_current_token,
    get_current_user,
)

__all__ = [
    "CurrentUser",
    "CurrentSuperuser",
    "OptionalUser",
    "get_auth_service",
    "get_current_token",
    "get_current_user",
]
