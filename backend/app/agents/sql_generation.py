"""
SQL Generation Agent - Converts natural language to SQL queries.
"""

from typing import Type

from pydantic import BaseModel, Field

from app.agents.base import LLMAgent
from app.contracts.sql import (
    SQLComplexity,
    SQLGenerationInput,
    SQLGenerationOutput,
)
from app.llm.gemini import GeminiClient
from app.llm.prompts import SQL_GENERATION_PROMPT, SQL_SYSTEM_INSTRUCTION


class SQLLLMResponse(BaseModel):
    """LLM response format for SQL generation."""

    sql_query: str = Field(description="The generated SQL query")
    explanation: str = Field(description="Explanation of what the query does")
    tables_used: list[str] = Field(default_factory=list)
    columns_selected: list[str] = Field(default_factory=list)
    has_aggregation: bool = False
    has_joins: bool = False
    has_subquery: bool = False
    has_cte: bool = False
    complexity: str = Field(default="simple", description="simple, moderate, or complex")
    alternatives: list[str] = Field(default_factory=list, description="Alternative SQL queries")
    warnings: list[str] = Field(default_factory=list)


class SQLGenerationAgent(LLMAgent[SQLGenerationInput, SQLGenerationOutput]):
    """
    Agent responsible for generating SQL from natural language.

    Generates:
    - Dialect-specific SQL queries
    - Appropriate JOINs based on relationships
    - LIMIT clauses for safety
    - Query explanations
    """

    def __init__(self, llm_client: GeminiClient):
        super().__init__("sql_generation", llm_client)

    @property
    def input_schema(self) -> Type[SQLGenerationInput]:
        return SQLGenerationInput

    @property
    def output_schema(self) -> Type[SQLGenerationOutput]:
        return SQLGenerationOutput

    async def _execute(self, input_data: SQLGenerationInput) -> SQLGenerationOutput:
        """Generate SQL query from user intent."""

        # Build context
        schema_context = input_data.schema_metadata.to_context_string()

        prompt = SQL_GENERATION_PROMPT.format(
            user_query=input_data.user_query,
            intent_type=input_data.intent.intent_type.value,
            relevant_tables=", ".join(input_data.intent.relevant_tables) or "auto-detect",
            relevant_columns=", ".join(input_data.intent.relevant_columns) or "auto-detect",
            filters=", ".join(input_data.intent.filters) or "none",
            aggregations=", ".join(input_data.intent.aggregations) or "none",
            schema_context=schema_context,
            dialect=input_data.dialect,
            max_rows=input_data.max_rows,
        )

        response = await self._generate_structured(
            prompt=prompt,
            response_model=SQLLLMResponse,
            system_instruction=SQL_SYSTEM_INSTRUCTION,
            temperature=0.2,
        )

        # Ensure LIMIT clause exists
        sql_query = self._ensure_limit(response.sql_query, input_data.max_rows, input_data.dialect)

        # Map complexity
        complexity_map = {
            "simple": SQLComplexity.SIMPLE,
            "moderate": SQLComplexity.MODERATE,
            "complex": SQLComplexity.COMPLEX,
        }

        return SQLGenerationOutput(
            sql_query=sql_query,
            dialect=input_data.dialect,
            complexity=complexity_map.get(response.complexity.lower(), SQLComplexity.SIMPLE),
            tables_used=response.tables_used,
            columns_selected=response.columns_selected,
            has_aggregation=response.has_aggregation,
            has_joins=response.has_joins,
            has_subquery=response.has_subquery,
            has_cte=response.has_cte,
            applied_limit=input_data.max_rows,
            explanation=response.explanation,
            alternatives=response.alternatives,
            warnings=response.warnings,
        )

    def _ensure_limit(self, sql: str, max_rows: int, dialect: str) -> str:
        """Ensure SQL has a LIMIT clause."""
        sql_upper = sql.upper()

        # Check if LIMIT already exists
        if "LIMIT" in sql_upper:
            return sql

        # Check if it's a SELECT query
        if not sql_upper.strip().startswith("SELECT"):
            return sql

        # Add LIMIT based on dialect
        sql = sql.rstrip().rstrip(";")

        if dialect in ("postgresql", "mysql", "sqlite"):
            sql = f"{sql} LIMIT {max_rows}"
        elif dialect == "mssql":
            # For SQL Server, use TOP instead
            if "TOP" not in sql_upper:
                sql = sql.replace("SELECT", f"SELECT TOP {max_rows}", 1)

        return sql + ";"
