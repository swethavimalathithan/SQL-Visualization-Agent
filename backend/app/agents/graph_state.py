"""
LangGraph state schema for the SQL chat pipeline.
Defines the shared state that flows through all nodes in the graph.
"""

from typing import Annotated, Any, Optional
from typing_extensions import TypedDict

from langgraph.graph.message import add_messages

from app.contracts.analysis import ResultAnalysisOutput
from app.contracts.common import AgentError, AgentStatus
from app.contracts.execution import QueryExecutionOutput
from app.contracts.intent import QueryIntentOutput
from app.contracts.orchestrator import PipelineStage, StageExecution
from app.contracts.safety import SafetyCheckOutput
from app.contracts.schema import SchemaDiscoveryOutput
from app.contracts.sql import SQLGenerationOutput
from app.contracts.visualization import VisualizationOutput


class PipelineState(TypedDict, total=False):
    """
    Shared state for the LangGraph pipeline.

    This state flows through all nodes and accumulates results
    from each stage of processing.
    """

    # Input data
    session_id: str
    connection_id: str
    user_message: str
    conversation_history: list[dict[str, str]]

    # Database context
    dialect: str
    schema_cache: Optional[dict[str, Any]]

    # Stage outputs (accumulated as pipeline progresses)
    schema: Optional[SchemaDiscoveryOutput]
    intent: Optional[QueryIntentOutput]
    sql_output: Optional[SQLGenerationOutput]
    safety_output: Optional[SafetyCheckOutput]
    query_results: Optional[QueryExecutionOutput]
    analysis: Optional[ResultAnalysisOutput]
    visualization: Optional[VisualizationOutput]

    # Pipeline tracking
    current_stage: PipelineStage
    pipeline_trace: Annotated[list[StageExecution], lambda x, y: x + y]  # Accumulates
    start_time: float

    # Control flow
    should_continue: bool
    early_exit_reason: Optional[str]
    early_exit_response: Optional[str]

    # Error handling
    error: Optional[AgentError]

    # Final output
    response_text: Optional[str]
    suggestions: list[str]


def create_initial_state(
    session_id: str,
    connection_id: str,
    user_message: str,
    conversation_history: list[dict[str, str]],
    dialect: str,
    schema_cache: Optional[dict[str, Any]] = None,
    start_time: float = 0.0,
) -> PipelineState:
    """Create the initial state for the pipeline."""
    return PipelineState(
        session_id=session_id,
        connection_id=connection_id,
        user_message=user_message,
        conversation_history=conversation_history,
        dialect=dialect,
        schema_cache=schema_cache,
        schema=None,
        intent=None,
        sql_output=None,
        safety_output=None,
        query_results=None,
        analysis=None,
        visualization=None,
        current_stage=PipelineStage.RECEIVED,
        pipeline_trace=[],
        start_time=start_time,
        should_continue=True,
        early_exit_reason=None,
        early_exit_response=None,
        error=None,
        response_text=None,
        suggestions=[],
    )
