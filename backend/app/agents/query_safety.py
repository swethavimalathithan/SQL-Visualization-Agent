"""
Query Safety Agent - HARD GATE for SQL query validation.
Blocks all write operations and enforces safety constraints.
"""

import re
from typing import Type

from app.agents.base import BaseAgent
from app.contracts.safety import (
    SafetyCheckInput,
    SafetyCheckOutput,
    SafetySeverity,
    SafetyVerdict,
    SafetyViolation,
    SafetyViolationType,
)


class QuerySafetyAgent(BaseAgent[SafetyCheckInput, SafetyCheckOutput]):
    """
    HARD GATE agent for query safety validation.

    Blocks:
    - All write operations (INSERT, UPDATE, DELETE)
    - All DDL operations (CREATE, DROP, ALTER, TRUNCATE)
    - Dangerous functions (file I/O, system commands)
    - Multiple statements
    - SQL injection patterns

    Modifies:
    - Adds LIMIT if missing
    - Adds timeout hints if supported
    """

    # Patterns that indicate write operations
    WRITE_PATTERNS = [
        (r'\bINSERT\s+INTO\b', SafetyViolationType.WRITE_OPERATION),
        (r'\bUPDATE\s+\w+\s+SET\b', SafetyViolationType.WRITE_OPERATION),
        (r'\bDELETE\s+FROM\b', SafetyViolationType.WRITE_OPERATION),
        (r'\bMERGE\s+INTO\b', SafetyViolationType.WRITE_OPERATION),
        (r'\bUPSERT\b', SafetyViolationType.WRITE_OPERATION),
        (r'\bREPLACE\s+INTO\b', SafetyViolationType.WRITE_OPERATION),
    ]

    # Patterns that indicate DDL operations
    DDL_PATTERNS = [
        (r'\bCREATE\s+(TABLE|INDEX|VIEW|DATABASE|SCHEMA|FUNCTION|PROCEDURE|TRIGGER)\b', SafetyViolationType.DDL_OPERATION),
        (r'\bDROP\s+(TABLE|INDEX|VIEW|DATABASE|SCHEMA|FUNCTION|PROCEDURE|TRIGGER)\b', SafetyViolationType.DDL_OPERATION),
        (r'\bALTER\s+(TABLE|INDEX|VIEW|DATABASE|SCHEMA)\b', SafetyViolationType.DDL_OPERATION),
        (r'\bTRUNCATE\s+TABLE\b', SafetyViolationType.DDL_OPERATION),
        (r'\bRENAME\s+TABLE\b', SafetyViolationType.DDL_OPERATION),
    ]

    # Dangerous function patterns
    DANGEROUS_PATTERNS = [
        (r'\bLOAD_FILE\s*\(', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bINTO\s+OUTFILE\b', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bINTO\s+DUMPFILE\b', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bEXEC\s*\(', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bEXECUTE\s*\(', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bxp_\w+', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bsp_\w+', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bDBMS_\w+', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bUTL_\w+', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bpg_read_file\b', SafetyViolationType.DANGEROUS_FUNCTION),
        (r'\bpg_write_file\b', SafetyViolationType.DANGEROUS_FUNCTION),
    ]

    # System table patterns
    SYSTEM_TABLE_PATTERNS = [
        (r'\binformation_schema\.\w+', SafetyViolationType.SYSTEM_TABLE_ACCESS),
        (r'\bpg_catalog\.\w+', SafetyViolationType.SYSTEM_TABLE_ACCESS),
        (r'\bmysql\.\w+', SafetyViolationType.SYSTEM_TABLE_ACCESS),
        (r'\bsys\.\w+', SafetyViolationType.SYSTEM_TABLE_ACCESS),
        (r'\bmaster\.\.', SafetyViolationType.SYSTEM_TABLE_ACCESS),
    ]

    # Injection risk patterns
    INJECTION_PATTERNS = [
        (r';\s*--', SafetyViolationType.COMMENT_INJECTION),
        (r'/\*.*\*/', SafetyViolationType.COMMENT_INJECTION),
        (r'\bUNION\s+ALL\s+SELECT\b.*\bFROM\s+information_schema\b', SafetyViolationType.UNION_INJECTION),
        (r"'\s*OR\s+'?\d+'?\s*=\s*'?\d+'?", SafetyViolationType.INJECTION_RISK),
        (r'"\s*OR\s+"?\d+"?\s*=\s*"?\d+"?', SafetyViolationType.INJECTION_RISK),
    ]

    def __init__(self):
        super().__init__("query_safety")

    @property
    def input_schema(self) -> Type[SafetyCheckInput]:
        return SafetyCheckInput

    @property
    def output_schema(self) -> Type[SafetyCheckOutput]:
        return SafetyCheckOutput

    async def _execute(self, input_data: SafetyCheckInput) -> SafetyCheckOutput:
        """Validate SQL query for safety."""
        sql = input_data.sql_query
        violations = []
        checks_performed = []
        modifications = []

        # Check for multiple statements
        checks_performed.append("multiple_statements")
        if self._has_multiple_statements(sql):
            violations.append(SafetyViolation(
                violation_type=SafetyViolationType.MULTIPLE_STATEMENTS,
                severity=SafetySeverity.CRITICAL,
                description="Multiple SQL statements detected. Only single statements are allowed.",
            ))

        # Check for write operations
        checks_performed.append("write_operations")
        for pattern, violation_type in self.WRITE_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                violations.append(SafetyViolation(
                    violation_type=violation_type,
                    severity=SafetySeverity.CRITICAL,
                    description=f"Write operation detected: {pattern}",
                ))

        # Check for DDL operations
        checks_performed.append("ddl_operations")
        for pattern, violation_type in self.DDL_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                violations.append(SafetyViolation(
                    violation_type=violation_type,
                    severity=SafetySeverity.CRITICAL,
                    description=f"DDL operation detected: {pattern}",
                ))

        # Check for dangerous functions
        checks_performed.append("dangerous_functions")
        for pattern, violation_type in self.DANGEROUS_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                violations.append(SafetyViolation(
                    violation_type=violation_type,
                    severity=SafetySeverity.CRITICAL,
                    description=f"Dangerous function detected: {pattern}",
                ))

        # Check for system table access (warning, not blocking)
        checks_performed.append("system_tables")
        for pattern, violation_type in self.SYSTEM_TABLE_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                violations.append(SafetyViolation(
                    violation_type=violation_type,
                    severity=SafetySeverity.MEDIUM,
                    description=f"System table access detected: {pattern}",
                ))

        # Check for injection patterns
        checks_performed.append("injection_patterns")
        for pattern, violation_type in self.INJECTION_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                violations.append(SafetyViolation(
                    violation_type=violation_type,
                    severity=SafetySeverity.HIGH,
                    description=f"Potential injection pattern detected: {pattern}",
                ))

        # Check for LIMIT clause
        checks_performed.append("row_limit")
        modified_sql = sql
        if not self._has_limit(sql, input_data.dialect):
            if self._is_select_query(sql):
                violations.append(SafetyViolation(
                    violation_type=SafetyViolationType.EXCESSIVE_ROWS,
                    severity=SafetySeverity.LOW,
                    description="No LIMIT clause found. Adding default limit.",
                    suggestion=f"Add LIMIT {input_data.max_allowed_rows}",
                ))
                modified_sql = self._add_limit(sql, input_data.max_allowed_rows, input_data.dialect)
                modifications.append(f"Added LIMIT {input_data.max_allowed_rows}")

        # Check for full table scan (no WHERE clause)
        checks_performed.append("full_table_scan")
        if not input_data.allow_full_table_scan and self._is_full_table_scan(sql):
            violations.append(SafetyViolation(
                violation_type=SafetyViolationType.FULL_TABLE_SCAN,
                severity=SafetySeverity.MEDIUM,
                description="Query may perform a full table scan (no WHERE clause).",
                suggestion="Consider adding a WHERE clause to filter results.",
            ))

        # Determine verdict
        critical_violations = [v for v in violations if v.severity == SafetySeverity.CRITICAL]
        high_violations = [v for v in violations if v.severity == SafetySeverity.HIGH]

        if critical_violations:
            verdict = SafetyVerdict.REJECTED
            rejection_reason = "; ".join(v.description for v in critical_violations)
        elif high_violations:
            verdict = SafetyVerdict.REJECTED
            rejection_reason = "; ".join(v.description for v in high_violations)
        elif modifications:
            verdict = SafetyVerdict.MODIFIED
            rejection_reason = None
        else:
            verdict = SafetyVerdict.APPROVED
            rejection_reason = None

        # Calculate risk score
        risk_score = self._calculate_risk_score(violations)

        return SafetyCheckOutput(
            verdict=verdict,
            original_query=sql,
            modified_query=modified_sql if modifications else None,
            violations=violations,
            risk_score=risk_score,
            checks_performed=checks_performed,
            rejection_reason=rejection_reason,
            applied_modifications=modifications,
        )

    def _has_multiple_statements(self, sql: str) -> bool:
        """Check if SQL contains multiple statements."""
        # Remove string literals and comments
        cleaned = re.sub(r"'[^']*'", "", sql)
        cleaned = re.sub(r'"[^"]*"', "", cleaned)
        cleaned = re.sub(r'--.*$', "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r'/\*.*?\*/', "", cleaned, flags=re.DOTALL)

        # Count semicolons not at end
        cleaned = cleaned.strip().rstrip(";")
        return ";" in cleaned

    def _has_limit(self, sql: str, dialect: str) -> bool:
        """Check if SQL has a LIMIT clause."""
        sql_upper = sql.upper()
        if dialect == "mssql":
            return "TOP" in sql_upper or "OFFSET" in sql_upper
        return "LIMIT" in sql_upper or "FETCH" in sql_upper

    def _is_select_query(self, sql: str) -> bool:
        """Check if SQL is a SELECT query."""
        return sql.strip().upper().startswith("SELECT")

    def _add_limit(self, sql: str, limit: int, dialect: str) -> str:
        """Add LIMIT clause to SQL."""
        sql = sql.rstrip().rstrip(";")
        if dialect == "mssql":
            return sql.replace("SELECT", f"SELECT TOP {limit}", 1) + ";"
        return f"{sql} LIMIT {limit};"

    def _is_full_table_scan(self, sql: str) -> bool:
        """Check if query might do full table scan."""
        sql_upper = sql.upper()
        if not self._is_select_query(sql):
            return False
        # Simple heuristic: no WHERE clause
        return "WHERE" not in sql_upper and "JOIN" not in sql_upper

    def _calculate_risk_score(self, violations: list[SafetyViolation]) -> float:
        """Calculate overall risk score from violations."""
        if not violations:
            return 0.0

        severity_weights = {
            SafetySeverity.CRITICAL: 1.0,
            SafetySeverity.HIGH: 0.7,
            SafetySeverity.MEDIUM: 0.4,
            SafetySeverity.LOW: 0.1,
        }

        total_weight = sum(severity_weights[v.severity] for v in violations)
        return min(total_weight, 1.0)
