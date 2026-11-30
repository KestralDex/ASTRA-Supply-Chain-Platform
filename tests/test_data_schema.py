"""
Tests for ASTRA SQL DDL Schema and Provenance Verification.
Verifies that schema.sql adheres to PostgreSQL 16 + PostGIS syntax, defines all
required tables, and strictly enforces the execution_performed = FALSE invariant.
"""

import pytest

from src.data.schema import (
    EXPECTED_TABLES,
    load_sql_schema,
    parse_tables_from_ddl,
    validate_schema_ddl,
)
from src.utils.exceptions import DataValidationError


def test_sql_schema_file_loads():
    sql = load_sql_schema()
    assert len(sql) > 500
    assert "CREATE TABLE" in sql


def test_parse_tables_extracts_all_expected_tables():
    sql = load_sql_schema()
    tables = parse_tables_from_ddl(sql)
    assert EXPECTED_TABLES.issubset(tables)


def test_validate_schema_ddl_passes_on_canonical_schema():
    sql = load_sql_schema()
    assert validate_schema_ddl(sql) is True


def test_validate_schema_ddl_fails_if_table_missing():
    bad_sql = "CREATE TABLE supply_chain_nodes (id int); CREATE EXTENSION postgis;"
    with pytest.raises(DataValidationError, match="missing required tables"):
        validate_schema_ddl(bad_sql)


def test_validate_schema_ddl_fails_if_safety_invariant_violated():
    # Schema lacking execution_performed = FALSE check
    missing_invariant_sql = """
    CREATE TABLE supply_chain_nodes (id int);
    CREATE TABLE transport_lanes (id int);
    CREATE TABLE disruption_events (id int);
    CREATE TABLE active_shipments (id int);
    CREATE TABLE governance_review_ledger (id int);
    CREATE EXTENSION postgis;
    """
    with pytest.raises(DataValidationError, match="fails safety invariant"):
        validate_schema_ddl(missing_invariant_sql)
