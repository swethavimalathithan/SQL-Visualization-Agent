"""
FastAPI application entry point.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware import RequestLoggingMiddleware
from app.api.routes import auth, chat, connections, health
from app.auth.models import Base
from app.config import get_settings
from app.core.database import get_app_database, get_pool_manager
from app.core.logging import get_logger, setup_logging
from app.core.session import get_session_manager

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    setup_logging()
    logger.info("Starting EduBuddy API...")

    # Initialize app database
    app_db = get_app_database()
    await app_db.init()

    # Create tables
    async with app_db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Start session cleanup task
    session_manager = get_session_manager()
    await session_manager.start_cleanup_task()

    logger.info("EduBuddy API started successfully")

    yield

    # Shutdown
    logger.info("Shutting down EduBuddy API...")

    # Stop session cleanup
    await session_manager.stop_cleanup_task()

    # Close connection pools
    pool_manager = get_pool_manager()
    await pool_manager.close_all()

    # Close app database
    await app_db.close()

    logger.info("EduBuddy API shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="EduBuddy API",
        description="Multi-agent SQL chat system",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request logging middleware
    app.add_middleware(RequestLoggingMiddleware)

    # Include routers
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(connections.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
    )
