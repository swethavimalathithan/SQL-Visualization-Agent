"""
SQL generation contract schemas.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.contracts.intent import QueryIntentOutput
from app.contracts.schema import SchemaDiscoveryOutput


class SQLComplexity(str, Enum):
    """Complexity level of generated SQL."""

    SIMPLE = "simple"  # Single table, no joins
    MODERATE = "moderate"  # 1-2 joins, basic aggregation
    COMPLEX = "complex"  # Multiple joins, subqueries, CTEs


class SQLGenerationInput(BaseModel):
    """Input for SQL generation agent."""

    user_query: str
    intent: QueryIntentOutput
    schema_metadata: SchemaDiscoveryOutput
    dialect: str  # postgresql, mysql, sqlite, mssql
    max_rows: int = Field(default=1000, ge=1, le=10000)
    timeout_seconds: int = Field(default=30, ge=5, le=120)
    conversation_history: list[dict[str, str]] = Field(default_factory=list)


class SQLGenerationOutput(BaseModel):
    """Output from SQL generation agent."""

    sql_query: str
    dialect: str
    complexity: SQLComplexity
    tables_used: list[str] = Field(default_factory=list)  # "schema.table" format
    columns_selected: list[str] = Field(default_factory=list)
    has_aggregation: bool = False
    has_joins: bool = False
    has_subquery: bool = False
    has_cte: bool = False
    applied_limit: int
    explanation: str  # Natural language explanation of query
    alternatives: list[str] = Field(default_factory=list)  # Alternative SQL interpretations
    warnings: list[str] = Field(default_factory=list)  # Any warnings about the query

    def get_formatted_sql(self) -> str:
        """Return the SQL query formatted for display."""
        # Basic formatting - in production, use sqlparse or similar
        return self.sql_query.strip()
