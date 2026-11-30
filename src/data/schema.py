"""
ASTRA Data Schema & Provenance Manager.

Provides relational schema validation, SQL DDL verification, and entity serialization
for the PostgreSQL/PostGIS persistence layer.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from src.utils.exceptions import DataValidationError
from src.utils.logger import get_logger

logger = get_logger(__name__)

ROOT_DIR = Path(__file__).resolve().parents[2]
SQL_SCHEMA_PATH = ROOT_DIR / "sql" / "schema.sql"

EXPECTED_TABLES = {
    "supply_chain_nodes",
    "transport_lanes",
    "disruption_events",
    "active_shipments",
    "governance_review_ledger",
}


def load_sql_schema(schema_path: Path | None = None) -> str:
    """Reads the canonical PostgreSQL + PostGIS DDL schema file."""
    path = schema_path or SQL_SCHEMA_PATH
    if not path.is_file():
        raise FileNotFoundError(f"SQL schema file not found at {path}")
    return path.read_text(encoding="utf-8")


def parse_tables_from_ddl(sql_content: str) -> set[str]:
    """Extracts table names created by CREATE TABLE statements in the DDL."""
    pattern = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z_][a-zA-Z0-9_]*)", re.IGNORECASE)
    matches = pattern.findall(sql_content)
    return set(matches)


def validate_schema_ddl(sql_content: str) -> bool:
    """
    Validates that the canonical SQL schema contains all required tables
    and adheres to the strict safety invariants (e.g. execution_performed = FALSE).
    """
    tables = parse_tables_from_ddl(sql_content)
    missing = EXPECTED_TABLES - tables
    if missing:
        raise DataValidationError(f"Schema is missing required tables: {missing}")

    # Verify strict safety boundary in schema DDL
    if "execution_performed = FALSE" not in sql_content and "CHECK (execution_performed = FALSE)" not in sql_content:
        raise DataValidationError(
            "Schema fails safety invariant: governance_review_ledger must enforce execution_performed = FALSE"
        )

    # Verify PostGIS extension declaration
    if "CREATE EXTENSION IF NOT EXISTS \"postgis\"" not in sql_content and "postgis" not in sql_content.lower():
        raise DataValidationError("Schema is missing PostGIS extension declaration.")

    return True
