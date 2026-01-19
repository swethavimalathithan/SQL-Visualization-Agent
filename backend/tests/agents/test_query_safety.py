"""
Tests for Query Safety Agent.
"""

import pytest

from app.agents.query_safety import QuerySafetyAgent
from app.contracts.safety import (
    SafetyCheckInput,
    SafetySeverity,
    SafetyVerdict,
    SafetyViolationType,
)


@pytest.fixture
def safety_agent():
    return QuerySafetyAgent()


class TestQuerySafetyAgent:
    """Tests for the Query Safety Agent."""

    @pytest.mark.asyncio
    async def test_approve_simple_select(self, safety_agent):
        """Safe SELECT query should be approved."""
        input_data = SafetyCheckInput(
            sql_query="SELECT * FROM users WHERE id = 1 LIMIT 10;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.status.value == "success"
        assert result.data.verdict == SafetyVerdict.APPROVED
        assert result.data.risk_score == 0.0

    @pytest.mark.asyncio
    async def test_reject_insert(self, safety_agent):
        """INSERT query should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="INSERT INTO users (name) VALUES ('test');",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.WRITE_OPERATION
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_reject_update(self, safety_agent):
        """UPDATE query should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="UPDATE users SET name = 'test' WHERE id = 1;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.WRITE_OPERATION
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_reject_delete(self, safety_agent):
        """DELETE query should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="DELETE FROM users WHERE id = 1;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.WRITE_OPERATION
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_reject_drop_table(self, safety_agent):
        """DROP TABLE should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="DROP TABLE users;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.DDL_OPERATION
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_reject_create_table(self, safety_agent):
        """CREATE TABLE should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="CREATE TABLE test (id INT);",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.DDL_OPERATION
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_reject_truncate(self, safety_agent):
        """TRUNCATE should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="TRUNCATE TABLE users;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED

    @pytest.mark.asyncio
    async def test_reject_multiple_statements(self, safety_agent):
        """Multiple statements should be rejected."""
        input_data = SafetyCheckInput(
            sql_query="SELECT * FROM users; SELECT * FROM orders;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.MULTIPLE_STATEMENTS
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_add_limit_when_missing(self, safety_agent):
        """Should add LIMIT when missing."""
        input_data = SafetyCheckInput(
            sql_query="SELECT * FROM users WHERE active = true",
            dialect="postgresql",
            max_allowed_rows=100,
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.MODIFIED
        assert "LIMIT 100" in result.data.modified_query

    @pytest.mark.asyncio
    async def test_detect_full_table_scan(self, safety_agent):
        """Should warn about full table scan."""
        input_data = SafetyCheckInput(
            sql_query="SELECT * FROM users LIMIT 10",
            dialect="postgresql",
            allow_full_table_scan=False,
        )
        result = await safety_agent.run(input_data)

        assert any(
            v.violation_type == SafetyViolationType.FULL_TABLE_SCAN
            for v in result.data.violations
        )
        # Full table scan is medium severity, not blocking
        assert result.data.verdict == SafetyVerdict.APPROVED

    @pytest.mark.asyncio
    async def test_detect_dangerous_function(self, safety_agent):
        """Should detect dangerous functions."""
        input_data = SafetyCheckInput(
            sql_query="SELECT LOAD_FILE('/etc/passwd')",
            dialect="mysql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.REJECTED
        assert any(
            v.violation_type == SafetyViolationType.DANGEROUS_FUNCTION
            for v in result.data.violations
        )

    @pytest.mark.asyncio
    async def test_allow_with_existing_limit(self, safety_agent):
        """Should approve query with existing LIMIT."""
        input_data = SafetyCheckInput(
            sql_query="SELECT * FROM users WHERE id > 5 LIMIT 50;",
            dialect="postgresql",
        )
        result = await safety_agent.run(input_data)

        assert result.data.verdict == SafetyVerdict.APPROVED
        assert result.data.modified_query is None
