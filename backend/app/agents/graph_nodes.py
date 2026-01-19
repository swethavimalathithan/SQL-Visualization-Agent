"""
LangGraph node functions for the SQL chat pipeline.
Each node represents a stage in the pipeline and operates on the shared state.
"""

import time
from typing import Any

from app.agents.query_executor import QueryExecutorAgent
from app.agents.query_intent import QueryIntentAgent
from app.agents.query_safety import QuerySafetyAgent
from app.agents.result_analyzer import ResultAnalyzerAgent
from app.agents.schema_discovery import SchemaDiscoveryAgent
from app.agents.sql_generation import SQLGenerationAgent
from app.agents.visualization import VisualizationAgent
from app.agents.graph_state import PipelineState
from app.contracts.analysis import ResultAnalysisInput
from app.contracts.common import AgentError, AgentStatus
from app.contracts.execution import QueryExecutionInput
from app.contracts.intent import QueryIntentInput
from app.contracts.orchestrator import PipelineStage, StageExecution
from app.contracts.safety import SafetyCheckInput
from app.contracts.schema import SchemaDiscoveryInput, SchemaDiscoveryOutput
from app.contracts.sql import SQLGenerationInput
from app.contracts.visualization import VisualizationInput
from app.core.logging import get_logger
from app.llm.gemini import GeminiClient

logger = get_logger(__name__)


