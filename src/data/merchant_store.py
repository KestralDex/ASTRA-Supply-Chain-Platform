"""Tenant-isolated merchant CSV ingestion, deduplication, and query store.

Pipeline flow:
    source -> raw storage -> validation -> normalisation -> database -> API -> UI

Uses SQLite (default: data/interim/astra_merchant.db, overridable via
ASTRA_DB_PATH) with the canonical schema structure defined in sql/schema.sql.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import uuid
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from src.data.astra_explorer_data import (
    SENSITIVE,
    column_type,
    to_date,
    to_number,
)
from src.utils.exceptions import DataValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "interim" / "astra_merchant.db"
RAW_UPLOADS_DIR = PROJECT_ROOT / "data" / "raw" / "uploads"

ENTITY_PRIORITY: dict[str, int] = {
    "orders": 1,
    "products": 2,
    "suppliers": 3,
    "inventory": 4,
    "purchase_orders": 5,
    "shipments": 6,
    "facilities": 7,
    "other": 8,
}

ENTITY_LABELS: dict[str, str] = {
    "orders": "Orders",
    "products": "Products",
    "suppliers": "Suppliers",
    "inventory": "Inventory",
    "purchase_orders": "Purchase Orders",
    "shipments": "Shipments",
    "facilities": "Facilities",
    "other": "Other Merchant Data",
}

_ID_CANDIDATES = (
    "record_id",
    "order_id",
    "order id",
    "product_id",
    "product id",
    "sku",
    "supplier_id",
    "supplier id",
    "inventory_id",
    "po_id",
    "po_number",
    "purchase_order_id",
    "shipment_id",
    "facility_id",
    "node_id",
    "id",
)


def _get_db_path() -> Path:
    custom = os.getenv("ASTRA_DB_PATH")
    return Path(custom) if custom else DEFAULT_DB_PATH


def _get_uploads_dir() -> Path:
    custom = os.getenv("ASTRA_UPLOADS_DIR")
    return Path(custom) if custom else RAW_UPLOADS_DIR


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    db_path = _get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        _ensure_tables(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS merchant_datasets (
            tenant_id TEXT NOT NULL,
            dataset_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            entity_type TEXT NOT NULL DEFAULT 'other',
            origin TEXT NOT NULL DEFAULT 'MERCHANT',
            source TEXT NOT NULL,
            source_url TEXT,
            licence TEXT DEFAULT 'MERCHANT_OWNED',
            verification_status TEXT DEFAULT 'VERIFIED',
            collected_at TEXT NOT NULL,
            last_synced_at TEXT NOT NULL,
            date_column TEXT,
            date_min TEXT,
            date_max TEXT,
            record_count INTEGER NOT NULL DEFAULT 0,
            duplicate_rows INTEGER NOT NULL DEFAULT 0,
            completeness_pct REAL,
            columns_json TEXT NOT NULL DEFAULT '[]',
            hidden_sensitive_json TEXT NOT NULL DEFAULT '[]',
            raw_file_path TEXT,
            PRIMARY KEY (tenant_id, dataset_id)
        );

        CREATE TABLE IF NOT EXISTS merchant_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id TEXT NOT NULL,
            dataset_id TEXT NOT NULL,
            record_id TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            row_index INTEGER NOT NULL,
            observed_at TEXT,
            data_json TEXT NOT NULL,
            source TEXT NOT NULL,
            source_url TEXT,
            collected_at TEXT NOT NULL,
            licence TEXT DEFAULT 'MERCHANT_OWNED',
            verification_status TEXT DEFAULT 'VERIFIED',
            FOREIGN KEY (tenant_id, dataset_id)
                REFERENCES merchant_datasets(tenant_id, dataset_id) ON DELETE CASCADE,
            UNIQUE (tenant_id, dataset_id, content_hash)
        );

        CREATE INDEX IF NOT EXISTS idx_merchant_records_tenant_ds
            ON merchant_records(tenant_id, dataset_id);

        CREATE TABLE IF NOT EXISTS ingestion_sync_logs (
            sync_id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            dataset_id TEXT NOT NULL,
            source TEXT NOT NULL,
            status TEXT NOT NULL,
            rows_received INTEGER NOT NULL DEFAULT 0,
            rows_inserted INTEGER NOT NULL DEFAULT 0,
            rows_deduplicated INTEGER NOT NULL DEFAULT 0,
            rows_rejected INTEGER NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            finished_at TEXT NOT NULL,
            error_detail TEXT
        );
        """
    )


