"""
LangGraph workflow builder for the SQL chat pipeline.
Constructs the StateGraph with nodes, edges, and conditional routing.
"""

from typing import Literal

from langgraph.graph import END, StateGraph

from app.agents.graph_nodes import PipelineNodes
from app.agents.graph_state import PipelineState
from app.core.logging import get_logger
from app.llm.gemini import GeminiClient

logger = get_logger(__name__)


# Node names as constants (suffixed with _node to avoid conflicts with state keys)
SCHEMA_DISCOVERY = "schema_discovery_node"
INTENT_CLASSIFICATION = "intent_classification_node"
SQL_GENERATION = "sql_generation_node"
SAFETY_CHECK = "safety_check_node"
QUERY_EXECUTION = "query_execution_node"
RESULT_ANALYSIS = "result_analysis_node"
VISUALIZATION = "visualization_node"
FINALIZE = "finalize_node"
ERROR_HANDLER = "error_handler_node"


def should_continue_after_schema(
    state: PipelineState,
) -> Literal["intent_classification_node", "error_handler_node"]:
    """
    Conditional edge after schema discovery.
    Routes to intent classification or error handler.
    """
    if state.get("should_continue", True) and not state.get("error"):
        return INTENT_CLASSIFICATION
    return ERROR_HANDLER


def should_continue_after_intent(
    state: PipelineState,
) -> Literal["sql_generation_node", "error_handler_node"]:
    """
    Conditional edge after intent classification.
    Routes to SQL generation or error handler (for clarification/unsupported).
    """
    if state.get("should_continue", True) and not state.get("early_exit_reason"):
        return SQL_GENERATION
    return ERROR_HANDLER


def should_continue_after_sql(
    state: PipelineState,
) -> Literal["safety_check_node", "error_handler_node"]:
    """
    Conditional edge after SQL generation.
    Routes to safety check or error handler.
    """
    if state.get("should_continue", True) and not state.get("error"):
        return SAFETY_CHECK
    return ERROR_HANDLER


def should_continue_after_safety(
    state: PipelineState,
) -> Literal["query_execution_node", "error_handler_node"]:
    """
    Conditional edge after safety check (HARD GATE).
    Routes to execution only if approved.
    """
    if state.get("should_continue", True) and not state.get("early_exit_reason"):
        return QUERY_EXECUTION
    return ERROR_HANDLER


def should_continue_after_execution(
    state: PipelineState,
) -> Literal["result_analysis_node", "error_handler_node"]:
    """
    Conditional edge after query execution.
    Routes to analysis or error handler.
    """
    if state.get("should_continue", True) and not state.get("error"):
        return RESULT_ANALYSIS
    return ERROR_HANDLER


def build_sql_chat_graph(llm_client: GeminiClient) -> StateGraph:
    """
    Build the LangGraph StateGraph for SQL chat pipeline.

    Graph structure:
    ```
    START
      │
      ▼
    [schema_discovery]
      │
      ├──(error)──► [error_handler] ──► END
      │
      ▼
    [intent_classification]
      │
      ├──(clarification/unsupported)──► [error_handler] ──► END
      │
      ▼
    [sql_generation]
      │
      ├──(error)──► [error_handler] ──► END
      │
      ▼
    [safety_check] ◄── HARD GATE
      │
      ├──(blocked)──► [error_handler] ──► END
      │
      ▼
    [query_execution]
      │
      ├──(error)──► [error_handler] ──► END
      │
      ▼
    [result_analysis]
      │
      ▼
    [visualization]
      │
      ▼
    [finalize]
      │
      ▼
    END
    ```

    Returns:
        Compiled StateGraph ready for execution
    """
    logger.info("Building SQL chat LangGraph workflow")

    # Create nodes container
    nodes = PipelineNodes(llm_client)

    # Create the graph
    graph = StateGraph(PipelineState)

    # Add all nodes
    graph.add_node(SCHEMA_DISCOVERY, nodes.schema_discovery_node)
    graph.add_node(INTENT_CLASSIFICATION, nodes.intent_classification_node)
    graph.add_node(SQL_GENERATION, nodes.sql_generation_node)
    graph.add_node(SAFETY_CHECK, nodes.safety_check_node)
    graph.add_node(QUERY_EXECUTION, nodes.query_execution_node)
    graph.add_node(RESULT_ANALYSIS, nodes.result_analysis_node)
    graph.add_node(VISUALIZATION, nodes.visualization_node)
    graph.add_node(FINALIZE, nodes.finalize_node)
    graph.add_node(ERROR_HANDLER, nodes.error_handler_node)

    # Set entry point
    graph.set_entry_point(SCHEMA_DISCOVERY)

    # Add conditional edges
    graph.add_conditional_edges(
        SCHEMA_DISCOVERY,
        should_continue_after_schema,
        {
            INTENT_CLASSIFICATION: INTENT_CLASSIFICATION,
            ERROR_HANDLER: ERROR_HANDLER,
        },
    )

    graph.add_conditional_edges(
        INTENT_CLASSIFICATION,
        should_continue_after_intent,
        {
            SQL_GENERATION: SQL_GENERATION,
            ERROR_HANDLER: ERROR_HANDLER,
        },
    )

    graph.add_conditional_edges(
        SQL_GENERATION,
        should_continue_after_sql,
        {
            SAFETY_CHECK: SAFETY_CHECK,
            ERROR_HANDLER: ERROR_HANDLER,
        },
    )

    graph.add_conditional_edges(
        SAFETY_CHECK,
        should_continue_after_safety,
        {
            QUERY_EXECUTION: QUERY_EXECUTION,
            ERROR_HANDLER: ERROR_HANDLER,
        },
    )

    graph.add_conditional_edges(
        QUERY_EXECUTION,
        should_continue_after_execution,
        {
            RESULT_ANALYSIS: RESULT_ANALYSIS,
            ERROR_HANDLER: ERROR_HANDLER,
        },
    )

    # Linear edges for the rest
    graph.add_edge(RESULT_ANALYSIS, VISUALIZATION)
    graph.add_edge(VISUALIZATION, FINALIZE)
    graph.add_edge(FINALIZE, END)
    graph.add_edge(ERROR_HANDLER, END)

    logger.info("SQL chat LangGraph workflow built successfully")

    return graph


def compile_sql_chat_graph(llm_client: GeminiClient):
    """
    Build and compile the graph for execution.

    Returns:
        Compiled graph ready for invoke/stream
    """
    graph = build_sql_chat_graph(llm_client)
    return graph.compile()
