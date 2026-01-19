"""
JWT token handling for authentication.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from jose import JWTError, jwt
from pydantic import BaseModel

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class TokenData(BaseModel):
    """Data extracted from a JWT token."""

    user_id: str
    email: str
    token_type: str  # "access" or "refresh"
    exp: datetime


class TokenPair(BaseModel):
    """Access and refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until access token expires


class JWTHandler:
    """Handles JWT token creation and validation."""

    def __init__(self):
        settings = get_settings()
        self._secret_key = settings.jwt_secret_key.get_secret_value()
        self._algorithm = settings.jwt_algorithm
        self._access_token_expire_minutes = settings.access_token_expire_minutes
        self._refresh_token_expire_days = settings.refresh_token_expire_days

    def create_access_token(
        self,
        user_id: str,
        email: str,
        additional_claims: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create an access token.

        Args:
            user_id: The user's ID
            email: The user's email
            additional_claims: Optional additional JWT claims

        Returns:
            Encoded JWT access token
        """
        expire = datetime.utcnow() + timedelta(minutes=self._access_token_expire_minutes)

        payload = {
            "sub": user_id,
            "email": email,
            "type": "access",
            "exp": expire,
            "iat": datetime.utcnow(),
        }

        if additional_claims:
            payload.update(additional_claims)

        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def create_refresh_token(
        self,
        user_id: str,
        email: str,
    ) -> str:
        """
        Create a refresh token.

        Args:
            user_id: The user's ID
            email: The user's email

        Returns:
            Encoded JWT refresh token
        """
        expire = datetime.utcnow() + timedelta(days=self._refresh_token_expire_days)

        payload = {
            "sub": user_id,
            "email": email,
            "type": "refresh",
            "exp": expire,
            "iat": datetime.utcnow(),
        }

        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def create_token_pair(
        self,
        user_id: str,
        email: str,
    ) -> TokenPair:
        """
        Create both access and refresh tokens.

        Args:
            user_id: The user's ID
            email: The user's email

        Returns:
            TokenPair with both tokens
        """
        access_token = self.create_access_token(user_id, email)
        refresh_token = self.create_refresh_token(user_id, email)

        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._access_token_expire_minutes * 60,
        )

    def verify_token(self, token: str, expected_type: str = "access") -> Optional[TokenData]:
        """
        Verify and decode a JWT token.

        Args:
            token: The JWT token to verify
            expected_type: Expected token type ("access" or "refresh")

        Returns:
            TokenData if valid, None if invalid
        """
        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
            )

            user_id = payload.get("sub")
            email = payload.get("email")
            token_type = payload.get("type")
            exp = payload.get("exp")

            if not all([user_id, email, token_type, exp]):
                logger.warning("Token missing required claims")
                return None

            if token_type != expected_type:
                logger.warning(f"Token type mismatch: expected {expected_type}, got {token_type}")
                return None

            return TokenData(
                user_id=user_id,
                email=email,
                token_type=token_type,
                exp=datetime.fromtimestamp(exp),
            )

        except JWTError as e:
            logger.warning(f"JWT verification failed: {e}")
            return None

    def refresh_access_token(self, refresh_token: str) -> Optional[TokenPair]:
        """
        Create a new token pair using a refresh token.

        Args:
            refresh_token: Valid refresh token

        Returns:
            New TokenPair if refresh token is valid, None otherwise
        """
        token_data = self.verify_token(refresh_token, expected_type="refresh")
        if not token_data:
            return None

        return self.create_token_pair(token_data.user_id, token_data.email)


# Singleton instance
_jwt_handler: Optional[JWTHandler] = None


def get_jwt_handler() -> JWTHandler:
    """Get the singleton JWT handler."""
    global _jwt_handler
    if _jwt_handler is None:
        _jwt_handler = JWTHandler()
    return _jwt_handler
