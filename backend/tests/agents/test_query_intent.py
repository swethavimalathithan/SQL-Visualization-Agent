"""
Tests for Query Intent Agent.
"""

import pytest
from unittest.mock import AsyncMock

from app.agents.query_intent import QueryIntentAgent, IntentLLMResponse
from app.contracts.intent import QueryIntentInput, QueryIntentType


class TestQueryIntentAgent:
    """Tests for the Query Intent Agent."""

    @pytest.mark.asyncio
    async def test_detect_unsupported_insert(self, mock_schema, mock_llm_client):
        """Should detect INSERT as unsupported without LLM."""
        agent = QueryIntentAgent(mock_llm_client)

        input_data = QueryIntentInput(
            user_query="insert a new user with email test@example.com",
            schema_metadata=mock_schema,
        )
        result = await agent.run(input_data)

        assert result.status.value == "success"
        assert result.data.intent_type == QueryIntentType.UNSUPPORTED
        # LLM should not be called for obvious write operations
        mock_llm_client.generate_structured.assert_not_called()

    @pytest.mark.asyncio
    async def test_detect_unsupported_delete(self, mock_schema, mock_llm_client):
        """Should detect DELETE as unsupported without LLM."""
        agent = QueryIntentAgent(mock_llm_client)

        input_data = QueryIntentInput(
            user_query="delete all users where active is false",
            schema_metadata=mock_schema,
        )
        result = await agent.run(input_data)

        assert result.data.intent_type == QueryIntentType.UNSUPPORTED

    @pytest.mark.asyncio
    async def test_detect_unsupported_drop(self, mock_schema, mock_llm_client):
        """Should detect DROP as unsupported without LLM."""
        agent = QueryIntentAgent(mock_llm_client)

        input_data = QueryIntentInput(
            user_query="drop the users table",
            schema_metadata=mock_schema,
        )
        result = await agent.run(input_data)

        assert result.data.intent_type == QueryIntentType.UNSUPPORTED

    @pytest.mark.asyncio
    async def test_classify_data_retrieval(self, mock_schema, mock_llm_client):
        """Should classify simple SELECT as data retrieval."""
        mock_llm_client.generate_structured = AsyncMock(
            return_value=IntentLLMResponse(
                intent_type="data_retrieval",
                confidence=0.95,
                entities=[],
                relevant_tables=["public.users"],
                relevant_columns=["email"],
                aggregations=[],
                filters=["active = true"],
                reasoning="User wants to retrieve user emails",
            )
        )

        agent = QueryIntentAgent(mock_llm_client)

        input_data = QueryIntentInput(
            user_query="show me all user emails",
            schema_metadata=mock_schema,
        )
        result = await agent.run(input_data)

        assert result.data.intent_type == QueryIntentType.DATA_RETRIEVAL
        assert result.data.confidence > 0.9

    @pytest.mark.asyncio
    async def test_classify_aggregation(self, mock_schema, mock_llm_client):
        """Should classify COUNT query as aggregation."""
        mock_llm_client.generate_structured = AsyncMock(
            return_value=IntentLLMResponse(
                intent_type="aggregation",
                confidence=0.92,
                entities=[],
                relevant_tables=["public.orders"],
                relevant_columns=[],
                aggregations=["COUNT"],
                filters=[],
                reasoning="User wants to count orders",
            )
        )

        agent = QueryIntentAgent(mock_llm_client)

        input_data = QueryIntentInput(
            user_query="how many orders do we have?",
            schema_metadata=mock_schema,
        )
        result = await agent.run(input_data)

        assert result.data.intent_type == QueryIntentType.AGGREGATION
        assert "COUNT" in result.data.aggregations
