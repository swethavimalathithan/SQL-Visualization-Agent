"""
Pytest fixtures for testing.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.contracts.schema import (
    ColumnMetadata,
    SchemaDiscoveryOutput,
    TableMetadata,
)


@pytest.fixture
def mock_schema():
    """Sample schema for testing."""
    return SchemaDiscoveryOutput(
        tables=[
            TableMetadata(
                schema_name="public",
                table_name="users",
                columns=[
                    ColumnMetadata(
                        name="id",
                        data_type="integer",
                        is_nullable=False,
                        is_primary_key=True,
                        is_foreign_key=False,
                    ),
                    ColumnMetadata(
                        name="email",
                        data_type="varchar",
                        is_nullable=False,
                        is_primary_key=False,
                        is_foreign_key=False,
                    ),
                    ColumnMetadata(
                        name="created_at",
                        data_type="timestamp",
                        is_nullable=False,
                        is_primary_key=False,
                        is_foreign_key=False,
                    ),
                ],
                row_count_estimate=1000,
            ),
            TableMetadata(
                schema_name="public",
                table_name="orders",
                columns=[
                    ColumnMetadata(
                        name="id",
                        data_type="integer",
                        is_nullable=False,
                        is_primary_key=True,
                        is_foreign_key=False,
                    ),
                    ColumnMetadata(
                        name="user_id",
                        data_type="integer",
                        is_nullable=False,
                        is_primary_key=False,
                        is_foreign_key=True,
                        references="public.users.id",
                    ),
                    ColumnMetadata(
                        name="total",
                        data_type="decimal",
                        is_nullable=False,
                        is_primary_key=False,
                        is_foreign_key=False,
                    ),
                    ColumnMetadata(
                        name="created_at",
                        data_type="timestamp",
                        is_nullable=False,
                        is_primary_key=False,
                        is_foreign_key=False,
                    ),
                ],
                row_count_estimate=5000,
            ),
        ],
        relationships=[],
        dialect="postgresql",
        total_tables=2,
        total_columns=7,
        schemas_discovered=["public"],
    )


@pytest.fixture
def mock_llm_client():
    """Mock LLM client for testing."""
    client = MagicMock()
    client.generate = AsyncMock(return_value="Generated text")
    client.generate_structured = AsyncMock()
    return client
