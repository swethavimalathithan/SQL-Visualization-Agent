"""
Query Intent Agent - Classifies user queries and extracts entities.
"""

from typing import Type

from pydantic import BaseModel, Field

from app.agents.base import LLMAgent
from app.contracts.intent import (
    IdentifiedEntity,
    QueryIntentInput,
    QueryIntentOutput,
    QueryIntentType,
    TimeRange,
)
from app.llm.gemini import GeminiClient
from app.llm.prompts import INTENT_CLASSIFICATION_PROMPT, INTENT_SYSTEM_INSTRUCTION


class IntentLLMResponse(BaseModel):
    """LLM response format for intent classification."""

    intent_type: str = Field(description="One of: data_retrieval, aggregation, comparison, trend_analysis, exploration, top_n, search, clarification_needed, unsupported")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score 0-1")
    entities: list[dict] = Field(default_factory=list, description="Extracted entities")
    relevant_tables: list[str] = Field(default_factory=list, description="Relevant table names")
    relevant_columns: list[str] = Field(default_factory=list, description="Relevant column names")
    aggregations: list[str] = Field(default_factory=list, description="Aggregation functions needed")
    filters: list[str] = Field(default_factory=list, description="Filter conditions")
    time_range_start: str | None = Field(default=None, description="Time range start")
    time_range_end: str | None = Field(default=None, description="Time range end")
    time_column: str | None = Field(default=None, description="Column for time filtering")
    sort_order: str | None = Field(default=None, description="Sort order: asc or desc")
    limit: int | None = Field(default=None, description="Result limit")
    clarification_prompt: str | None = Field(default=None, description="Clarification question if needed")
    reasoning: str = Field(default="", description="Explanation of classification")


class QueryIntentAgent(LLMAgent[QueryIntentInput, QueryIntentOutput]):
    """
    Agent responsible for classifying user query intent.

    Functions:
    - Classify query type (data retrieval, aggregation, etc.)
    - Extract entities (tables, columns, values)
    - Identify relevant schema elements
    - Detect unsupported operations early
    """

    def __init__(self, llm_client: GeminiClient):
        super().__init__("query_intent", llm_client)

    @property
    def input_schema(self) -> Type[QueryIntentInput]:
        return QueryIntentInput

    @property
    def output_schema(self) -> Type[QueryIntentOutput]:
        return QueryIntentOutput

    async def _execute(self, input_data: QueryIntentInput) -> QueryIntentOutput:
        """Classify the user's query intent."""

        # Check for obvious write operations first (fast path)
        unsupported_result = self._check_unsupported_keywords(input_data.user_query)
        if unsupported_result:
            return unsupported_result

        # Build context for LLM
        schema_context = input_data.schema_metadata.to_context_string()
        history_str = self._format_history(input_data.conversation_history)

        # Build prompt
        prompt = INTENT_CLASSIFICATION_PROMPT.format(
            user_query=input_data.user_query,
            schema_context=schema_context,
            conversation_history=history_str or "No previous conversation",
        )

        # Get LLM classification
        response = await self._generate_structured(
            prompt=prompt,
            response_model=IntentLLMResponse,
            system_instruction=INTENT_SYSTEM_INSTRUCTION,
            temperature=0.2,  # Low temperature for classification
        )

        # Convert LLM response to output
        return self._convert_response(response)

    def _check_unsupported_keywords(self, query: str) -> QueryIntentOutput | None:
        """Quick check for obviously unsupported operations."""
        query_lower = query.lower().strip()

        # DDL keywords
        ddl_keywords = ["create ", "drop ", "alter ", "truncate ", "rename "]
        # DML keywords (write operations)
        dml_keywords = ["insert ", "update ", "delete ", "merge ", "upsert "]
        # Admin keywords
        admin_keywords = ["grant ", "revoke ", "vacuum ", "reindex "]

        for keyword in ddl_keywords + dml_keywords + admin_keywords:
            if keyword in query_lower:
                return QueryIntentOutput(
                    intent_type=QueryIntentType.UNSUPPORTED,
                    confidence=1.0,
                    reasoning=f"Query contains unsupported operation: {keyword.strip()}",
                    clarification_prompt="I can only help with read-only queries (SELECT). I cannot modify data or database structure.",
                )

        return None

    def _format_history(self, history: list[dict]) -> str:
        """Format conversation history for prompt."""
        if not history:
            return ""

        lines = []
        for msg in history[-5:]:  # Last 5 messages
            role = msg.get("role", "user")
            content = msg.get("content", "")[:200]  # Truncate long messages
            lines.append(f"{role.upper()}: {content}")

        return "\n".join(lines)

    def _convert_response(self, response: IntentLLMResponse) -> QueryIntentOutput:
        """Convert LLM response to QueryIntentOutput."""

        # Map intent type string to enum
        intent_map = {
            "data_retrieval": QueryIntentType.DATA_RETRIEVAL,
            "aggregation": QueryIntentType.AGGREGATION,
            "comparison": QueryIntentType.COMPARISON,
            "trend_analysis": QueryIntentType.TREND_ANALYSIS,
            "exploration": QueryIntentType.EXPLORATION,
            "top_n": QueryIntentType.TOP_N,
            "search": QueryIntentType.SEARCH,
            "clarification_needed": QueryIntentType.CLARIFICATION_NEEDED,
            "unsupported": QueryIntentType.UNSUPPORTED,
        }

        intent_type = intent_map.get(
            response.intent_type.lower(),
            QueryIntentType.DATA_RETRIEVAL
        )

        # Convert entities
        entities = []
        for entity_dict in response.entities:
            entities.append(IdentifiedEntity(
                text=entity_dict.get("text", ""),
                entity_type=entity_dict.get("entity_type", "unknown"),
                resolved_name=entity_dict.get("resolved_name"),
                confidence=entity_dict.get("confidence", 0.5),
            ))

        # Build time range if present
        time_range = None
        if response.time_range_start or response.time_range_end:
            time_range = TimeRange(
                start=response.time_range_start,
                end=response.time_range_end,
                column=response.time_column,
            )

        return QueryIntentOutput(
            intent_type=intent_type,
            confidence=response.confidence,
            entities=entities,
            relevant_tables=response.relevant_tables,
            relevant_columns=response.relevant_columns,
            aggregations=response.aggregations,
            filters=response.filters,
            time_range=time_range,
            sort_order=response.sort_order,
            limit=response.limit,
            clarification_prompt=response.clarification_prompt,
            reasoning=response.reasoning,
        )
