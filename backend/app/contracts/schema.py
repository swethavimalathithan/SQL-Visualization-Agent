"""
Schema discovery contract schemas.
"""

from typing import Optional

from pydantic import BaseModel, Field


class ColumnMetadata(BaseModel):
    """Metadata for a database column."""

    name: str
    data_type: str
    is_nullable: bool
    is_primary_key: bool
    is_foreign_key: bool
    references: Optional[str] = None  # "schema.table.column" format
    default_value: Optional[str] = None
    sample_values: Optional[list[str]] = None  # Sanitized sample values


class IndexMetadata(BaseModel):
    """Metadata for a database index."""

    name: str
    columns: list[str]
    is_unique: bool
    is_primary: bool


class TableMetadata(BaseModel):
    """Metadata for a database table."""

    schema_name: str
    table_name: str
    columns: list[ColumnMetadata]
    row_count_estimate: Optional[int] = None
    indexes: list[IndexMetadata] = Field(default_factory=list)
    table_type: str = "table"  # "table" or "view"


class ForeignKeyRelation(BaseModel):
    """Foreign key relationship between tables."""

    from_schema: str
    from_table: str
    from_column: str
    to_schema: str
    to_table: str
    to_column: str
    constraint_name: str


class SchemaDiscoveryInput(BaseModel):
    """Input for schema discovery agent."""

    connection_id: str
    include_views: bool = False
    schema_filter: Optional[list[str]] = None  # Limit to specific schemas
    table_filter: Optional[list[str]] = None  # Limit to specific tables
    sample_data: bool = False  # Include sample values
    max_sample_rows: int = Field(default=5, ge=1, le=10)


class SchemaDiscoveryOutput(BaseModel):
    """Output from schema discovery agent."""

    tables: list[TableMetadata]
    relationships: list[ForeignKeyRelation]
    dialect: str
    total_tables: int
    total_columns: int
    schemas_discovered: list[str]

    def get_table(self, schema: str, table: str) -> Optional[TableMetadata]:
        """Get a specific table by schema and name."""
        for t in self.tables:
            if t.schema_name == schema and t.table_name == table:
                return t
        return None

    def get_table_names(self) -> list[str]:
        """Get all table names as 'schema.table' format."""
        return [f"{t.schema_name}.{t.table_name}" for t in self.tables]

    def to_context_string(self) -> str:
        """Convert schema to a string format suitable for LLM context."""
        lines = ["DATABASE SCHEMA:", ""]

        for table in self.tables:
            lines.append(f"Table: {table.schema_name}.{table.table_name}")
            if table.row_count_estimate:
                lines.append(f"  Estimated rows: {table.row_count_estimate:,}")

            lines.append("  Columns:")
            for col in table.columns:
                pk = " [PK]" if col.is_primary_key else ""
                fk = f" [FK -> {col.references}]" if col.is_foreign_key else ""
                nullable = " NULL" if col.is_nullable else " NOT NULL"
                lines.append(f"    - {col.name}: {col.data_type}{pk}{fk}{nullable}")

            lines.append("")

        if self.relationships:
            lines.append("RELATIONSHIPS:")
            for rel in self.relationships:
                lines.append(
                    f"  {rel.from_schema}.{rel.from_table}.{rel.from_column} -> "
                    f"{rel.to_schema}.{rel.to_table}.{rel.to_column}"
                )
            lines.append("")

        return "\n".join(lines)
