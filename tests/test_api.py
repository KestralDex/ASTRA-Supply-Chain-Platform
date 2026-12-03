"""API contract and integration tests for ASTRA FastAPI service."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.auth import create_session_token
from src.api.main import app

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    token = create_session_token(
        {
            "user_id": "USR-TEST01",
            "email": "test.operator@astra.io",
            "full_name": "Test Operator",
            "organization": "ASTRA Test Ops",
            "role": "Operations Analyst",
        }
    )
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["model_loaded"] is True
    assert data["dataset_available"] is True
    assert data["dataset_rows"] >= 100
    assert data["model_metadata"]["model_name"] == "astra_risk_random_forest"


def test_protected_routes_require_authentication():
    anon_client = TestClient(app)
    assert anon_client.post("/api/risk/predict", json={}).status_code == 401
    assert anon_client.get("/api/eda/summary").status_code == 401
    assert anon_client.get("/api/intelligence/catalog").status_code == 401
    assert anon_client.get("/api/network/twin").status_code == 401
    assert anon_client.post("/api/simulation/cascade", json={}).status_code == 401
    assert anon_client.get("/api/governance/ledger").status_code == 401
    assert anon_client.get("/api/explorer").status_code == 401
    assert anon_client.get("/api/market-discovery").status_code == 401


def test_risk_predict_endpoint():
    payload = {
        "Shipping Mode": "First Class",
        "Type": "DEBIT",
        "Market": "Pacific Asia",
        "Customer Segment": "Consumer",
        "Category Name": "Cleats",
        "Department Name": "Apparel",
        "Order Item Quantity": 3,
        "Order Item Product Price": 180.0,
        "Order Item Discount Rate": 0.1,
    }
    resp = client.post("/api/risk/predict", json=payload, headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert 0.0 <= data["late_delivery_probability"] <= 1.0
    assert data["predicted_class"] in (0, 1)
    assert data["risk_tier"] in ("LOW", "MEDIUM", "HIGH")
    assert data["model_version"] in ("v2.0-wink-hgb", "v1.0-milestone3")
    assert len(data["feature_explanations"]) > 0


def test_eda_summary_endpoint():
    resp = client.get("/api/eda/summary?limit=10", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_rows"] >= 100
    assert 0.0 <= data["late_delivery_rate"] <= 1.0
    assert "shipping_mode" in data["distributions"]
    assert "market" in data["distributions"]
    assert len(data["sample_orders"]) == 10
    leakage = data["leakage_comparison"]
    assert "clean_split" in leakage
    assert "leaked_split" in leakage
    assert leakage["leaked_split"]["roc_auc"] >= leakage["clean_split"]["roc_auc"] - 0.05


def test_network_twin_endpoint():
    resp = client.get("/api/network/twin", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["nodes"]) == 12
    assert len(data["lanes"]) == 14
    assert len(data["shipments"]) > 0
    assert data["metrics"]["total_nodes"] == 12
    assert data["metrics"]["total_lanes"] == 14


def test_simulation_cascade_endpoint():
    payload = {
        "disrupted_node_ids": ["PORT-US-LAX"],
        "disrupted_lane_ids": [],
        "delay_hours": 96.0,
        "radius_km": 45.0,
        "category": "PORT_CONGESTION",
        "severity": "CRITICAL",
        "preferred_profile": "BALANCED",
        "max_depth": 5,
    }
    resp = client.post("/api/simulation/cascade", json=payload, headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert data["execution_performed"] is False
    assert "PORT-US-LAX" in data["geofenced_node_ids"]
    assert data["cascade_result"]["total_impacted_nodes"] >= 1
    assert "financial_exposure" in data["cascade_result"]
    assert len(data["optimization_result"]["pareto_frontier"]) == 4
    assert data["optimization_result"]["recommended_plan"]["execution_performed"] is False


def test_governance_approve_and_ledger_endpoints(tmp_path: Path):
    temp_log = tmp_path / "human_reviews.jsonl"
    headers = _auth_headers()
    with patch("src.api.main.REVIEW_LOG_PATH", temp_log):
        approve_payload = {
            "reviewer_id": "ops.director@astra.io",
            "decision": "APPROVED",
            "scenario_title": "LAX Port Congestion Mitigation",
            "plan_id": "PLAN-TEST-01",
            "strategy_profile": "BALANCED",
            "disrupted_nodes": ["PORT-US-LAX"],
            "risk_probability": 0.78,
            "notes": "Stage expedited rail detour for human dispatch.",
        }
        post_resp = client.post("/api/governance/approve", json=approve_payload, headers=headers)
        assert post_resp.status_code == 200
        entry = post_resp.json()
        assert entry["execution_performed"] is False
        assert entry["decision"] == "APPROVED"
        assert entry["reviewer_id"] == "ops.director@astra.io"

        get_resp = client.get("/api/governance/ledger", headers=headers)
        assert get_resp.status_code == 200
        ledger = get_resp.json()
        assert ledger["total_entries"] == 1
        assert ledger["entries"][0]["execution_performed"] is False


def test_governance_compliance_endpoint():
    resp = client.get("/api/governance/compliance", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_card"]["model_name"] == "astra_risk_random_forest"
    assert len(data["compliance_matrix"]) == 20
    assert len(data["eu_ai_act_annex_iii"]) == 5
    assert len(data["nist_ai_rmf_mappings"]) == 4


def test_auth_signup_login_me_and_logout(tmp_path: Path):
    temp_users = tmp_path / "users.jsonl"
    temp_revoked = tmp_path / "revoked_tokens.jsonl"
    auth_client = TestClient(app)
    with patch("src.api.auth.USERS_STORE_PATH", temp_users), patch(
        "src.api.auth.REVOKED_TOKENS_PATH", temp_revoked
    ):
        signup_resp = auth_client.post(
            "/api/auth/signup",
            json={
                "full_name": "Sakshi Operator",
                "email": "sakshi@astra.io",
                "organization": "ASTRA Maritime",
                "password": "AstraStrong9!",
            },
        )
        assert signup_resp.status_code == 200
        # Session-only cookie must not set Max-Age
        set_cookie = signup_resp.headers.get("set-cookie", "").lower()
        assert "astra_session=" in set_cookie
        assert "max-age=" not in set_cookie
        user_data = signup_resp.json()
        assert user_data["email"] == "sakshi@astra.io"
        assert user_data["token"]

        # Verify password is not stored in plaintext on disk
        raw_text = temp_users.read_text(encoding="utf-8")
        assert "AstraStrong9!" not in raw_text
        assert "password_hash" in raw_text

        # Login with wrong password fails
        bad_login = auth_client.post(
            "/api/auth/login",
            json={"email": "sakshi@astra.io", "password": "WrongPassword1"},
        )
        assert bad_login.status_code == 401

        # Login with valid password succeeds
        good_login = auth_client.post(
            "/api/auth/login",
            json={"email": "sakshi@astra.io", "password": "AstraStrong9!"},
        )
        assert good_login.status_code == 200
        token = good_login.json()["token"]

        # /api/auth/session returns 200 without throwing 401 when anonymous or authenticated
        anon_sess = auth_client.get("/api/auth/session")
        assert anon_sess.status_code == 200
        assert anon_sess.json()["authenticated"] is False

        # /api/auth/me and /api/auth/session with Bearer token
        me_resp = auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_resp.status_code == 200
        assert me_resp.json()["full_name"] == "Sakshi Operator"

        auth_sess = auth_client.get(
            "/api/auth/session", headers={"Authorization": f"Bearer {token}"}
        )
        assert auth_sess.status_code == 200
        assert auth_sess.json()["authenticated"] is True
        assert auth_sess.json()["user"]["email"] == "sakshi@astra.io"

        # Logout revokes the token server-side and clears the session cookie
        logout_resp = auth_client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert logout_resp.status_code == 200

        # Reusing the revoked Bearer token must fail with 401
        revoked_me = auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert revoked_me.status_code == 401


def test_intelligence_catalog() -> None:
    resp = client.get("/api/intelligence/catalog", headers=_auth_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert body["summary"]["total_datasets"] >= 8
    assert body["summary"]["active_datasets"] >= 6
    assert len(body["datasets"]) == body["summary"]["total_datasets"]
    categories = {d["category"] for d in body["datasets"]}
    assert {
        "GEOSPATIAL_INFRASTRUCTURE",
        "WEATHER_CLIMATE",
        "NATURAL_DISASTERS",
        "MARITIME_TRANSPORT",
        "TRADE_ECONOMICS",
        "OPERATIONAL_SUPPLY_CHAINS",
        "DISRUPTION_INTELLIGENCE",
    }.issubset(categories)
    assert len(body["freight_benchmarks"]) >= 1
    assert len(body["emissions_factors"]) >= 1
    assert len(body["weather_hazards"]) >= 1


def test_explorer_feed_endpoints() -> None:
    headers = _auth_headers()
    snap_resp = client.get("/api/explorer", headers=headers)
    assert snap_resp.status_code == 200
    snap = snap_resp.json()
    assert snap["telemetry"]["datasets"] >= 1
    assert snap["telemetry"]["records"] >= 1
    ds_ids = [d["id"] for d in snap["datasets"]]
    assert "DataCo_sample_100" in ds_ids

    dataco = next(d for d in snap["datasets"] if d["id"] == "DataCo_sample_100")
    # Sensitive columns like Customer Email / Password / Fname / Lname are redacted
    assert dataco["hidden_sensitive_columns"]

    rec_resp = client.get("/api/records?dataset=DataCo_sample_100&page=1&size=10", headers=headers)
    assert rec_resp.status_code == 200
    rec = rec_resp.json()
    assert rec["total"] == dataco["record_count"]
    assert len(rec["rows"]) <= 10
    assert rec["rows"][0]["provenance"]["file"] == "DataCo_sample_100.csv"

    dim = dataco["dimensions"][0]
    agg_resp = client.get(
        f"/api/aggregate?dataset=DataCo_sample_100&dimension={dim}&agg=count",
        headers=headers,
    )
    assert agg_resp.status_code == 200
    agg = agg_resp.json()
    assert agg["status"] == "DERIVED"
    assert len(agg["series"]) >= 1


def test_market_discovery_endpoint() -> None:
    resp = client.get(
        "/api/market-discovery?q=Find%20freight%20forwarders%20serving%20California",
        headers=_auth_headers(),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"]["category"] == "Freight forwarders"
    assert body["intent"]["destination"] == "California, US"
    assert len(body["map_features"]) >= 1
    assert len(body["partners"]) >= 1
    assert len(body["external_sources"]) == 4
    # Missing partner fields must stay null, never guessed
    assert body["partners"][0]["address"] is None
