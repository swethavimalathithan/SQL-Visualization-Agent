"""
Result Analyzer Agent - Analyzes query results and generates insights.
"""

from typing import Any, Type

from pydantic import BaseModel, Field

from app.agents.base import LLMAgent
from app.contracts.analysis import (
    DataInsight,
    DataQualityNote,
    InsightType,
    ResultAnalysisInput,
    ResultAnalysisOutput,
)
from app.llm.gemini import GeminiClient
from app.llm.prompts import ANALYSIS_PROMPT, ANALYSIS_SYSTEM_INSTRUCTION


class AnalysisLLMResponse(BaseModel):
    """LLM response format for result analysis."""

    answer_to_question: str = Field(description="Direct answer to the user's question")
    summary: str = Field(description="Summary of the results")
    insights: list[dict] = Field(default_factory=list)
    key_metrics: dict[str, Any] = Field(default_factory=dict)
    follow_up_suggestions: list[str] = Field(default_factory=list)
    data_quality_issues: list[dict] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class ResultAnalyzerAgent(LLMAgent[ResultAnalysisInput, ResultAnalysisOutput]):
    """
    Agent responsible for analyzing query results.

    Provides:
    - Direct answer to user's question
    - Summary of results
    - Key insights and patterns
    - Data quality observations
    - Follow-up question suggestions
    """

    def __init__(self, llm_client: GeminiClient):
        super().__init__("result_analyzer", llm_client)

    @property
    def input_schema(self) -> Type[ResultAnalysisInput]:
        return ResultAnalysisInput

    @property
    def output_schema(self) -> Type[ResultAnalysisOutput]:
        return ResultAnalysisOutput

    async def _execute(self, input_data: ResultAnalysisInput) -> ResultAnalysisOutput:
        """Analyze query results."""

        # Handle empty results
        if input_data.query_results.is_empty():
            return ResultAnalysisOutput(
                summary="The query returned no results.",
                answer_to_question="No data found matching your query.",
                insights=[],
                key_metrics={"row_count": 0},
                follow_up_suggestions=[
                    "Try broadening your search criteria",
                    "Check if the data exists for the specified time period",
                    "Verify the filter conditions are correct",
                ],
            )

        # Prepare data sample for LLM
        data_sample = self._format_data_sample(input_data.query_results.rows[:10])
        columns = ", ".join(input_data.query_results.get_column_names())

        prompt = ANALYSIS_PROMPT.format(
            user_query=input_data.user_query,
            sql_query=input_data.sql_query,
            row_count=input_data.query_results.row_count,
            columns=columns,
            data_sample=data_sample,
        )

        response = await self._generate_structured(
            prompt=prompt,
            response_model=AnalysisLLMResponse,
            system_instruction=ANALYSIS_SYSTEM_INSTRUCTION,
            temperature=0.3,
        )

        # Convert response
        return self._convert_response(response, input_data)

    def _format_data_sample(self, rows: list[dict]) -> str:
        """Format data rows for LLM context."""
        if not rows:
            return "No data"

        lines = []
        for i, row in enumerate(rows[:10], 1):
            row_str = ", ".join(f"{k}: {self._format_value(v)}" for k, v in row.items())
            lines.append(f"Row {i}: {row_str}")

        return "\n".join(lines)

    def _format_value(self, value: Any) -> str:
        """Format a value for display."""
        if value is None:
            return "NULL"
        if isinstance(value, str):
            return f'"{value[:50]}"' if len(str(value)) > 50 else f'"{value}"'
        return str(value)

    def _convert_response(
        self, response: AnalysisLLMResponse, input_data: ResultAnalysisInput
    ) -> ResultAnalysisOutput:
        """Convert LLM response to output format."""

        # Convert insights
        insights = []
        insight_type_map = {
            "summary": InsightType.SUMMARY,
            "trend": InsightType.TREND,
            "anomaly": InsightType.ANOMALY,
            "comparison": InsightType.COMPARISON,
            "distribution": InsightType.DISTRIBUTION,
            "correlation": InsightType.CORRELATION,
            "top_performers": InsightType.TOP_PERFORMERS,
            "aggregation": InsightType.AGGREGATION,
        }

        for insight_dict in response.insights:
            insight_type = insight_type_map.get(
                insight_dict.get("insight_type", "summary").lower(),
                InsightType.SUMMARY,
            )
            insights.append(DataInsight(
                insight_type=insight_type,
                title=insight_dict.get("title", "Insight"),
                description=insight_dict.get("description", ""),
                confidence=insight_dict.get("confidence", 0.8),
                supporting_data=insight_dict.get("supporting_data"),
                importance=insight_dict.get("importance", 3),
            ))

        # Convert data quality issues
        quality_notes = []
        for issue in response.data_quality_issues:
            quality_notes.append(DataQualityNote(
                issue=issue.get("issue", "Unknown issue"),
                column=issue.get("column"),
                severity=issue.get("severity", "info"),
                affected_rows=issue.get("affected_rows"),
            ))

        # Add basic metrics
        key_metrics = response.key_metrics.copy()
        key_metrics["row_count"] = input_data.query_results.row_count
        if input_data.query_results.was_truncated:
            key_metrics["total_available"] = input_data.query_results.total_rows_available

        return ResultAnalysisOutput(
            summary=response.summary,
            answer_to_question=response.answer_to_question,
            insights=insights,
            key_metrics=key_metrics,
            follow_up_suggestions=response.follow_up_suggestions,
            data_quality_notes=quality_notes,
            confidence=response.confidence,
        )
