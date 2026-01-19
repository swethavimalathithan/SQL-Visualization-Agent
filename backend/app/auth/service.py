"""
Authentication service for user management.
"""

from datetime import datetime
from typing import Optional

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import TokenPair, get_jwt_handler
from app.auth.models import StoredConnection, User
from app.core.logging import get_logger
from app.core.security import generate_secure_id, get_encryption

logger = get_logger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Service for user authentication and management."""

    def __init__(self, session: AsyncSession):
        self._session = session
        self._jwt = get_jwt_handler()
        self._encryption = get_encryption()

    def _hash_password(self, password: str) -> str:
        """Hash a password using bcrypt."""
        return pwd_context.hash(password)

    def _verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)

    async def register_user(
        self,
        email: str,
        password: str,
        full_name: str,
    ) -> Optional[User]:
        """
        Register a new user.

        Args:
            email: User's email address
            password: Plain text password
            full_name: User's full name

        Returns:
            Created User or None if email already exists
        """
        # Check if email already exists
        existing = await self._session.execute(
            select(User).where(User.email == email)
        )
        if existing.scalar_one_or_none():
            logger.warning(f"Registration failed: email already exists")
            return None

        # Create user
        user = User(
            id=generate_secure_id(prefix="user_"),
            email=email,
            hashed_password=self._hash_password(password),
            full_name=full_name,
        )

        self._session.add(user)
        await self._session.commit()
        await self._session.refresh(user)

        logger.info(f"User registered: {user.id}")
        return user

    async def authenticate_user(
        self,
        email: str,
        password: str,
    ) -> Optional[User]:
        """
        Authenticate a user with email and password.

        Args:
            email: User's email address
            password: Plain text password

        Returns:
            User if authentication succeeds, None otherwise
        """
        result = await self._session.execute(
            select(User).where(User.email == email)
        )
        user = result.scalar_one_or_none()

        if not user:
            logger.warning("Authentication failed: user not found")
            return None

        if not user.is_active:
            logger.warning(f"Authentication failed: user inactive - {user.id}")
            return None

        if not self._verify_password(password, user.hashed_password):
            logger.warning(f"Authentication failed: invalid password - {user.id}")
            return None

        # Update last login
        user.last_login = datetime.utcnow()
        await self._session.commit()

        logger.info(f"User authenticated: {user.id}")
        return user

    async def login(
        self,
        email: str,
        password: str,
    ) -> Optional[TokenPair]:
        """
        Authenticate user and return tokens.

        Args:
            email: User's email address
            password: Plain text password

        Returns:
            TokenPair if successful, None otherwise
        """
        user = await self.authenticate_user(email, password)
        if not user:
            return None

        return self._jwt.create_token_pair(user.id, user.email)

    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Get a user by their ID."""
        result = await self._session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get a user by their email."""
        result = await self._session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    # Connection management methods

    async def create_connection(
        self,
        user_id: str,
        name: str,
        dialect: str,
        host: str,
        port: int,
        database: str,
        username: str,
        password: str,
        ssl_enabled: bool = False,
    ) -> StoredConnection:
        """
        Store a new database connection for a user.

        Args:
            user_id: The user's ID
            name: User-friendly connection name
            dialect: Database dialect (postgresql, mysql, sqlite, etc.)
            host: Database host
            port: Database port
            database: Database name
            username: Database username
            password: Database password (will be encrypted)
            ssl_enabled: Whether to use SSL

        Returns:
            Created StoredConnection
        """
        connection = StoredConnection(
            id=generate_secure_id(prefix="conn_"),
            user_id=user_id,
            name=name,
            dialect=dialect,
            host=host,
            port=port,
            database=database,
            username=username,
            encrypted_password=self._encryption.encrypt(password),
            ssl_enabled=ssl_enabled,
        )

        self._session.add(connection)
        await self._session.commit()
        await self._session.refresh(connection)

        logger.info(f"Connection created: {connection.id} for user {user_id}")
        return connection

    async def get_user_connections(self, user_id: str) -> list[StoredConnection]:
        """Get all connections for a user."""
        result = await self._session.execute(
            select(StoredConnection).where(StoredConnection.user_id == user_id)
        )
        return list(result.scalars().all())

    async def get_connection(
        self,
        connection_id: str,
        user_id: str,
    ) -> Optional[StoredConnection]:
        """Get a specific connection, verifying user ownership."""
        result = await self._session.execute(
            select(StoredConnection).where(
                StoredConnection.id == connection_id,
                StoredConnection.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def delete_connection(
        self,
        connection_id: str,
        user_id: str,
    ) -> bool:
        """Delete a connection, verifying user ownership."""
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return False

        await self._session.delete(connection)
        await self._session.commit()

        logger.info(f"Connection deleted: {connection_id}")
        return True

    async def update_connection_last_used(self, connection_id: str) -> None:
        """Update the last_used_at timestamp for a connection."""
        result = await self._session.execute(
            select(StoredConnection).where(StoredConnection.id == connection_id)
        )
        connection = result.scalar_one_or_none()
        if connection:
            connection.last_used_at = datetime.utcnow()
            await self._session.commit()

    def decrypt_connection_password(self, connection: StoredConnection) -> str:
        """Decrypt a stored connection's password."""
        return self._encryption.decrypt(connection.encrypted_password)
