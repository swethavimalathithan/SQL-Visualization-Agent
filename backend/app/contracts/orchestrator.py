"""
Orchestrator contract schemas.
"""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.contracts.analysis import ResultAnalysisOutput
from app.contracts.common import AgentError, AgentStatus
from app.contracts.execution import QueryExecutionOutput
from app.contracts.visualization import VisualizationOutput


class PipelineStage(str, Enum):
    """Stages in the query processing pipeline."""

    RECEIVED = "received"
    SCHEMA_DISCOVERY = "schema_discovery"
    INTENT_CLASSIFICATION = "intent_classification"
    SQL_GENERATION = "sql_generation"
    SAFETY_CHECK = "safety_check"
    QUERY_EXECUTION = "query_execution"
    RESULT_ANALYSIS = "result_analysis"
    VISUALIZATION = "visualization"
    COMPLETED = "completed"
    FAILED = "failed"


class StageExecution(BaseModel):
    """Record of a single stage execution."""

    stage: PipelineStage
    status: AgentStatus
    execution_time_ms: float
    output_summary: Optional[str] = None
    error: Optional[AgentError] = None


class ChatRequest(BaseModel):
    """Request to send a chat message."""

    message: str = Field(min_length=1, max_length=4000)
    session_id: Optional[str] = None  # If None, creates new session
    connection_id: str


class OrchestratorInput(BaseModel):
    """Input for orchestrator agent."""

    session_id: str
    connection_id: str
    user_message: str
    conversation_history: list[dict[str, str]] = Field(default_factory=list)


class OrchestratorOutput(BaseModel):
    """Output from orchestrator agent."""

    session_id: str
    response_text: str  # Natural language response
    sql_query: Optional[str] = None
    query_results: Optional[QueryExecutionOutput] = None
    analysis: Optional[ResultAnalysisOutput] = None
    visualization: Optional[VisualizationOutput] = None
    pipeline_trace: list[StageExecution] = Field(default_factory=list)
    total_execution_time_ms: float
    stage_reached: PipelineStage
    error: Optional[AgentError] = None
    suggestions: list[str] = Field(default_factory=list)  # Follow-up question suggestions

    def was_successful(self) -> bool:
        """Check if the pipeline completed successfully."""
        return self.stage_reached == PipelineStage.COMPLETED

    def get_failed_stage(self) -> Optional[StageExecution]:
        """Get the stage that failed, if any."""
        for stage in self.pipeline_trace:
            if stage.status == AgentStatus.FAILURE:
                return stage
        return None


class ChatResponse(BaseModel):
    """Response from chat endpoint."""

    session_id: str
    message: str
    sql_query: Optional[str] = None
    results: Optional[dict[str, Any]] = None  # Simplified results for frontend
    visualization: Optional[dict[str, Any]] = None  # Vega-Lite spec
    suggestions: list[str] = Field(default_factory=list)
    execution_time_ms: float
    error: Optional[str] = None

    @classmethod
    def from_orchestrator_output(cls, output: OrchestratorOutput) -> "ChatResponse":
        """Create a ChatResponse from OrchestratorOutput."""
        results = None
        if output.query_results:
            results = {
                "columns": [c.name for c in output.query_results.columns],
                "rows": output.query_results.rows,
                "row_count": output.query_results.row_count,
                "was_truncated": output.query_results.was_truncated,
            }

        visualization = None
        if output.visualization and output.visualization.has_visualization():
            visualization = output.visualization.vega_lite_spec

        return cls(
            session_id=output.session_id,
            message=output.response_text,
            sql_query=output.sql_query,
            results=results,
            visualization=visualization,
            suggestions=output.suggestions,
            execution_time_ms=output.total_execution_time_ms,
            error=output.error.message if output.error else None,
        )
