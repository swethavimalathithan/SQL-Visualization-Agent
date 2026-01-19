"""
Async database connection pool manager.
Manages connection pools for both the application database and user-connected databases.
"""

import asyncio
from typing import Any, Dict, Optional
from urllib.parse import quote_plus

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool, QueuePool

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


# Dialect to async driver mapping
DIALECT_DRIVERS = {
    "postgresql": "postgresql+asyncpg",
    "mysql": "mysql+aiomysql",
    "sqlite": "sqlite+aiosqlite",
    "mssql": "mssql+aioodbc",
}


class ConnectionPoolManager:
    """
    Manages async connection pools for user-connected databases.
    Each user connection gets its own pool, identified by connection_id.
    """

    def __init__(
        self,
        pool_size: int = 5,
        max_overflow: int = 10,
        pool_timeout: int = 30,
        pool_recycle: int = 3600,
    ):
        self._pools: Dict[str, AsyncEngine] = {}
        self._lock = asyncio.Lock()
        self._pool_size = pool_size
        self._max_overflow = max_overflow
        self._pool_timeout = pool_timeout
        self._pool_recycle = pool_recycle

    def build_connection_url(
        self,
        dialect: str,
        host: str,
        port: int,
        database: str,
        username: str,
        password: str,
        ssl_enabled: bool = False,
    ) -> str:
        """
        Build an async SQLAlchemy connection URL.

        Args:
            dialect: Database dialect (postgresql, mysql, sqlite, mssql)
            host: Database host
            port: Database port
            database: Database name
            username: Database username
            password: Database password (will be URL-encoded)
            ssl_enabled: Whether to use SSL

        Returns:
            Async SQLAlchemy connection URL
        """
        driver = DIALECT_DRIVERS.get(dialect)
        if not driver:
            raise ValueError(f"Unsupported dialect: {dialect}")

        # URL-encode password to handle special characters
        encoded_password = quote_plus(password)

        if dialect == "sqlite":
            return f"{driver}:///{database}"

        url = f"{driver}://{username}:{encoded_password}@{host}:{port}/{database}"

        # Add SSL parameters if needed
        if ssl_enabled:
            if dialect == "postgresql":
                url += "?sslmode=require"
            elif dialect == "mysql":
                url += "?ssl=true"

        return url

    async def get_engine(
        self,
        connection_id: str,
        connection_url: str,
        pool_size: Optional[int] = None,
        max_overflow: Optional[int] = None,
    ) -> AsyncEngine:
        """
        Get or create an async engine with connection pooling.

        Args:
            connection_id: Unique identifier for this connection
            connection_url: SQLAlchemy async connection URL
            pool_size: Override default pool size
            max_overflow: Override default max overflow

        Returns:
            AsyncEngine instance
        """
        async with self._lock:
            if connection_id not in self._pools:
                logger.info(f"Creating new connection pool for connection: {connection_id}")

                # Use NullPool for SQLite (doesn't support pooling)
                is_sqlite = "sqlite" in connection_url

                engine = create_async_engine(
                    connection_url,
                    poolclass=NullPool if is_sqlite else QueuePool,
                    pool_size=pool_size or self._pool_size if not is_sqlite else None,
                    max_overflow=max_overflow or self._max_overflow if not is_sqlite else None,
                    pool_timeout=self._pool_timeout if not is_sqlite else None,
                    pool_recycle=self._pool_recycle if not is_sqlite else None,
                    pool_pre_ping=True,  # Verify connections before use
                    echo=False,  # Set to True for SQL debugging
                )
                self._pools[connection_id] = engine

            return self._pools[connection_id]

    async def test_connection(
        self,
        connection_url: str,
        timeout: int = 10,
    ) -> Dict[str, Any]:
        """
        Test a database connection without creating a persistent pool.

        Args:
            connection_url: SQLAlchemy async connection URL
            timeout: Connection timeout in seconds

        Returns:
            Dict with connection status and server info
        """
        is_sqlite = "sqlite" in connection_url

        engine = create_async_engine(
            connection_url,
            poolclass=NullPool,
            connect_args={"timeout": timeout} if is_sqlite else {},
        )

        try:
            async with engine.connect() as conn:
                # Get server version
                if "postgresql" in connection_url:
                    result = await conn.execute(text("SELECT version()"))
                    version = result.scalar()
                elif "mysql" in connection_url:
                    result = await conn.execute(text("SELECT VERSION()"))
                    version = result.scalar()
                elif "sqlite" in connection_url:
                    result = await conn.execute(text("SELECT sqlite_version()"))
                    version = f"SQLite {result.scalar()}"
                else:
                    version = "Unknown"

                return {
                    "success": True,
                    "server_version": version,
                    "error": None,
                }
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return {
                "success": False,
                "server_version": None,
                "error": str(e),
            }
        finally:
            await engine.dispose()

    async def close_pool(self, connection_id: str) -> None:
        """Close and remove a specific connection pool."""
        async with self._lock:
            if connection_id in self._pools:
                logger.info(f"Closing connection pool: {connection_id}")
                await self._pools[connection_id].dispose()
                del self._pools[connection_id]

    async def close_all(self) -> None:
        """Close all connection pools (for app shutdown)."""
        async with self._lock:
            logger.info(f"Closing all connection pools ({len(self._pools)} pools)")
            for connection_id, engine in self._pools.items():
                await engine.dispose()
            self._pools.clear()

    def get_pool_stats(self) -> Dict[str, Any]:
        """Get statistics about active connection pools."""
        return {
            "active_pools": len(self._pools),
            "pool_ids": list(self._pools.keys()),
        }


# Application database (for user storage, etc.)
class AppDatabase:
    """Manages the application's own database connection."""

    def __init__(self):
        self._engine: Optional[AsyncEngine] = None
        self._session_factory: Optional[async_sessionmaker[AsyncSession]] = None

    async def init(self) -> None:
        """Initialize the application database connection."""
        settings = get_settings()
        logger.info("Initializing application database")

        self._engine = create_async_engine(
            settings.database_url,
            poolclass=NullPool if "sqlite" in settings.database_url else QueuePool,
            echo=settings.debug,
        )

        self._session_factory = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    async def close(self) -> None:
        """Close the application database connection."""
        if self._engine:
            logger.info("Closing application database")
            await self._engine.dispose()

    @property
    def engine(self) -> AsyncEngine:
        if not self._engine:
            raise RuntimeError("Database not initialized. Call init() first.")
        return self._engine

    def get_session(self) -> AsyncSession:
        """Get a new database session."""
        if not self._session_factory:
            raise RuntimeError("Database not initialized. Call init() first.")
        return self._session_factory()


# Singleton instances
_pool_manager: Optional[ConnectionPoolManager] = None
_app_database: Optional[AppDatabase] = None


def get_pool_manager() -> ConnectionPoolManager:
    """Get the singleton connection pool manager."""
    global _pool_manager
    if _pool_manager is None:
        _pool_manager = ConnectionPoolManager()
    return _pool_manager


def get_app_database() -> AppDatabase:
    """Get the singleton application database."""
    global _app_database
    if _app_database is None:
        _app_database = AppDatabase()
    return _app_database
