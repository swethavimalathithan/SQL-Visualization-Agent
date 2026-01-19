"""
Database connection contract schemas.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, SecretStr


class DatabaseDialect(str, Enum):
    """Supported database dialects."""

    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    MSSQL = "mssql"


class ConnectionCreateRequest(BaseModel):
    """Request to create a new database connection."""

    name: str = Field(min_length=1, max_length=100, description="User-friendly name")
    dialect: DatabaseDialect
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(ge=1, le=65535)
    database: str = Field(min_length=1, max_length=255)
    username: str = Field(min_length=1, max_length=255)
    password: SecretStr
    ssl_enabled: bool = False
    connection_timeout: int = Field(default=30, ge=5, le=120)


class ConnectionResponse(BaseModel):
    """Response containing connection information (no password)."""

    id: str
    name: str
    dialect: DatabaseDialect
    host: str
    port: int
    database: str
    username: str
    ssl_enabled: bool
    created_at: datetime
    last_used_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ConnectionTestRequest(BaseModel):
    """Request to test a database connection."""

    dialect: DatabaseDialect
    host: str
    port: int
    database: str
    username: str
    password: SecretStr
    ssl_enabled: bool = False
    timeout: int = Field(default=10, ge=5, le=60)


class ConnectionTestResponse(BaseModel):
    """Response from connection test."""

    success: bool
    server_version: Optional[str] = None
    error: Optional[str] = None


class ConnectionResult(BaseModel):
    """Result of establishing a connection."""

    connection_id: str
    dialect: DatabaseDialect
    database_name: str
    is_connected: bool
    server_version: Optional[str] = None
