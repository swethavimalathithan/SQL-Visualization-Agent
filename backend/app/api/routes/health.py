"""
Health check endpoints.
"""

from fastapi import APIRouter

from app.core.database import get_app_database, get_pool_manager
from app.core.session import get_session_manager

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """Basic health check."""
    return {"status": "healthy"}


@router.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with component status."""
    pool_manager = get_pool_manager()
    session_manager = get_session_manager()

    return {
        "status": "healthy",
        "components": {
            "connection_pools": pool_manager.get_pool_stats(),
            "sessions": session_manager.get_stats(),
        },
    }
