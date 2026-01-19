"""
Query safety validation contract schemas.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.contracts.schema import SchemaDiscoveryOutput


class SafetyVerdict(str, Enum):
    """Result of safety validation."""

    APPROVED = "approved"  # Query is safe to execute
    REJECTED = "rejected"  # Query is blocked
    MODIFIED = "modified"  # Query was made safe via modification


class SafetyViolationType(str, Enum):
    """Types of safety violations."""

    WRITE_OPERATION = "write_operation"  # INSERT, UPDATE, DELETE
    DDL_OPERATION = "ddl_operation"  # CREATE, DROP, ALTER, TRUNCATE
    FULL_TABLE_SCAN = "full_table_scan"  # No WHERE clause on large table
    EXCESSIVE_ROWS = "excessive_rows"  # No LIMIT or LIMIT too high
    DANGEROUS_FUNCTION = "dangerous_function"  # System functions, file I/O
    INJECTION_RISK = "injection_risk"  # Potential SQL injection
    TIMEOUT_RISK = "timeout_risk"  # Query likely to timeout
    SYSTEM_TABLE_ACCESS = "system_table_access"  # Access to system tables
    MULTIPLE_STATEMENTS = "multiple_statements"  # Multiple SQL statements
    COMMENT_INJECTION = "comment_injection"  # SQL comments that could hide code
    UNION_INJECTION = "union_injection"  # Suspicious UNION usage


class SafetySeverity(str, Enum):
    """Severity level of safety violations."""

    CRITICAL = "critical"  # Must be blocked
    HIGH = "high"  # Should be blocked
    MEDIUM = "medium"  # Warning, may modify
    LOW = "low"  # Informational


class SafetyViolation(BaseModel):
    """A single safety violation found in a query."""

    violation_type: SafetyViolationType
    severity: SafetySeverity
    description: str
    location: Optional[str] = None  # Position in SQL (e.g., "line 1, column 5")
    suggestion: Optional[str] = None  # How to fix


class SafetyCheckInput(BaseModel):
    """Input for query safety validation agent."""

    sql_query: str
    dialect: str
    schema_metadata: Optional[SchemaDiscoveryOutput] = None
    max_allowed_rows: int = Field(default=10000, ge=1)
    max_execution_time: int = Field(default=60, ge=1, le=300)
    allow_full_table_scan: bool = False
    allowed_tables: Optional[list[str]] = None  # If set, only these tables allowed


class SafetyCheckOutput(BaseModel):
    """Output from query safety validation agent."""

    verdict: SafetyVerdict
    original_query: str
    modified_query: Optional[str] = None  # If verdict is MODIFIED
    violations: list[SafetyViolation] = Field(default_factory=list)
    risk_score: float = Field(ge=0.0, le=1.0)  # 0.0 (safe) to 1.0 (dangerous)
    checks_performed: list[str] = Field(default_factory=list)
    rejection_reason: Optional[str] = None  # Human-readable reason if rejected
    applied_modifications: list[str] = Field(default_factory=list)  # What was changed

    def is_approved(self) -> bool:
        """Check if the query is approved for execution."""
        return self.verdict in (SafetyVerdict.APPROVED, SafetyVerdict.MODIFIED)

    def get_executable_query(self) -> Optional[str]:
        """Get the query that should be executed (modified if applicable)."""
        if not self.is_approved():
            return None
        return self.modified_query or self.original_query

    def get_critical_violations(self) -> list[SafetyViolation]:
        """Get only critical severity violations."""
        return [v for v in self.violations if v.severity == SafetySeverity.CRITICAL]