def resolve_tenant_id(claims: dict[str, Any]) -> str:
    """Derive a stable, isolated tenant identifier from authenticated claims."""
    org = str(claims.get("organization") or "").strip().lower()
    if org:
        slug = re.sub(r"[^a-z0-9_-]+", "-", org).strip("-")
        if slug:
            return f"org:{slug}"
    sub = str(claims.get("sub") or claims.get("user_id") or "").strip()
    if not sub:
        raise ValueError("Authenticated user claims missing tenant identity.")
    return f"user:{sub}"


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip()).strip("_").lower()
    return cleaned or f"dataset_{uuid.uuid4().hex[:8]}"


def infer_entity_type(filename: str, columns: list[str]) -> str:
    """Infer merchant entity type from filename or column names."""
    name_l = filename.lower()
    cols_l = " ".join(c.lower() for c in columns)
    checks = [
        ("purchase_orders", ("purchase_order", "purchase order", "po_id", "po_number")),
        ("orders", ("order", "order_id", "sales")),
        ("products", ("product", "sku", "catalog", "item_code")),
        ("suppliers", ("supplier", "vendor", "manufacturer")),
        ("inventory", ("inventory", "stock", "on_hand", "reorder")),
        ("shipments", ("shipment", "tracking", "carrier", "waybill", "freight")),
        ("facilities", ("facility", "warehouse", "plant", "depot", "port")),
    ]
    for entity, keywords in checks:
        if any(kw in name_l for kw in keywords):
            return entity
    for entity, keywords in checks:
        if any(kw in cols_l for kw in keywords):
            return entity
    return "other"


def _decode_csv_bytes(raw_bytes: bytes, filename: str) -> tuple[list[str], list[dict[str, str]]]:
    if not raw_bytes or not raw_bytes.strip():
        raise DataValidationError(f"Uploaded file '{filename}' is empty.")

    last_err: Exception | None = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            reader = csv.DictReader(io.StringIO(text))
            fieldnames = list(reader.fieldnames or [])
            if not fieldnames:
                raise DataValidationError(f"Uploaded file '{filename}' has no header columns.")
            if len(fieldnames) != len(set(fieldnames)):
                raise DataValidationError(f"Uploaded file '{filename}' contains duplicate column names.")
            rows = [
                {k: (v or "").strip() for k, v in row.items() if k is not None}
                for row in reader
            ]
            if not rows:
                raise DataValidationError(f"Uploaded file '{filename}' contains zero data rows.")
            return fieldnames, rows
        except UnicodeDecodeError as exc:
            last_err = exc
            continue
    raise DataValidationError(f"Could not decode '{filename}' as UTF-8 or Latin-1: {last_err}")


def _extract_record_id(row: dict[str, str], content_hash: str) -> str:
    lower_map = {k.lower(): v for k, v in row.items()}
    for cand in _ID_CANDIDATES:
        val = lower_map.get(cand)
        if val:
            return val[:120]
    return f"rec-{content_hash[:12]}"


