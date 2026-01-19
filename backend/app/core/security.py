"""
Security utilities for credential encryption and handling.
Uses Fernet symmetric encryption for storing database credentials at rest.
"""

import base64
import hashlib
import secrets
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class CredentialEncryption:
    """Handles encryption/decryption of sensitive credentials."""

    def __init__(self, key: Optional[str] = None):
        """
        Initialize encryption with a key.

        Args:
            key: 32-byte encryption key. If not provided, uses settings.
        """
        settings = get_settings()
        raw_key = key or settings.encryption_key.get_secret_value()

        # Derive a proper Fernet key from the provided key
        # Fernet requires a 32-byte base64-encoded key
        derived_key = hashlib.sha256(raw_key.encode()).digest()
        fernet_key = base64.urlsafe_b64encode(derived_key)

        self._fernet = Fernet(fernet_key)

    def encrypt(self, plaintext: str) -> str:
        """
        Encrypt a plaintext string.

        Args:
            plaintext: The string to encrypt

        Returns:
            Base64-encoded encrypted string
        """
        encrypted = self._fernet.encrypt(plaintext.encode("utf-8"))
        return encrypted.decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        """
        Decrypt an encrypted string.

        Args:
            ciphertext: Base64-encoded encrypted string

        Returns:
            Decrypted plaintext string

        Raises:
            ValueError: If decryption fails (invalid key or corrupted data)
        """
        try:
            decrypted = self._fernet.decrypt(ciphertext.encode("utf-8"))
            return decrypted.decode("utf-8")
        except InvalidToken as e:
            logger.error("Failed to decrypt credential - invalid token or key")
            raise ValueError("Failed to decrypt credential") from e


def generate_secure_id(prefix: str = "", length: int = 16) -> str:
    """
    Generate a cryptographically secure random ID.

    Args:
        prefix: Optional prefix for the ID
        length: Number of random bytes (hex output will be 2x this)

    Returns:
        Secure random ID string
    """
    random_part = secrets.token_hex(length)
    return f"{prefix}{random_part}" if prefix else random_part


def generate_encryption_key() -> str:
    """
    Generate a new 32-byte encryption key.
    Use this to generate a key for .env file.

    Returns:
        Base64-encoded 32-byte key
    """
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("utf-8")


# Singleton instance for the application
_encryption_instance: Optional[CredentialEncryption] = None


def get_encryption() -> CredentialEncryption:
    """Get the singleton encryption instance."""
    global _encryption_instance
    if _encryption_instance is None:
        _encryption_instance = CredentialEncryption()
    return _encryption_instance
