"""
Query execution contract schemas.
"""

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.contracts.safety import SafetyCheckOutput


class ColumnInfo(BaseModel):
    """Information about a result column."""

    name: str
    data_type: str  # Python type name or DB type
    is_numeric: bool = False
    is_temporal: bool = False


class QueryExecutionInput(BaseModel):
    """Input for query execution agent."""

    connection_id: str
    sql_query: str
    safety_approval: SafetyCheckOutput  # Must have APPROVED/MODIFIED verdict
    timeout_seconds: int = Field(default=30, ge=5, le=120)
    max_rows: int = Field(default=10000, ge=1, le=100000)


class QueryExecutionOutput(BaseModel):
    """Output from query execution agent."""

    columns: list[ColumnInfo] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    total_rows_available: Optional[int] = None  # If truncated, total count
    execution_time_ms: float = 0.0
    was_truncated: bool = False
    query_plan: Optional[str] = None  # EXPLAIN output if available
    warnings: list[str] = Field(default_factory=list)

    def is_empty(self) -> bool:
        """Check if the result set is empty."""
        return self.row_count == 0

    def get_column_names(self) -> list[str]:
        """Get list of column names."""
        return [col.name for col in self.columns]

    def get_numeric_columns(self) -> list[str]:
        """Get names of numeric columns."""
        return [col.name for col in self.columns if col.is_numeric]

    def get_temporal_columns(self) -> list[str]:
        """Get names of date/time columns."""
        return [col.name for col in self.columns if col.is_temporal]

    def to_records(self) -> list[dict[str, Any]]:
        """Return rows as a list of dictionaries."""
        return self.rows