def ingest_merchant_csv(
    *,
    tenant_id: str,
    filename: str,
    raw_bytes: bytes,
    title: str | None = None,
    entity_type: str | None = None,
    source: str | None = None,
    source_url: str | None = None,
    licence: str | None = None,
    date_column: str | None = None,
) -> dict[str, Any]:
    """Ingest a merchant CSV through raw storage -> validation -> normalisation -> DB."""
    if not filename.lower().endswith(".csv"):
        raise DataValidationError("Only .csv files are supported for upload.")

    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sync_id = f"SYNC-{uuid.uuid4().hex[:10].upper()}"
    stem = Path(filename).stem
    dataset_id = _slugify(stem)

    # 1. Raw storage
    raw_hash = hashlib.sha256(raw_bytes).hexdigest()
    tenant_slug = _slugify(tenant_id)
    raw_dir = _get_uploads_dir() / tenant_slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = raw_dir / f"{dataset_id}_{raw_hash[:12]}.csv"
    raw_path.write_bytes(raw_bytes)

    # 2. Validation
    try:
        raw_columns, raw_rows = _decode_csv_bytes(raw_bytes, filename)
    except DataValidationError as exc:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_sync_logs
                (sync_id, tenant_id, dataset_id, source, status, rows_received,
                 rows_inserted, rows_deduplicated, rows_rejected, started_at, finished_at, error_detail)
                VALUES (?, ?, ?, ?, 'FAILED', 0, 0, 0, 0, ?, ?, ?)
                """,
                (
                    sync_id,
                    tenant_id,
                    dataset_id,
                    source or f"CSV Upload ({filename})",
                    started_at,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    str(exc),
                ),
            )
        raise

    # 3. Normalisation & PII redaction
    hidden_cols = [c for c in raw_columns if SENSITIVE.search(c)]
    visible_cols = [c for c in raw_columns if c not in hidden_cols]
    if not visible_cols:
        raise DataValidationError("All columns in uploaded CSV were classified as sensitive PII.")

    resolved_entity = (
        entity_type.strip().lower()
        if entity_type and entity_type.strip().lower() in ENTITY_PRIORITY
        else infer_entity_type(filename, visible_cols)
    )
    resolved_source = (source or f"Merchant CSV Upload ({filename})").strip()
    resolved_licence = (licence or "MERCHANT_OWNED").strip()
    resolved_title = (title or stem.replace("_", " ").title()).strip()

    normalized_rows = [{c: r.get(c, "") for c in visible_cols} for r in raw_rows]
    col_types = {c: column_type(c, [r[c] for r in normalized_rows]) for c in visible_cols}
    resolved_date_col = (
        date_column
        if date_column and date_column in visible_cols
        else next((c for c in visible_cols if col_types[c] == "date"), None)
    )

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # 4. Database upsert + deduplication
    with _connect() as conn:
        existing_ds = conn.execute(
            "SELECT collected_at FROM merchant_datasets WHERE tenant_id = ? AND dataset_id = ?",
            (tenant_id, dataset_id),
        ).fetchone()
        collected_at = existing_ds["collected_at"] if existing_ds else now_iso

        conn.execute(
            """
            INSERT INTO merchant_datasets (
                tenant_id, dataset_id, title, description, entity_type, origin,
                source, source_url, licence, verification_status,
                collected_at, last_synced_at, date_column, raw_file_path
            ) VALUES (?, ?, ?, ?, ?, 'MERCHANT', ?, ?, ?, 'VERIFIED', ?, ?, ?, ?)
            ON CONFLICT(tenant_id, dataset_id) DO UPDATE SET
                title = excluded.title,
                entity_type = excluded.entity_type,
                source = excluded.source,
                source_url = excluded.source_url,
                licence = excluded.licence,
                last_synced_at = excluded.last_synced_at,
                date_column = COALESCE(excluded.date_column, merchant_datasets.date_column),
                raw_file_path = excluded.raw_file_path
            """,
            (
                tenant_id,
                dataset_id,
                resolved_title,
                f"Merchant {ENTITY_LABELS.get(resolved_entity, 'Data')} uploaded from {filename}.",
                resolved_entity,
                resolved_source,
                source_url,
                resolved_licence,
                collected_at,
                now_iso,
                resolved_date_col,
                str(raw_path),
            ),
        )

        # Current max row_index for incremental appends
        max_idx_row = conn.execute(
            "SELECT COALESCE(MAX(row_index), 1) AS max_idx FROM merchant_records WHERE tenant_id = ? AND dataset_id = ?",
            (tenant_id, dataset_id),
        ).fetchone()
        next_idx = int(max_idx_row["max_idx"]) + 1

        rows_inserted = 0
        rows_deduplicated = 0
        for row in normalized_rows:
            canonical = json.dumps(row, sort_keys=True, ensure_ascii=False)
            content_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            record_id = _extract_record_id(row, content_hash)
            observed = None
            if resolved_date_col and row.get(resolved_date_col):
                parsed = to_date(row[resolved_date_col])
                observed = parsed.isoformat() if parsed else row[resolved_date_col]

            cur = conn.execute(
                """
                INSERT OR IGNORE INTO merchant_records (
                    tenant_id, dataset_id, record_id, content_hash, row_index,
                    observed_at, data_json, source, source_url, collected_at,
                    licence, verification_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'VERIFIED')
                """,
                (
                    tenant_id,
                    dataset_id,
                    record_id,
                    content_hash,
                    next_idx,
                    observed,
                    canonical,
                    resolved_source,
                    source_url,
                    now_iso,
                    resolved_licence,
                ),
            )
            if cur.rowcount > 0:
                rows_inserted += 1
                next_idx += 1
            else:
                rows_deduplicated += 1

        # Recompute dataset-level metrics from stored records
        stored_rows = [
            json.loads(r["data_json"])
            for r in conn.execute(
                "SELECT data_json FROM merchant_records WHERE tenant_id = ? AND dataset_id = ? ORDER BY row_index ASC",
                (tenant_id, dataset_id),
            ).fetchall()
        ]
        stored_types = {c: column_type(c, [r.get(c, "") for r in stored_rows]) for c in visible_cols}
        cols_meta = [
            {
                "name": c,
                "type": stored_types[c],
                "missing": sum(1 for r in stored_rows if r.get(c, "") == ""),
            }
            for c in visible_cols
        ]
        total_cells = len(stored_rows) * len(visible_cols)
        filled_cells = sum(1 for r in stored_rows for c in visible_cols if r.get(c, "") != "")
        completeness_pct = round(100.0 * filled_cells / total_cells, 2) if total_cells else None

        dates = (
            sorted(filter(None, (to_date(r.get(resolved_date_col, "")) for r in stored_rows)))
            if resolved_date_col
            else []
        )
        date_min = dates[0].isoformat() if dates else None
        date_max = dates[-1].isoformat() if dates else None

        # Track duplicate_rows as total deduplicated attempts observed
        prev_dupes_row = conn.execute(
            "SELECT duplicate_rows FROM merchant_datasets WHERE tenant_id = ? AND dataset_id = ?",
            (tenant_id, dataset_id),
        ).fetchone()
        total_dupes = int(prev_dupes_row["duplicate_rows"] or 0) + rows_deduplicated

        conn.execute(
            """
            UPDATE merchant_datasets
            SET record_count = ?, duplicate_rows = ?, completeness_pct = ?,
                date_min = ?, date_max = ?, columns_json = ?, hidden_sensitive_json = ?
            WHERE tenant_id = ? AND dataset_id = ?
            """,
            (
                len(stored_rows),
                total_dupes,
                completeness_pct,
                date_min,
                date_max,
                json.dumps(cols_meta),
                json.dumps(hidden_cols),
                tenant_id,
                dataset_id,
            ),
        )

        finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        conn.execute(
            """
            INSERT INTO ingestion_sync_logs (
                sync_id, tenant_id, dataset_id, source, status,
                rows_received, rows_inserted, rows_deduplicated, rows_rejected,
                started_at, finished_at, error_detail
            ) VALUES (?, ?, ?, ?, 'SUCCESS', ?, ?, ?, 0, ?, ?, NULL)
            """,
            (
                sync_id,
                tenant_id,
                dataset_id,
                resolved_source,
                len(normalized_rows),
                rows_inserted,
                rows_deduplicated,
                started_at,
                finished_at,
            ),
        )

    profile = get_merchant_profile(tenant_id, dataset_id)
    return {
        "sync_id": sync_id,
        "dataset_id": dataset_id,
        "entity_type": resolved_entity,
        "rows_received": len(normalized_rows),
        "rows_inserted": rows_inserted,
        "rows_deduplicated": rows_deduplicated,
        "profile": profile,
    }


def _row_to_profile(row: sqlite3.Row) -> dict[str, Any]:
    cols = json.loads(row["columns_json"] or "[]")
    hidden = json.loads(row["hidden_sensitive_json"] or "[]")
    entity_type = row["entity_type"] or "other"
    return {
        "id": row["dataset_id"],
        "title": row["title"],
        "description": row["description"],
        "category": ENTITY_LABELS.get(entity_type, "Merchant Data"),
        "entity_type": entity_type,
        "priority": ENTITY_PRIORITY.get(entity_type, 8),
        "origin": row["origin"],
        "status": row["verification_status"],
        "record_count": int(row["record_count"]),
        "columns": cols,
        "hidden_sensitive_columns": hidden,
        "dimensions": [c["name"] for c in cols if c["type"] in ("text", "date")],
        "measures": [c["name"] for c in cols if c["type"] == "number"],
        "observation_period": (
            [row["date_min"], row["date_max"]]
            if row["date_min"] and row["date_max"]
            else None
        ),
        "quality": {
            "completeness_pct": row["completeness_pct"],
            "duplicate_rows": int(row["duplicate_rows"]),
        },
        "provenance": {
            "source": row["source"],
            "source_url": row["source_url"],
            "file": Path(row["raw_file_path"]).name if row["raw_file_path"] else f"{row['dataset_id']}.csv",
            "version": "1.0",
            "collected_at": row["collected_at"],
            "last_updated": row["last_synced_at"],
            "licence": row["licence"],
            "tenant": row["tenant_id"],
            "transformations": [
                "Validated CSV structure and header",
                "Sensitive PII columns redacted",
                "SHA-256 content-hash deduplication enforced",
            ],
        },
        "scenario_lab_ready": int(row["record_count"]) > 0,
    }


def list_merchant_profiles(tenant_id: str) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM merchant_datasets WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchall()
    profiles = [_row_to_profile(r) for r in rows]
    profiles.sort(key=lambda p: (p.get("priority", 99), p["title"]))
    return profiles


def get_merchant_profile(tenant_id: str, dataset_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM merchant_datasets WHERE tenant_id = ? AND dataset_id = ?",
            (tenant_id, dataset_id),
        ).fetchone()
    return _row_to_profile(row) if row else None


def _load_filtered_merchant_rows(
    tenant_id: str,
    dataset_id: str,
    *,
    filters: dict[str, str] | None = None,
    search: str = "",
    start: str | None = None,
    end: str | None = None,
) -> tuple[dict[str, Any], list[tuple[sqlite3.Row, dict[str, str]]]]:
    with _connect() as conn:
        ds_row = conn.execute(
            "SELECT * FROM merchant_datasets WHERE tenant_id = ? AND dataset_id = ?",
            (tenant_id, dataset_id),
        ).fetchone()
        if not ds_row:
            raise KeyError(dataset_id)
        rec_rows = conn.execute(
            """
            SELECT * FROM merchant_records
            WHERE tenant_id = ? AND dataset_id = ?
            ORDER BY row_index ASC
            """,
            (tenant_id, dataset_id),
        ).fetchall()

    profile = _row_to_profile(ds_row)
    date_col = ds_row["date_column"]
    needle = search.lower().strip()
    out: list[tuple[sqlite3.Row, dict[str, str]]] = []
    for rec in rec_rows:
        values: dict[str, str] = json.loads(rec["data_json"])
        if any(values.get(c, "") != v for c, v in (filters or {}).items()):
            continue
        if needle and not any(needle in str(v).lower() for v in values.values()):
            continue
        if (start or end) and date_col:
            when = to_date(values.get(date_col, ""))
            if not when or (start and when.isoformat() < start) or (end and when.isoformat() > end):
                continue
        out.append((rec, values))
    return profile, out


def query_merchant_records(
    tenant_id: str,
    dataset_id: str,
    *,
    page: int = 1,
    size: int = 25,
    sort: str | None = None,
    descending: bool = False,
    filters: dict[str, str] | None = None,
    search: str = "",
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    profile, matched = _load_filtered_merchant_rows(
        tenant_id, dataset_id, filters=filters, search=search, start=start, end=end
    )
    col_types = {c["name"]: c["type"] for c in profile["columns"]}
    if sort and sort in col_types:
        convert = {"number": to_number, "date": to_date}.get(col_types[sort], str.lower)
        present = [pair for pair in matched if pair[1].get(sort, "") != ""]
        present.sort(key=lambda pair: convert(pair[1][sort]), reverse=descending)
        matched = present + [pair for pair in matched if pair[1].get(sort, "") == ""]

    page, size = max(page, 1), min(max(size, 1), 200)
    slice_rows = matched[(page - 1) * size : page * size]
    return {
        "total": len(matched),
        "page": page,
        "size": size,
        "rows": [
            {
                "values": vals,
                "provenance": {
                    "file": profile["provenance"]["file"],
                    "line": int(rec["row_index"]),
                    "origin": "MERCHANT",
                    "record_id": rec["record_id"],
                    "source": rec["source"],
                    "source_url": rec["source_url"],
                    "collected_at": rec["collected_at"],
                    "observed_at": rec["observed_at"],
                    "licence": rec["licence"],
                    "verification_status": rec["verification_status"],
                },
            }
            for rec, vals in slice_rows
        ],
    }


def aggregate_merchant_records(
    tenant_id: str,
    dataset_id: str,
    *,
    dimension: str,
    measure: str | None = None,
    how: str = "count",
    limit: int = 20,
    filters: dict[str, str] | None = None,
    search: str = "",
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    profile, matched = _load_filtered_merchant_rows(
        tenant_id, dataset_id, filters=filters, search=search, start=start, end=end
    )
    col_types = {c["name"]: c["type"] for c in profile["columns"]}
    if dimension not in col_types:
        raise ValueError(f"unknown dimension: {dimension}")
    if how not in ("count", "sum", "avg", "min", "max"):
        raise ValueError(f"unknown aggregation: {how}")
    if how != "count" and col_types.get(measure or "") != "number":
        raise ValueError("this aggregation needs a numeric measure")

    groups: dict[str, list[float]] = defaultdict(list)
    for _, vals in matched:
        value = 1.0 if how == "count" else to_number(vals.get(measure or ""))
        if value is not None:
            groups[vals.get(dimension) or "(missing)"].append(value)

    reducers = {
        "count": len,
        "sum": sum,
        "avg": lambda v: sum(v) / len(v),
        "min": min,
        "max": max,
    }
    fn = reducers[how]
    series = [{"label": k, "value": round(float(fn(v)), 4)} for k, v in groups.items()]
    if col_types[dimension] == "date":
        series.sort(key=lambda s: to_date(s["label"]) or date.min)
        series = series[-limit:]
    else:
        series.sort(key=lambda s: -s["value"])
        series = series[:limit]
    return {
        "dimension": dimension,
        "measure": measure,
        "aggregation": how,
        "status": "DERIVED",
        "series": series,
    }


def list_sync_logs(tenant_id: str, limit: int = 20) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM ingestion_sync_logs
            WHERE tenant_id = ?
            ORDER BY started_at DESC, rowid DESC
            LIMIT ?
            """,
            (tenant_id, max(1, min(limit, 100))),
        ).fetchall()
    return [dict(r) for r in rows]
