"""
Schema Discovery Agent - Inspects database schema and extracts metadata.
"""

from typing import Any, Type

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.agents.base import BaseAgent
from app.contracts.schema import (
    ColumnMetadata,
    ForeignKeyRelation,
    IndexMetadata,
    SchemaDiscoveryInput,
    SchemaDiscoveryOutput,
    TableMetadata,
)
from app.core.database import get_pool_manager
from app.core.logging import get_logger

logger = get_logger(__name__)


class SchemaDiscoveryAgent(BaseAgent[SchemaDiscoveryInput, SchemaDiscoveryOutput]):
    """
    Agent responsible for discovering database schema.

    Extracts:
    - Tables and views
    - Columns with data types
    - Primary and foreign keys
    - Indexes
    - Relationships between tables
    - Optional: sample data
    """

    def __init__(self):
        super().__init__("schema_discovery")
        self._pool_manager = get_pool_manager()

    @property
    def input_schema(self) -> Type[SchemaDiscoveryInput]:
        return SchemaDiscoveryInput

    @property
    def output_schema(self) -> Type[SchemaDiscoveryOutput]:
        return SchemaDiscoveryOutput

    async def _execute(self, input_data: SchemaDiscoveryInput) -> SchemaDiscoveryOutput:
        """Discover schema for the given connection."""
        # Get engine from pool manager (assumes connection URL is already set up)
        # In practice, we need to get the engine that was already created
        engine = self._pool_manager._pools.get(input_data.connection_id)
        if not engine:
            raise ValueError(f"No connection found for ID: {input_data.connection_id}")

        dialect = engine.dialect.name

        # Use run_sync for synchronous inspection
        async with engine.connect() as conn:
            tables = await self._discover_tables(
                conn,
                dialect,
                input_data.schema_filter,
                input_data.table_filter,
                input_data.include_views,
            )

            relationships = await self._discover_relationships(conn, dialect, tables)

            if input_data.sample_data:
                tables = await self._add_sample_data(
                    conn, tables, input_data.max_sample_rows
                )

        total_columns = sum(len(t.columns) for t in tables)
        schemas = list(set(t.schema_name for t in tables))

        return SchemaDiscoveryOutput(
            tables=tables,
            relationships=relationships,
            dialect=dialect,
            total_tables=len(tables),
            total_columns=total_columns,
            schemas_discovered=schemas,
        )

    async def _discover_tables(
        self,
        conn,
        dialect: str,
        schema_filter: list[str] | None,
        table_filter: list[str] | None,
        include_views: bool,
    ) -> list[TableMetadata]:
        """Discover all tables and their columns."""
        tables = []

        # Get table list based on dialect
        if dialect == "postgresql":
            tables = await self._discover_postgres_tables(
                conn, schema_filter, table_filter, include_views
            )
        elif dialect == "mysql":
            tables = await self._discover_mysql_tables(
                conn, schema_filter, table_filter, include_views
            )
        elif dialect == "sqlite":
            tables = await self._discover_sqlite_tables(
                conn, table_filter, include_views
            )
        else:
            # Generic fallback using SQLAlchemy inspect
            tables = await self._discover_generic_tables(
                conn, schema_filter, table_filter, include_views
            )

        return tables

    async def _discover_postgres_tables(
        self,
        conn,
        schema_filter: list[str] | None,
        table_filter: list[str] | None,
        include_views: bool,
    ) -> list[TableMetadata]:
        """Discover PostgreSQL tables."""
        tables = []

        # Query for tables
        table_types = "('BASE TABLE')"
        if include_views:
            table_types = "('BASE TABLE', 'VIEW')"

        schema_clause = ""
        if schema_filter:
            schemas = ", ".join(f"'{s}'" for s in schema_filter)
            schema_clause = f"AND table_schema IN ({schemas})"

        query = f"""
            SELECT table_schema, table_name, table_type
            FROM information_schema.tables
            WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
            AND table_type IN {table_types}
            {schema_clause}
            ORDER BY table_schema, table_name
        """

        result = await conn.execute(text(query))
        table_rows = result.fetchall()

        for row in table_rows:
            schema_name, table_name, table_type = row

            if table_filter and table_name not in table_filter:
                continue

            # Get columns
            columns = await self._get_postgres_columns(conn, schema_name, table_name)

            # Get indexes
            indexes = await self._get_postgres_indexes(conn, schema_name, table_name)

            # Get row count estimate
            count_query = f"""
                SELECT reltuples::bigint
                FROM pg_class
                WHERE relname = '{table_name}'
                AND relnamespace = (SELECT oid FROM pg_namespace WHERE nspname = '{schema_name}')
            """
            count_result = await conn.execute(text(count_query))
            row_count = count_result.scalar()

            tables.append(TableMetadata(
                schema_name=schema_name,
                table_name=table_name,
                columns=columns,
                row_count_estimate=row_count if row_count and row_count > 0 else None,
                indexes=indexes,
                table_type="view" if table_type == "VIEW" else "table",
            ))

        return tables

    async def _get_postgres_columns(
        self, conn, schema_name: str, table_name: str
    ) -> list[ColumnMetadata]:
        """Get columns for a PostgreSQL table."""
        query = f"""
            SELECT
                c.column_name,
                c.data_type,
                c.is_nullable,
                c.column_default,
                CASE WHEN pk.column_name IS NOT NULL THEN true ELSE false END as is_pk,
                CASE WHEN fk.column_name IS NOT NULL THEN true ELSE false END as is_fk,
                fk.foreign_table_schema || '.' || fk.foreign_table_name || '.' || fk.foreign_column_name as references
            FROM information_schema.columns c
            LEFT JOIN (
                SELECT kcu.column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                    ON tc.constraint_name = kcu.constraint_name
                WHERE tc.table_schema = '{schema_name}'
                AND tc.table_name = '{table_name}'
                AND tc.constraint_type = 'PRIMARY KEY'
            ) pk ON c.column_name = pk.column_name
            LEFT JOIN (
                SELECT
                    kcu.column_name,
                    ccu.table_schema as foreign_table_schema,
                    ccu.table_name as foreign_table_name,
                    ccu.column_name as foreign_column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                    ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage ccu
                    ON tc.constraint_name = ccu.constraint_name
                WHERE tc.table_schema = '{schema_name}'
                AND tc.table_name = '{table_name}'
                AND tc.constraint_type = 'FOREIGN KEY'
            ) fk ON c.column_name = fk.column_name
            WHERE c.table_schema = '{schema_name}'
            AND c.table_name = '{table_name}'
            ORDER BY c.ordinal_position
        """

        result = await conn.execute(text(query))
        columns = []

        for row in result.fetchall():
            columns.append(ColumnMetadata(
                name=row[0],
                data_type=row[1],
                is_nullable=row[2] == "YES",
                default_value=row[3],
                is_primary_key=row[4],
                is_foreign_key=row[5],
                references=row[6],
            ))

        return columns

    async def _get_postgres_indexes(
        self, conn, schema_name: str, table_name: str
    ) -> list[IndexMetadata]:
        """Get indexes for a PostgreSQL table."""
        query = f"""
            SELECT
                i.relname as index_name,
                array_agg(a.attname ORDER BY array_position(ix.indkey, a.attnum)) as columns,
                ix.indisunique as is_unique,
                ix.indisprimary as is_primary
            FROM pg_class t
            JOIN pg_index ix ON t.oid = ix.indrelid
            JOIN pg_class i ON i.oid = ix.indexrelid
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey)
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE t.relname = '{table_name}'
            AND n.nspname = '{schema_name}'
            GROUP BY i.relname, ix.indisunique, ix.indisprimary
        """

        result = await conn.execute(text(query))
        indexes = []

        for row in result.fetchall():
            indexes.append(IndexMetadata(
                name=row[0],
                columns=row[1],
                is_unique=row[2],
                is_primary=row[3],
            ))

        return indexes

    async def _discover_mysql_tables(
        self,
        conn,
        schema_filter: list[str] | None,
        table_filter: list[str] | None,
        include_views: bool,
    ) -> list[TableMetadata]:
        """Discover MySQL tables."""
        tables = []

        table_types = "('BASE TABLE')"
        if include_views:
            table_types = "('BASE TABLE', 'VIEW')"

        schema_clause = ""
        if schema_filter:
            schemas = ", ".join(f"'{s}'" for s in schema_filter)
            schema_clause = f"AND table_schema IN ({schemas})"

        query = f"""
            SELECT table_schema, table_name, table_type, table_rows
            FROM information_schema.tables
            WHERE table_schema NOT IN ('mysql', 'information_schema', 'performance_schema', 'sys')
            AND table_type IN {table_types}
            {schema_clause}
            ORDER BY table_schema, table_name
        """

        result = await conn.execute(text(query))

        for row in result.fetchall():
            schema_name, table_name, table_type, row_count = row

            if table_filter and table_name not in table_filter:
                continue

            columns = await self._get_mysql_columns(conn, schema_name, table_name)

            tables.append(TableMetadata(
                schema_name=schema_name,
                table_name=table_name,
                columns=columns,
                row_count_estimate=row_count,
                indexes=[],
                table_type="view" if table_type == "VIEW" else "table",
            ))

        return tables

    async def _get_mysql_columns(
        self, conn, schema_name: str, table_name: str
    ) -> list[ColumnMetadata]:
        """Get columns for a MySQL table."""
        query = f"""
            SELECT
                column_name,
                data_type,
                is_nullable,
                column_default,
                column_key
            FROM information_schema.columns
            WHERE table_schema = '{schema_name}'
            AND table_name = '{table_name}'
            ORDER BY ordinal_position
        """

        result = await conn.execute(text(query))
        columns = []

        for row in result.fetchall():
            columns.append(ColumnMetadata(
                name=row[0],
                data_type=row[1],
                is_nullable=row[2] == "YES",
                default_value=row[3],
                is_primary_key=row[4] == "PRI",
                is_foreign_key=row[4] == "MUL",  # Simplified FK detection
                references=None,
            ))

        return columns

    async def _discover_sqlite_tables(
        self,
        conn,
        table_filter: list[str] | None,
        include_views: bool,
    ) -> list[TableMetadata]:
        """Discover SQLite tables."""
        tables = []

        type_clause = "type = 'table'"
        if include_views:
            type_clause = "type IN ('table', 'view')"

        query = f"""
            SELECT name, type
            FROM sqlite_master
            WHERE {type_clause}
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """

        result = await conn.execute(text(query))

        for row in result.fetchall():
            table_name, table_type = row

            if table_filter and table_name not in table_filter:
                continue

            columns = await self._get_sqlite_columns(conn, table_name)

            # Get row count
            count_result = await conn.execute(text(f"SELECT COUNT(*) FROM '{table_name}'"))
            row_count = count_result.scalar()

            tables.append(TableMetadata(
                schema_name="main",
                table_name=table_name,
                columns=columns,
                row_count_estimate=row_count,
                indexes=[],
                table_type="view" if table_type == "view" else "table",
            ))

        return tables

    async def _get_sqlite_columns(
        self, conn, table_name: str
    ) -> list[ColumnMetadata]:
        """Get columns for a SQLite table."""
        query = f"PRAGMA table_info('{table_name}')"
        result = await conn.execute(text(query))
        columns = []

        for row in result.fetchall():
            # cid, name, type, notnull, dflt_value, pk
            columns.append(ColumnMetadata(
                name=row[1],
                data_type=row[2] or "TEXT",
                is_nullable=row[3] == 0,
                default_value=row[4],
                is_primary_key=row[5] == 1,
                is_foreign_key=False,
                references=None,
            ))

        return columns

    async def _discover_generic_tables(
        self,
        conn,
        schema_filter: list[str] | None,
        table_filter: list[str] | None,
        include_views: bool,
    ) -> list[TableMetadata]:
        """Generic table discovery using SQLAlchemy inspect."""
        # This is a fallback - would need proper async implementation
        return []

    async def _discover_relationships(
        self,
        conn,
        dialect: str,
        tables: list[TableMetadata],
    ) -> list[ForeignKeyRelation]:
        """Discover foreign key relationships."""
        relationships = []

        for table in tables:
            for column in table.columns:
                if column.is_foreign_key and column.references:
                    parts = column.references.split(".")
                    if len(parts) == 3:
                        relationships.append(ForeignKeyRelation(
                            from_schema=table.schema_name,
                            from_table=table.table_name,
                            from_column=column.name,
                            to_schema=parts[0],
                            to_table=parts[1],
                            to_column=parts[2],
                            constraint_name=f"fk_{table.table_name}_{column.name}",
                        ))

        return relationships

    async def _add_sample_data(
        self,
        conn,
        tables: list[TableMetadata],
        max_rows: int,
    ) -> list[TableMetadata]:
        """Add sample data to column metadata."""
        for table in tables:
            for column in table.columns:
                try:
                    query = f"""
                        SELECT DISTINCT "{column.name}"
                        FROM "{table.schema_name}"."{table.table_name}"
                        WHERE "{column.name}" IS NOT NULL
                        LIMIT {max_rows}
                    """
                    result = await conn.execute(text(query))
                    samples = [str(row[0])[:100] for row in result.fetchall()]
                    column.sample_values = samples
                except Exception:
                    # Ignore errors for individual columns
                    pass

        return tables
