"""
Orchestrator Agent - Controls the deterministic pipeline execution using LangGraph.
"""

import time
from typing import Type

from app.agents.base import BaseAgent
from app.agents.graph_builder import compile_sql_chat_graph
from app.agents.graph_state import PipelineState, create_initial_state
from app.contracts.common import AgentError
from app.contracts.orchestrator import (
    OrchestratorInput,
    OrchestratorOutput,
    PipelineStage,
)
from app.core.database import get_pool_manager
from app.core.logging import get_logger
from app.core.session import get_session_manager
from app.llm.gemini import GeminiClient

logger = get_logger(__name__)


class OrchestratorAgent(BaseAgent[OrchestratorInput, OrchestratorOutput]):
    """
    Main orchestrator agent that controls the deterministic pipeline using LangGraph.

    Pipeline stages (as LangGraph nodes):
    1. Schema Discovery (cached per session)
    2. Intent Classification
    3. SQL Generation
    4. Safety Check (HARD GATE)
    5. Query Execution
    6. Result Analysis
    7. Visualization

    The orchestrator:
    - Owns conversation state
    - Uses LangGraph for deterministic workflow execution
    - Routes tasks through conditional edges
    - Handles errors via error_handler node
    - Logs all decisions via pipeline trace
    """

    def __init__(self, llm_client: GeminiClient):
        super().__init__("orchestrator")
        self.llm = llm_client

        # Compile the LangGraph workflow
        self._workflow = compile_sql_chat_graph(llm_client)

        self._session_manager = get_session_manager()
        self._pool_manager = get_pool_manager()

    @property
    def input_schema(self) -> Type[OrchestratorInput]:
        return OrchestratorInput

    @property
    def output_schema(self) -> Type[OrchestratorOutput]:
        return OrchestratorOutput

    async def _execute(self, input_data: OrchestratorInput) -> OrchestratorOutput:
        """Execute the full pipeline using LangGraph."""
        start_time = time.perf_counter()

        # Get session
        session = await self._session_manager.get_session(input_data.session_id)
        if not session:
            return self._error_response(
                input_data.session_id,
                "Session not found",
                [],
                start_time,
            )

        # Get connection engine
        engine = self._pool_manager._pools.get(input_data.connection_id)
        if not engine:
            return self._error_response(
                input_data.session_id,
                "Database connection not found",
                [],
                start_time,
            )

        dialect = engine.dialect.name

        # Get schema cache from session
        schema_cache = session.schema_cache

        try:
            # Create initial state for the graph
            initial_state = create_initial_state(
                session_id=input_data.session_id,
                connection_id=input_data.connection_id,
                user_message=input_data.user_message,
                conversation_history=input_data.conversation_history,
                dialect=dialect,
                schema_cache=schema_cache,
                start_time=start_time,
            )

            # Execute the LangGraph workflow
            logger.info(f"Invoking LangGraph workflow for session {input_data.session_id}")
            final_state: PipelineState = await self._workflow.ainvoke(initial_state)

            # Update session schema cache if new schema was discovered
            if final_state.get("schema") and not schema_cache:
                session.set_schema_cache(final_state["schema"].model_dump())

            # Build output from final state
            return self._build_output(final_state, start_time)

        except Exception as e:
            logger.exception(f"LangGraph pipeline failed: {e}")
            return self._error_response(
                input_data.session_id,
                str(e),
                [],
                start_time,
            )

    def _build_output(
        self,
        state: PipelineState,
        start_time: float,
    ) -> OrchestratorOutput:
        """Build OrchestratorOutput from final graph state."""
        total_time = (time.perf_counter() - start_time) * 1000

        # Get values from state with defaults
        response_text = state.get("response_text") or "An error occurred"
        pipeline_trace = state.get("pipeline_trace", [])
        current_stage = state.get("current_stage", PipelineStage.FAILED)
        suggestions = state.get("suggestions", [])
        error = state.get("error")

        # Get optional outputs
        sql_output = state.get("sql_output")
        query_results = state.get("query_results")
        analysis = state.get("analysis")
        visualization = state.get("visualization")

        return OrchestratorOutput(
            session_id=state["session_id"],
            response_text=response_text,
            sql_query=sql_output.sql_query if sql_output else None,
            query_results=query_results,
            analysis=analysis,
            visualization=visualization,
            pipeline_trace=pipeline_trace,
            total_execution_time_ms=total_time,
            stage_reached=current_stage,
            suggestions=suggestions,
            error=error,
        )

    def _error_response(
        self,
        session_id: str,
        error_message: str,
        pipeline_trace: list,
        start_time: float,
    ) -> OrchestratorOutput:
        """Create error response for pre-graph failures."""
        return OrchestratorOutput(
            session_id=session_id,
            response_text=f"An error occurred: {error_message}",
            pipeline_trace=pipeline_trace,
            total_execution_time_ms=(time.perf_counter() - start_time) * 1000,
            stage_reached=PipelineStage.FAILED,
            error=AgentError(code="PIPELINE_ERROR", message=error_message),
        )

    async def stream_execute(self, input_data: OrchestratorInput):
        """
        Stream execution of the pipeline, yielding state updates.

        This allows real-time progress tracking as the graph executes.

        Yields:
            dict: State updates from each node execution
        """
        start_time = time.perf_counter()

        # Get session
        session = await self._session_manager.get_session(input_data.session_id)
        if not session:
            yield {"error": "Session not found"}
            return

        # Get connection engine
        engine = self._pool_manager._pools.get(input_data.connection_id)
        if not engine:
            yield {"error": "Database connection not found"}
            return

        dialect = engine.dialect.name
        schema_cache = session.schema_cache

        try:
            # Create initial state
            initial_state = create_initial_state(
                session_id=input_data.session_id,
                connection_id=input_data.connection_id,
                user_message=input_data.user_message,
                conversation_history=input_data.conversation_history,
                dialect=dialect,
                schema_cache=schema_cache,
                start_time=start_time,
            )

            # Stream execution - yields state after each node
            final_state = None
            async for state_update in self._workflow.astream(initial_state):
                yield state_update
                final_state = state_update

            # Update schema cache if needed
            if final_state and final_state.get("schema") and not schema_cache:
                session.set_schema_cache(final_state["schema"].model_dump())

        except Exception as e:
            logger.exception(f"LangGraph streaming failed: {e}")
            yield {"error": str(e)}
