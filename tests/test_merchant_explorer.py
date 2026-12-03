"""Tests for Step 2: Tenant-isolated merchant CSV ingestion, deduplication, provenance, and Data Explorer."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.auth import create_session_token
from src.api.main import app


def _headers_for(user_id: str, org: str) -> dict[str, str]:
    token = create_session_token(
        {
            "user_id": user_id,
            "email": f"{user_id.lower()}@example.com",
            "full_name": f"User {user_id}",
            "organization": org,
            "role": "Operations Analyst",
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_merchant.db"
    uploads_dir = tmp_path / "uploads"
    monkeypatch.setenv("ASTRA_DB_PATH", str(db_path))
    monkeypatch.setenv("ASTRA_UPLOADS_DIR", str(uploads_dir))
    return db_path


def test_merchant_csv_upload_deduplication_provenance_and_pii_redaction(isolated_db):
    client = TestClient(app)
    headers = _headers_for("USR-A1", "Alpha Logistics")

    csv_body = (
        "order_id,order_date,product_name,quantity,unit_price,customer_email,password\n"
        "ORD-1001,2026-10-01,Hydraulic Valve,10,120.50,alice@alpha.com,s3cr3t\n"
        "ORD-1002,2026-10-02,Pressure Sensor,5,80.00,bob@alpha.com,p4ssw0rd\n"
    )

    # First upload via multipart/form-data
    resp1 = client.post(
        "/api/explorer/upload",
        headers=headers,
        files={"file": ("merchant_orders.csv", csv_body.encode("utf-8"), "text/csv")},
        data={"title": "Alpha Orders", "entity_type": "orders", "source": "Alpha ERP"},
    )
    assert resp1.status_code == 200
    body1 = resp1.json()
    assert body1["dataset_id"] == "merchant_orders"
    assert body1["entity_type"] == "orders"
    assert body1["rows_received"] == 2
    assert body1["rows_inserted"] == 2
    assert body1["rows_deduplicated"] == 0
    assert sorted(body1["profile"]["hidden_sensitive_columns"]) == ["customer_email", "password"]

    # Re-import identical CSV: must NOT create duplicates
    resp2 = client.post(
        "/api/explorer/upload",
        headers=headers,
        json={
            "filename": "merchant_orders.csv",
            "csv_content": csv_body,
            "entity_type": "orders",
            "source": "Alpha ERP",
        },
    )
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert body2["rows_received"] == 2
    assert body2["rows_inserted"] == 0
    assert body2["rows_deduplicated"] == 2

    # Explorer snapshot shows merchant dataset first + DataCo labelled DEMONSTRATION
    snap = client.get("/api/explorer", headers=headers).json()
    ds_by_id = {d["id"]: d for d in snap["datasets"]}
    assert "merchant_orders" in ds_by_id
    assert ds_by_id["merchant_orders"]["origin"] == "MERCHANT"
    assert ds_by_id["merchant_orders"]["record_count"] == 2
    assert ds_by_id["merchant_orders"]["observation_period"] == ["2026-10-01", "2026-10-02"]
    assert ds_by_id["DataCo_sample_100"]["origin"] == "DEMONSTRATION"

    # Records endpoint returns redacted rows with full provenance
    recs = client.get("/api/records?dataset=merchant_orders", headers=headers).json()
    assert recs["total"] == 2
    row0 = recs["rows"][0]
    assert "customer_email" not in row0["values"]
    assert "password" not in row0["values"]
    assert row0["provenance"]["record_id"] == "ORD-1001"
    assert row0["provenance"]["source"] == "Alpha ERP"
    assert row0["provenance"]["observed_at"] == "2026-10-01"
    assert row0["provenance"]["licence"] == "MERCHANT_OWNED"
    assert row0["provenance"]["verification_status"] == "VERIFIED"

    # Aggregate endpoint builds chart series from actual columns
    agg = client.get(
        "/api/aggregate?dataset=merchant_orders&dimension=product_name&measure=quantity&agg=sum",
        headers=headers,
    ).json()
    assert agg["status"] == "DERIVED"
    assert {s["label"]: s["value"] for s in agg["series"]} == {
        "Hydraulic Valve": 10.0,
        "Pressure Sensor": 5.0,
    }

    # Sync logs recorded both imports
    logs = client.get("/api/explorer/sync-logs", headers=headers).json()["logs"]
    assert len(logs) == 2
    assert logs[0]["rows_deduplicated"] == 2


def test_merchant_data_tenant_isolation_and_priority_order(isolated_db):
    client = TestClient(app)
    alpha = _headers_for("USR-A1", "Alpha Corp")
    beta = _headers_for("USR-B1", "Beta Corp")

    # Alpha uploads facilities (priority 7) then orders (priority 1)
    r_fac = client.post(
        "/api/explorer/upload",
        headers=alpha,
        json={
            "filename": "facilities.csv",
            "csv_content": "facility_id,city\nFAC-1,Mumbai\n",
        },
    )
    assert r_fac.status_code == 200

    r_ord = client.post(
        "/api/explorer/upload",
        headers=alpha,
        json={
            "filename": "orders.csv",
            "csv_content": "order_id,amount\nORD-1,500\n",
        },
    )
    assert r_ord.status_code == 200

    alpha_snap = client.get("/api/explorer", headers=alpha).json()
    alpha_merchant_ids = [d["id"] for d in alpha_snap["datasets"] if d["origin"] == "MERCHANT"]
    assert alpha_merchant_ids == ["orders", "facilities"]

    # Beta must NOT see Alpha's merchant datasets, records, aggregations, or sync logs
    beta_snap = client.get("/api/explorer", headers=beta).json()
    assert [d for d in beta_snap["datasets"] if d["origin"] == "MERCHANT"] == []
    assert client.get("/api/records?dataset=orders", headers=beta).status_code == 404
    assert (
        client.get("/api/aggregate?dataset=orders&dimension=order_id&agg=count", headers=beta).status_code
        == 404
    )
    assert client.get("/api/explorer/sync-logs", headers=beta).json()["logs"] == []


def test_invalid_csv_upload_returns_400_and_logs_failure(isolated_db):
    client = TestClient(app)
    headers = _headers_for("USR-A1", "Alpha Corp")

    bad_resp = client.post(
        "/api/explorer/upload",
        headers=headers,
        json={"filename": "bad.txt", "csv_content": "a,b\n1,2\n"},
    )
    assert bad_resp.status_code == 400

    empty_resp = client.post(
        "/api/explorer/upload",
        headers=headers,
        json={"filename": "empty.csv", "csv_content": "order_id,qty\n"},
    )
    assert empty_resp.status_code == 400
    logs = client.get("/api/explorer/sync-logs", headers=headers).json()["logs"]
    assert logs[0]["status"] == "FAILED"
