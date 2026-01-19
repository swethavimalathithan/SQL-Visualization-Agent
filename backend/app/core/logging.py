"""
Structured logging configuration with credential safety.
Ensures no sensitive data (passwords, tokens, API keys) is logged.
"""

import logging
import re
import sys
from typing import Any

from app.config import get_settings


# Patterns to redact from logs
SENSITIVE_PATTERNS = [
    (re.compile(r'(password["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(api[_-]?key["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(secret["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(token["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(bearer\s+)[^\s]+', re.IGNORECASE), r'\1[REDACTED]'),
    (re.compile(r'(authorization["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.IGNORECASE), r'\1[REDACTED]'),
    # Connection string passwords
    (re.compile(r'(://[^:]+:)[^@]+(@)'), r'\1[REDACTED]\2'),
]


class SafeFormatter(logging.Formatter):
    """Formatter that redacts sensitive information from log messages."""

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        return self._redact_sensitive(message)

    def _redact_sensitive(self, text: str) -> str:
        """Redact sensitive patterns from text."""
        for pattern, replacement in SENSITIVE_PATTERNS:
            text = pattern.sub(replacement, text)
        return text


class SafeLogger:
    """Logger wrapper that ensures credential safety."""

    def __init__(self, name: str):
        self._logger = logging.getLogger(name)

    def _safe_format(self, msg: str, *args: Any, **kwargs: Any) -> str:
        """Format message and redact any sensitive data."""
        try:
            formatted = msg % args if args else msg
        except (TypeError, ValueError):
            formatted = f"{msg} {args}"

        for pattern, replacement in SENSITIVE_PATTERNS:
            formatted = pattern.sub(replacement, formatted)
        return formatted

    def debug(self, msg: str, *args: Any, **kwargs: Any) -> None:
        self._logger.debug(self._safe_format(msg, *args), **kwargs)

    def info(self, msg: str, *args: Any, **kwargs: Any) -> None:
        self._logger.info(self._safe_format(msg, *args), **kwargs)

    def warning(self, msg: str, *args: Any, **kwargs: Any) -> None:
        self._logger.warning(self._safe_format(msg, *args), **kwargs)

    def error(self, msg: str, *args: Any, **kwargs: Any) -> None:
        self._logger.error(self._safe_format(msg, *args), **kwargs)

    def exception(self, msg: str, *args: Any, **kwargs: Any) -> None:
        self._logger.exception(self._safe_format(msg, *args), **kwargs)

    def critical(self, msg: str, *args: Any, **kwargs: Any) -> None:
        self._logger.critical(self._safe_format(msg, *args), **kwargs)


def setup_logging() -> None:
    """Configure application logging."""
    settings = get_settings()

    # Create formatter
    formatter = SafeFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.log_level.upper()))

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # Reduce noise from third-party libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def get_logger(name: str) -> SafeLogger:
    """Get a safe logger instance for a module."""
    return SafeLogger(name)