class PipelineNodes:
    """
    Container for all LangGraph node functions.
    Each method is a node that processes state and returns updates.
    """

    def __init__(self, llm_client: GeminiClient):
        """Initialize with agents."""
        self.llm = llm_client
        self.schema_agent = SchemaDiscoveryAgent()
        self.intent_agent = QueryIntentAgent(llm_client)
        self.sql_agent = SQLGenerationAgent(llm_client)
        self.safety_agent = QuerySafetyAgent()
        self.executor_agent = QueryExecutorAgent()
        self.analyzer_agent = ResultAnalyzerAgent(llm_client)
        self.viz_agent = VisualizationAgent(llm_client)

    async def schema_discovery_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Discover database schema.
        Uses cache if available, otherwise queries the database.
        """
        logger.info("Executing schema_discovery_node")

        # Check cache first
        if state.get("schema_cache"):
            logger.info("Using cached schema")
            schema = SchemaDiscoveryOutput.model_validate(state["schema_cache"])
            return {
                "schema": schema,
                "current_stage": PipelineStage.SCHEMA_DISCOVERY,
                "pipeline_trace": [
                    StageExecution(
                        stage=PipelineStage.SCHEMA_DISCOVERY,
                        status=AgentStatus.SUCCESS,
                        execution_time_ms=0,
                        output_summary="Using cached schema",
                    )
                ],
            }

        # Discover schema
        schema_input = SchemaDiscoveryInput(connection_id=state["connection_id"])
        result = await self.schema_agent.run(schema_input)

        trace = StageExecution(
            stage=PipelineStage.SCHEMA_DISCOVERY,
            status=result.status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Tables: {result.data.total_tables}" if result.data else None,
            error=result.error,
        )

        if result.status != AgentStatus.SUCCESS:
            return {
                "current_stage": PipelineStage.SCHEMA_DISCOVERY,
                "pipeline_trace": [trace],
                "should_continue": False,
                "error": result.error,
                "early_exit_reason": "schema_error",
                "early_exit_response": f"Failed to discover schema: {result.error.message if result.error else 'Unknown error'}",
            }

        return {
            "schema": result.data,
            "current_stage": PipelineStage.SCHEMA_DISCOVERY,
            "pipeline_trace": [trace],
        }

    async def intent_classification_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Classify user query intent.
        Determines what the user is asking for and extracts entities.
        """
        logger.info("Executing intent_classification_node")

        intent_input = QueryIntentInput(
            user_query=state["user_message"],
            schema_metadata=state["schema"],
            conversation_history=state.get("conversation_history", []),
        )

        result = await self.intent_agent.run(intent_input)

        trace = StageExecution(
            stage=PipelineStage.INTENT_CLASSIFICATION,
            status=result.status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Intent: {result.data.intent_type.value}" if result.data else None,
            error=result.error,
        )

        if result.status != AgentStatus.SUCCESS:
            return {
                "current_stage": PipelineStage.INTENT_CLASSIFICATION,
                "pipeline_trace": [trace],
                "should_continue": False,
                "error": result.error,
                "early_exit_reason": "intent_error",
                "early_exit_response": f"Failed to understand query: {result.error.message if result.error else 'Unknown error'}",
            }

        intent = result.data

        # Check for early exits
        if intent.needs_clarification():
            return {
                "intent": intent,
                "current_stage": PipelineStage.INTENT_CLASSIFICATION,
                "pipeline_trace": [trace],
                "should_continue": False,
                "early_exit_reason": "clarification_needed",
                "early_exit_response": intent.clarification_prompt or "Could you please clarify your question?",
                "suggestions": ["Try rephrasing your question", "Be more specific about what data you need"],
            }

        if intent.is_unsupported():
            return {
                "intent": intent,
                "current_stage": PipelineStage.INTENT_CLASSIFICATION,
                "pipeline_trace": [trace],
                "should_continue": False,
                "early_exit_reason": "unsupported",
                "early_exit_response": intent.reasoning or "I can only help with read-only queries.",
                "suggestions": ["Ask a question about your data", "Try: 'Show me all records from...'"],
            }

        return {
            "intent": intent,
            "current_stage": PipelineStage.INTENT_CLASSIFICATION,
            "pipeline_trace": [trace],
        }

    async def sql_generation_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Generate SQL from natural language.
        Converts the user's intent into a SQL query.
        """
        logger.info("Executing sql_generation_node")

        sql_input = SQLGenerationInput(
            user_query=state["user_message"],
            intent=state["intent"],
            schema_metadata=state["schema"],
            dialect=state["dialect"],
            conversation_history=state.get("conversation_history", []),
        )

        result = await self.sql_agent.run(sql_input)

        trace = StageExecution(
            stage=PipelineStage.SQL_GENERATION,
            status=result.status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Complexity: {result.data.complexity.value}" if result.data else None,
            error=result.error,
        )

        if result.status != AgentStatus.SUCCESS:
            return {
                "current_stage": PipelineStage.SQL_GENERATION,
                "pipeline_trace": [trace],
                "should_continue": False,
                "error": result.error,
                "early_exit_reason": "sql_generation_error",
                "early_exit_response": f"Failed to generate SQL: {result.error.message if result.error else 'Unknown error'}",
            }

        return {
            "sql_output": result.data,
            "current_stage": PipelineStage.SQL_GENERATION,
            "pipeline_trace": [trace],
        }

    async def safety_check_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: HARD GATE - Validate SQL safety.
        Blocks write operations, DDL, and dangerous queries.
        """
        logger.info("Executing safety_check_node (HARD GATE)")

        safety_input = SafetyCheckInput(
            sql_query=state["sql_output"].sql_query,
            dialect=state["dialect"],
            schema_metadata=state["schema"],
        )

        result = await self.safety_agent.run(safety_input)

        status = AgentStatus.BLOCKED if (result.data and not result.data.is_approved()) else result.status

        trace = StageExecution(
            stage=PipelineStage.SAFETY_CHECK,
            status=status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Verdict: {result.data.verdict.value}" if result.data else None,
            error=result.error,
        )

        if not result.data or not result.data.is_approved():
            rejection = result.data.rejection_reason if result.data else "Query rejected"
            return {
                "safety_output": result.data,
                "current_stage": PipelineStage.SAFETY_CHECK,
                "pipeline_trace": [trace],
                "should_continue": False,
                "early_exit_reason": "safety_blocked",
                "early_exit_response": f"Query blocked for safety: {rejection}",
                "error": AgentError(code="SAFETY_BLOCKED", message=rejection),
            }

        return {
            "safety_output": result.data,
            "current_stage": PipelineStage.SAFETY_CHECK,
            "pipeline_trace": [trace],
        }

    async def query_execution_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Execute the approved SQL query.
        Only runs after safety approval.
        """
        logger.info("Executing query_execution_node")

        exec_input = QueryExecutionInput(
            connection_id=state["connection_id"],
            sql_query=state["safety_output"].get_executable_query(),
            safety_approval=state["safety_output"],
        )

        result = await self.executor_agent.run(exec_input)

        trace = StageExecution(
            stage=PipelineStage.QUERY_EXECUTION,
            status=result.status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Rows: {result.data.row_count}" if result.data else None,
            error=result.error,
        )

        if result.status != AgentStatus.SUCCESS:
            return {
                "current_stage": PipelineStage.QUERY_EXECUTION,
                "pipeline_trace": [trace],
                "should_continue": False,
                "error": result.error,
                "early_exit_reason": "execution_error",
                "early_exit_response": f"Query execution failed: {result.error.message if result.error else 'Unknown error'}",
            }

        return {
            "query_results": result.data,
            "current_stage": PipelineStage.QUERY_EXECUTION,
            "pipeline_trace": [trace],
        }

    async def result_analysis_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Analyze query results.
        Generates insights and natural language summary.
        """
        logger.info("Executing result_analysis_node")

        analysis_input = ResultAnalysisInput(
            user_query=state["user_message"],
            sql_query=state["sql_output"].sql_query,
            query_results=state["query_results"],
            intent=state["intent"],
            conversation_history=state.get("conversation_history", []),
        )

        result = await self.analyzer_agent.run(analysis_input)

        trace = StageExecution(
            stage=PipelineStage.RESULT_ANALYSIS,
            status=result.status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Insights: {len(result.data.insights)}" if result.data else None,
            error=result.error,
        )

        # Continue even if analysis fails - not critical
        return {
            "analysis": result.data,
            "current_stage": PipelineStage.RESULT_ANALYSIS,
            "pipeline_trace": [trace],
        }

    async def visualization_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Generate visualization recommendation.
        Creates Vega-Lite chart specification.
        """
        logger.info("Executing visualization_node")

        viz_input = VisualizationInput(
            user_query=state["user_message"],
            intent=state["intent"],
            query_results=state["query_results"],
            analysis=state["analysis"],
        )

        result = await self.viz_agent.run(viz_input)

        trace = StageExecution(
            stage=PipelineStage.VISUALIZATION,
            status=result.status,
            execution_time_ms=result.execution_time_ms,
            output_summary=f"Chart: {result.data.recommended_chart.chart_type.value}" if result.data else None,
            error=result.error,
        )

        # Build final response
        analysis = state.get("analysis")
        query_results = state.get("query_results")

        if analysis:
            response_text = analysis.answer_to_question
            if analysis.summary and analysis.summary != analysis.answer_to_question:
                response_text += f"\n\n{analysis.summary}"
            suggestions = analysis.follow_up_suggestions
        else:
            response_text = f"Query executed successfully. Found {query_results.row_count if query_results else 0} rows."
            suggestions = []

        return {
            "visualization": result.data,
            "current_stage": PipelineStage.VISUALIZATION,
            "pipeline_trace": [trace],
            "response_text": response_text,
            "suggestions": suggestions,
        }

    async def finalize_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Finalize the pipeline.
        Sets the completed stage.
        """
        logger.info("Executing finalize_node")

        return {
            "current_stage": PipelineStage.COMPLETED,
        }

    async def error_handler_node(self, state: PipelineState) -> dict[str, Any]:
        """
        Node: Handle errors and early exits.
        Formats the error response.
        """
        logger.info("Executing error_handler_node")

        response_text = state.get("early_exit_response") or "An error occurred"

        return {
            "response_text": response_text,
            "current_stage": state.get("current_stage", PipelineStage.FAILED),
        }
