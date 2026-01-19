"""
Query intent classification contract schemas.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.contracts.schema import SchemaDiscoveryOutput


class QueryIntentType(str, Enum):
    """Types of user query intents."""

    DATA_RETRIEVAL = "data_retrieval"  # SELECT queries
    AGGREGATION = "aggregation"  # COUNT, SUM, AVG, GROUP BY
    COMPARISON = "comparison"  # Compare values/periods
    TREND_ANALYSIS = "trend_analysis"  # Time-series analysis
    EXPLORATION = "exploration"  # Schema/data exploration
    TOP_N = "top_n"  # Top/bottom N queries
    SEARCH = "search"  # Search/filter queries
    CLARIFICATION_NEEDED = "clarification"  # Ambiguous query
    UNSUPPORTED = "unsupported"  # Write ops, DDL, etc.


class IdentifiedEntity(BaseModel):
    """Entity extracted from natural language query."""

    text: str  # Original text span
    entity_type: str  # "table", "column", "value", "date", "number", "aggregation"
    resolved_name: Optional[str] = None  # Mapped to actual schema element
    confidence: float = Field(ge=0.0, le=1.0)


class TimeRange(BaseModel):
    """Extracted time range from query."""

    start: Optional[str] = None  # ISO format or relative (e.g., "7 days ago")
    end: Optional[str] = None
    column: Optional[str] = None  # Date column to filter on


class QueryIntentInput(BaseModel):
    """Input for query intent classification agent."""

    user_query: str
    schema_metadata: SchemaDiscoveryOutput
    conversation_history: list[dict[str, str]] = Field(default_factory=list)


class QueryIntentOutput(BaseModel):
    """Output from query intent classification agent."""

    intent_type: QueryIntentType
    confidence: float = Field(ge=0.0, le=1.0)
    entities: list[IdentifiedEntity] = Field(default_factory=list)
    relevant_tables: list[str] = Field(default_factory=list)  # "schema.table" format
    relevant_columns: list[str] = Field(default_factory=list)  # "table.column" format
    aggregations: list[str] = Field(default_factory=list)  # e.g., ["COUNT", "SUM"]
    filters: list[str] = Field(default_factory=list)  # Natural language filter descriptions
    time_range: Optional[TimeRange] = None
    sort_order: Optional[str] = None  # "asc" or "desc"
    limit: Optional[int] = None  # Requested limit
    clarification_prompt: Optional[str] = None  # If intent unclear
    reasoning: str = ""  # Explanation of classification

    def needs_clarification(self) -> bool:
        """Check if clarification is needed from user."""
        return self.intent_type == QueryIntentType.CLARIFICATION_NEEDED

    def is_unsupported(self) -> bool:
        """Check if the query is unsupported."""
        return self.intent_type == QueryIntentType.UNSUPPORTED
