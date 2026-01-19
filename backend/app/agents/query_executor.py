"""
Query Executor Agent - Executes approved SQL queries safely.
"""

import asyncio
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Type
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.agents.base import BaseAgent
from app.contracts.execution import (
    ColumnInfo,
    QueryExecutionInput,
    QueryExecutionOutput,
)
from app.contracts.safety import SafetyVerdict
from app.core.database import get_pool_manager


class QueryExecutorAgent(BaseAgent[QueryExecutionInput, QueryExecutionOutput]):
    """
    Agent responsible for executing approved SQL queries.

    Safety measures:
    - Only executes if safety approval is APPROVED or MODIFIED
    - Enforces timeout
    - Truncates results if needed
    - Handles errors gracefully
    """

    # Python types that map to numeric
    NUMERIC_TYPES = (int, float, Decimal)

    # Python types that map to temporal
    TEMPORAL_TYPES = (datetime, date, time, timedelta)

    def __init__(self):
        super().__init__("query_executor")
        self._pool_manager = get_pool_manager()

    @property
    def input_schema(self) -> Type[QueryExecutionInput]:
        return QueryExecutionInput

    @property
    def output_schema(self) -> Type[QueryExecutionOutput]:
        return QueryExecutionOutput

    async def _execute(self, input_data: QueryExecutionInput) -> QueryExecutionOutput:
        """Execute the SQL query."""

        # Verify safety approval
        if not input_data.safety_approval.is_approved():
            raise ValueError(
                f"Query not approved for execution. Verdict: {input_data.safety_approval.verdict}"
            )

        # Get the query to execute (modified if applicable)
        sql = input_data.safety_approval.get_executable_query()
        if not sql:
            raise ValueError("No executable query available")

        # Get engine from pool
        engine = self._pool_manager._pools.get(input_data.connection_id)
        if not engine:
            raise ValueError(f"No connection found for ID: {input_data.connection_id}")

        # Execute with timeout
        try:
            result = await asyncio.wait_for(
                self._run_query(engine, sql, input_data.max_rows),
                timeout=input_data.timeout_seconds,
            )
            return result
        except asyncio.TimeoutError:
            raise TimeoutError(
                f"Query exceeded timeout of {input_data.timeout_seconds} seconds"
            )

    async def _run_query(
        self,
        engine,
        sql: str,
        max_rows: int,
    ) -> QueryExecutionOutput:
        """Run the SQL query and process results."""
        import time
        start_time = time.perf_counter()

        async with engine.connect() as conn:
            try:
                result = await conn.execute(text(sql))
                execution_time_ms = (time.perf_counter() - start_time) * 1000

                # Get column info
                columns = []
                if result.keys():
                    # Fetch all rows first to determine types
                    all_rows = result.fetchall()

                    # Determine column types from first row
                    for idx, key in enumerate(result.keys()):
                        col_type = "unknown"
                        is_numeric = False
                        is_temporal = False

                        if all_rows:
                            sample_value = all_rows[0][idx]
                            if sample_value is not None:
                                col_type = type(sample_value).__name__
                                is_numeric = isinstance(sample_value, self.NUMERIC_TYPES)
                                is_temporal = isinstance(sample_value, self.TEMPORAL_TYPES)

                        columns.append(ColumnInfo(
                            name=key,
                            data_type=col_type,
                            is_numeric=is_numeric,
                            is_temporal=is_temporal,
                        ))

                    # Process rows
                    rows = []
                    was_truncated = len(all_rows) > max_rows
                    total_rows = len(all_rows)

                    for row in all_rows[:max_rows]:
                        row_dict = {}
                        for idx, key in enumerate(result.keys()):
                            row_dict[key] = self._serialize_value(row[idx])
                        rows.append(row_dict)

                    return QueryExecutionOutput(
                        columns=columns,
                        rows=rows,
                        row_count=len(rows),
                        total_rows_available=total_rows if was_truncated else None,
                        execution_time_ms=execution_time_ms,
                        was_truncated=was_truncated,
                    )
                else:
                    # Query returned no columns (shouldn't happen for SELECT)
                    return QueryExecutionOutput(
                        columns=[],
                        rows=[],
                        row_count=0,
                        execution_time_ms=execution_time_ms,
                        was_truncated=False,
                    )

            except SQLAlchemyError as e:
                raise RuntimeError(f"Database error: {e}")

    def _serialize_value(self, value: Any) -> Any:
        """Convert database value to JSON-serializable format."""
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, time):
            return value.isoformat()
        if isinstance(value, timedelta):
            return str(value)
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, bytes):
            return value.hex()
        if isinstance(value, (list, tuple)):
            return [self._serialize_value(v) for v in value]
        if isinstance(value, dict):
            return {k: self._serialize_value(v) for k, v in value.items()}
        # Fallback
        return str(value)
