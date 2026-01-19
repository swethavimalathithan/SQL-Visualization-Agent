"""
Result analysis contract schemas.
"""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.contracts.execution import QueryExecutionOutput
from app.contracts.intent import QueryIntentOutput


class InsightType(str, Enum):
    """Types of data insights."""

    SUMMARY = "summary"  # General summary
    TREND = "trend"  # Trend over time
    ANOMALY = "anomaly"  # Outliers or anomalies
    COMPARISON = "comparison"  # Comparison between groups
    DISTRIBUTION = "distribution"  # Data distribution
    CORRELATION = "correlation"  # Correlation between variables
    TOP_PERFORMERS = "top_performers"  # Top N items
    AGGREGATION = "aggregation"  # Aggregate statistics


class DataInsight(BaseModel):
    """A single insight extracted from the data."""

    insight_type: InsightType
    title: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_data: Optional[dict[str, Any]] = None
    importance: int = Field(default=1, ge=1, le=5)  # 1=low, 5=critical


class DataQualityNote(BaseModel):
    """Note about data quality issues."""

    issue: str
    column: Optional[str] = None
    severity: str = "info"  # "info", "warning", "error"
    affected_rows: Optional[int] = None


class ResultAnalysisInput(BaseModel):
    """Input for result analysis agent."""

    user_query: str
    sql_query: str
    query_results: QueryExecutionOutput
    intent: QueryIntentOutput
    conversation_history: list[dict[str, str]] = Field(default_factory=list)


class ResultAnalysisOutput(BaseModel):
    """Output from result analysis agent."""

    summary: str  # Plain English summary of results
    insights: list[DataInsight] = Field(default_factory=list)
    key_metrics: dict[str, Any] = Field(default_factory=dict)  # Extracted key numbers
    follow_up_suggestions: list[str] = Field(default_factory=list)  # Suggested next questions
    data_quality_notes: list[DataQualityNote] = Field(default_factory=list)
    answer_to_question: str = ""  # Direct answer to the user's question
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    def get_top_insights(self, n: int = 3) -> list[DataInsight]:
        """Get the top N most important insights."""
        sorted_insights = sorted(self.insights, key=lambda x: x.importance, reverse=True)
        return sorted_insights[:n]

    def has_quality_issues(self) -> bool:
        """Check if there are any data quality issues."""
        return len(self.data_quality_notes) > 0
