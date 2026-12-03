"""Comprehensive verification tests for ASTRA Intelligence models, guardrails, engines, and APIs."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.api import main as api_main
from src.api.schemas import (
    AuralisScoreRequest,
    FraudScoreRequest,
    LatticeRouteRequest,
    RiskPredictRequest,
    VerdantCarbonRequest,
)
from src.context.disruption import DisruptionCategory, DisruptionEvent, DisruptionSeverity
from src.context.weather_feed import HazardAlert, WeatherHazardAdapter, _point_on_segment, point_in_polygon
from src.data.carbon_loader import CarbonEmissionsRegistry
from src.data.dataco import (
    assert_safe_features,
    load_full_dataco,
    order_grouped_chronological_split,
)
from src.data.market_discovery import parse_discovery_query
from src.forecasting.demand import load_flux_runtime, query_demand_forecast
from src.network.loader import resolve_twin_graph
from src.network.models import GeoCoordinate
from src.optimization.models import StrategyProfileName
from src.optimization.recovery import RecoveryOptimizer
from src.risk.sentry import load_sentry_runtime, score_fraud_review
from src.risk.tempo import load_tempo_runtime, predict_tempo
from src.risk.wink import load_wink_runtime, predict_wink, split_order_grouped_rows
from src.simulation.auralis import score_hazard_exposure
from src.simulation.cascade import CascadingEngine
from src.utils.exceptions import DataValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# 1. Shared DataCo leakage, PII, and split guardrails
# ---------------------------------------------------------------------------


def test_load_full_dataco_refuses_sample_100_and_missing_cols(tmp_path: Path):
    sample_path = PROJECT_ROOT / "data" / "raw" / "DataCo_sample_100.csv"
    with pytest.raises(DataValidationError, match="DataCo_sample_100.csv"):
        load_full_dataco(sample_path)

    with pytest.raises(DataValidationError, match="missing"):
        load_full_dataco(tmp_path / "does_not_exist.csv")

    with pytest.raises(DataValidationError, match="Required column"):
        load_full_dataco(required_columns=["definitely_missing_column_xyz"])


def test_assert_safe_features_rejects_pii_and_post_order_columns():
    assert_safe_features(["Shipping Mode", "Type", "Market", "order_hour"])

    for bad in (
        "Customer Fname",
        "Customer Email",
        "Customer Password",
        "Customer Street",
        "Days for shipping (real)",
        "Delivery Status",
        "shipping date (DateOrders)",
        "Order Status",
        "Order Profit Per Order",
    ):
        with pytest.raises(DataValidationError):
            assert_safe_features(["Shipping Mode", bad])


def test_order_grouped_chronological_splits_preserve_order_id_and_time():
    rows = []
    dates = pd.date_range("2017-01-01", periods=30, freq="D")
    for oid, dt in enumerate(dates, start=1):
        # Multiple order items per Order Id
        for item_seq in range(1, 3):
            rows.append(
                {
                    "Order Id": oid,
                    "Order Item Id": oid * 10 + item_seq,
                    "order date (DateOrders)": dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "Late_delivery_risk": oid % 2,
                }
            )
    df = pd.DataFrame(rows).sample(frac=1.0, random_state=42).reset_index(drop=True)

    tr1, va1, te1 = order_grouped_chronological_split(df)
    tr2, va2, te2 = split_order_grouped_rows(df)

    for tr, va, te in ((tr1, va1, te1), (tr2, va2, te2)):
        assert len(tr) > 0 and len(va) > 0 and len(te) > 0
        tr_ids, va_ids, te_ids = set(tr["Order Id"]), set(va["Order Id"]), set(te["Order Id"])
        assert tr_ids.isdisjoint(va_ids)
        assert tr_ids.isdisjoint(te_ids)
        assert va_ids.isdisjoint(te_ids)

        tr_max = pd.to_datetime(tr["order date (DateOrders)"]).max()
        va_min = pd.to_datetime(va["order date (DateOrders)"]).min()
        va_max = pd.to_datetime(va["order date (DateOrders)"]).max()
        te_min = pd.to_datetime(te["order date (DateOrders)"]).min()
        assert tr_max <= va_min <= va_max <= te_min


# ---------------------------------------------------------------------------
# 2. Trained models & honest evaluation artifact checks
# ---------------------------------------------------------------------------


def test_wink_v1_preserved_and_v2_runtime_schema():
    assert (PROJECT_ROOT / "models" / "risk_random_forest_v1.joblib").is_file()
    rt = load_wink_runtime()
    assert rt is not None
    assert rt.card.get("promoted") is True

    sample_order = {
        "Shipping Mode": "First Class",
        "Type": "DEBIT",
        "Market": "Europe",
        "Order Region": "Western Europe",
        "Customer Segment": "Consumer",
        "Category Name": "Cleats",
        "Department Name": "Apparel",
        "Order Item Quantity": 2,
        "Order Item Product Price": 180.0,
        "Order Item Discount Rate": 0.1,
        "order_hour": 14,
        "order_dayofweek": 2,
    }
    pred = predict_wink(rt, sample_order)
    assert pred["model_version"] == "v2.0-wink-hgb"
    assert 0.0 <= pred["late_delivery_probability"] <= 1.0
    assert pred["risk_tier"] in ("LOW", "MEDIUM", "HIGH")
    assert len(pred["feature_explanations"]) == 6


def test_tempo_runtime_and_quantile_ordering():
    rt = load_tempo_runtime()
    assert rt is not None
    pred = predict_tempo(
        rt,
        {
            "Shipping Mode": "Standard Class",
            "Type": "DEBIT",
            "Market": "Europe",
            "Customer Segment": "Consumer",
            "Category Name": "Cleats",
            "Department Name": "Apparel",
            "Order Item Quantity": 2,
            "Order Item Product Price": 120.0,
            "Order Item Discount Rate": 0.05,
        },
    )
    assert pred["model_version"] == "v1.0-tempo-hgb"
    assert 0.0 <= pred["p10_days"] <= pred["p50_days"] <= pred["p90_days"]
    assert pred["data_classification"] == "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA"


def test_flux_demand_runtime_and_demonstration_labels():
    rt = load_flux_runtime()
    assert rt is not None
    res = query_demand_forecast(rt)
    assert res["historical_demonstration"] is True
    assert res["model_version"] == "v1.0-flux"
    assert len(res["forecast"]) == 8
    for pt in res["forecast"]:
        assert 0.0 <= pt["p10"] <= pt["p50"] <= pt["p90"]


def test_sentry_fraud_advisory_only_never_auto_rejects():
    rt = load_sentry_runtime()
    assert rt is not None
    res = score_fraud_review(
        rt,
        {
            "Type": "TRANSFER",
            "Shipping Mode": "Standard Class",
            "Market": "Europe",
            "Customer Segment": "Consumer",
            "Category Name": "Cleats",
            "Department Name": "Apparel",
            "Order Item Quantity": 3,
            "Order Item Product Price": 220.0,
            "Order Item Discount Rate": 0.1,
        },
    )
    assert res["auto_rejected"] is False
    assert res["review_action"] in ("HUMAN_REVIEW_RECOMMENDED", "NO_REVIEW_FLAG")
    assert any("TRANSFER" in r for r in res["reasons"])


def test_honest_artifact_flags_for_ledger_pulse_cohort():
    m = PROJECT_ROOT / "artifacts" / "metrics"
    ledger = json.loads((m / "ledger" / "ledger_evaluation.json").read_text(encoding="utf-8"))
    assert ledger["shipped"] is False

    pulse = json.loads((m / "pulse" / "pulse_evaluation.json").read_text(encoding="utf-8"))
    assert pulse["methodology"]["accuracy_reported"] is False

    cohort = json.loads((m / "cohort" / "cohort_evaluation.json").read_text(encoding="utf-8"))
    assert cohort["stability"]["is_stable"] is False
    assert cohort["stability"]["temporal_ari_early_vs_late"] < 0.6


# ---------------------------------------------------------------------------
# 3. LATTICE, HALO, AURALIS, HELM, VERDANT, COMPASS
# ---------------------------------------------------------------------------


def test_lattice_hand_checked_paths_and_exclusions_both_graphs():
    twin_demo, lbl_demo = resolve_twin_graph("demo_12")
    assert lbl_demo == "12-node demo"
    # SUP-ASIA-01 -> PORT-US-LAX (AIR=2d) -> DC-US-ORD (4.5d) = 6.5d
    p_fast = twin_demo.find_shortest_path("SUP-ASIA-01", "DC-US-ORD", "transit_time_days")
    assert p_fast is not None
    assert p_fast[0] == ["SUP-ASIA-01", "PORT-US-LAX", "DC-US-ORD"]
    assert p_fast[1] == ["LANE-ASIA-LAX-AIR", "LANE-LAX-ORD-RAIL"]
    assert p_fast[2] == pytest.approx(6.5)

    # Exclude PORT-US-LAX -> detours via PORT-US-SAV (22.0 + 3.5 = 25.5d)
    p_detour = twin_demo.find_shortest_path(
        "SUP-ASIA-01",
        "DC-US-ORD",
        "transit_time_days",
        excluded_nodes={"PORT-US-LAX"},
    )
    assert p_detour is not None
    assert p_detour[0] == ["SUP-ASIA-01", "PORT-US-SAV", "DC-US-ORD"]
    assert p_detour[2] == pytest.approx(25.5)

    # Exclude both transit ports -> unreachable
    assert (
        twin_demo.find_shortest_path(
            "SUP-ASIA-01",
            "DC-US-ORD",
            "transit_time_days",
            excluded_nodes={"PORT-US-LAX", "PORT-US-SAV"},
        )
        is None
    )

    # Lowest cost on enterprise_21: SUP-TW-TSMC -> PORT-CN-SHA (1.2) -> PORT-US-LAX (4.5) -> DC-US-CHI (3.4) = 9.1
    twin_ent, lbl_ent = resolve_twin_graph("enterprise_21")
    assert lbl_ent == "21-node enterprise"
    p_ent = twin_ent.find_shortest_path("SUP-TW-TSMC", "DC-US-CHI", "cost_per_unit_usd")
    assert p_ent is not None
    assert p_ent[0] == ["SUP-TW-TSMC", "PORT-CN-SHA", "PORT-US-LAX", "DC-US-CHI"]
    assert p_ent[2] == pytest.approx(9.1)


def test_halo_polygon_inside_outside_and_exact_boundary():
    poly = [[-120.0, 32.0], [-116.0, 32.0], [-116.0, 36.0], [-120.0, 36.0], [-120.0, 32.0]]
    inside = GeoCoordinate(lat=34.0, lon=-118.0)
    outside = GeoCoordinate(lat=40.0, lon=-110.0)
    boundary = GeoCoordinate(lat=34.0, lon=-120.0)

    assert point_in_polygon(inside, poly) is True
    assert point_in_polygon(outside, poly) is False
    assert _point_on_segment(boundary.lon, boundary.lat, -120.0, 32.0, -120.0, 36.0) is True
    assert point_in_polygon(boundary, poly) is True

    # Verify adapter geofencing on demo twin with a Point radius alert too
    twin, _ = resolve_twin_graph("demo_12")
    adapter = WeatherHazardAdapter()
    pt_alert = HazardAlert(
        alert_id="TEST-LAX-PT",
        headline="Synthetic Port Radius",
        event_type="PORT_CONGESTION",
        severity="HIGH",
        delay_hours=48.0,
        radius_km=50.0,
        geometry_type="Point",
        coordinates=[-118.26, 33.73],
        effective="2026-12-01T00:00:00Z",
        expires="2026-12-02T00:00:00Z",
    )
    matches = adapter.geofence_nodes_detailed(pt_alert, twin)
    assert any(m.node_id == "PORT-US-LAX" and m.rule_used == "HAVERSINE_RADIUS" for m in matches)


def test_auralis_provenance_wink_override_and_helm_constraints():
    # Default: baseline shipment probabilities preserved cleanly
    res_base = score_hazard_exposure(graph_id="demo_12", preferred_profile="BALANCED")
    assert res_base["data_label"] == "SYNTHETIC_DEMO"
    assert res_base["graph_used"] == "12-node demo"
    assert res_base["accuracy_reported"] is False
    assert res_base["execution_performed"] is False
    assert len(res_base["ranked_shipments"]) > 0
    first_shp = res_base["ranked_shipments"][0]
    assert first_shp["probability_provenance"]["source"] == "SYNTHETIC_TWIN_SHIPMENT_BASELINE"

    # Supply matching WINK features for one shipment -> uses WINK v2
    shp_id = first_shp["shipment_id"]
    res_wink = score_hazard_exposure(
        graph_id="demo_12",
        shipment_wink_inputs={
            shp_id: {
                "Shipping Mode": "First Class",
                "Type": "DEBIT",
                "Market": "USCA",
                "Customer Segment": "Consumer",
                "Category Name": "Cleats",
                "Department Name": "Apparel",
                "Order Item Quantity": 2,
                "Order Item Product Price": 180.0,
                "Order Item Discount Rate": 0.1,
            }
        },
    )
    scored_shp = next(s for s in res_wink["ranked_shipments"] if s["shipment_id"] == shp_id)
    assert scored_shp["probability_provenance"]["source"] == "WINK_ORDER_TIME_RISK"

    # Verify HELM constraint adherence across all 4 strategy profiles
    twin, _ = resolve_twin_graph("demo_12")
    event = DisruptionEvent(
        event_id="TEST-HELM-LAX",
        title="LAX Disruption",
        category=DisruptionCategory.PORT_CONGESTION,
        severity=DisruptionSeverity.HIGH,
        center_coordinates=GeoCoordinate(lat=33.73, lon=-118.26),
        radius_km=60.0,
        estimated_duration_hours=96.0,
        affected_node_ids=["PORT-US-LAX"],
    )
    cascade = CascadingEngine().simulate(twin, event)
    opt = RecoveryOptimizer().optimize(twin, cascade)
    assert opt.execution_performed is False
    assert len(opt.pareto_frontier) == 4
    for plan in opt.pareto_frontier:
        assert plan.execution_performed is False
        assert plan.constraints_satisfied is True
        assert plan.total_expedite_cost_usd <= 150000.0 + 1e-6
        if plan.baseline_carbon_kg > 0:
            assert plan.total_carbon_kg <= 3.5 * plan.baseline_carbon_kg + 1e-6


def test_verdant_carbon_calculations_and_missing_mode_rejection():
    reg = CarbonEmissionsRegistry.get_instance()
    per_unit = reg.calculate_lane_carbon_detailed("OCEAN", 1000.0, quantity_units=2.0)
    assert per_unit["calculation_basis"] == "per_unit_1000km"
    assert per_unit["result_kg_co2e"] > 0

    tonne_km = reg.calculate_lane_carbon_detailed("AIR", 1000.0, weight_tonnes=5.0)
    assert tonne_km["calculation_basis"] == "tonne_km"
    assert tonne_km["result_kg_co2e"] == pytest.approx(
        (tonne_km["co2e_g_per_tonne_km"] * 5.0 * 1000.0) / 1000.0, rel=1e-4
    )

    with pytest.raises(ValueError):
        reg.get_factor("TELEPORTATION_MODE")


def test_compass_query_parsing_rules_and_benchmark():
    p1 = parse_discovery_query("Ocean carriers from Shanghai to Rotterdam")
    assert p1["origin"] == "Shanghai, China"
    assert p1["destination"] == "Rotterdam, Netherlands"
    assert p1["mode"] == "Marine"

    p2 = parse_discovery_query("zxqvblarg unintelligible prompt 999")
    assert p2["status"] == "not understood"
    assert p2["mode"] == "not understood"

    comp = json.loads(
        (PROJECT_ROOT / "artifacts" / "metrics" / "compass" / "compass_evaluation.json").read_text(
            encoding="utf-8"
        )
    )
    assert comp["after_accuracy"] >= 0.90


# ---------------------------------------------------------------------------
# 4. Direct Python FastAPI endpoint invocation tests (sandbox-safe)
# ---------------------------------------------------------------------------


def test_fastapi_intelligence_endpoints_direct():
    req_order = RiskPredictRequest(
        **{
            "Shipping Mode": "First Class",
            "Type": "DEBIT",
            "Market": "Europe",
            "Customer Segment": "Consumer",
            "Category Name": "Cleats",
            "Department Name": "Apparel",
            "Order Item Quantity": 2,
            "Order Item Product Price": 180.0,
            "Order Item Discount Rate": 0.1,
            "order_hour": 14,
            "order_dayofweek": 2,
        }
    )

    r_risk = api_main.risk_predict(req_order)
    assert r_risk.model_version == "v2.0-wink-hgb"
    assert len(r_risk.feature_explanations) == 6

    r_dur = api_main.duration_predict(req_order)
    assert r_dur.p10_days <= r_dur.p50_days <= r_dur.p90_days

    r_flux = api_main.forecast_demand(category=None, market=None)
    assert r_flux.historical_demonstration is True
    assert len(r_flux.forecast) == 8

    r_fraud = api_main.fraud_score(FraudScoreRequest(**req_order.model_dump(by_alias=True)))
    assert r_fraud.auto_rejected is False

    r_twin_ent = api_main.get_network_twin(graph="enterprise_21")
    assert r_twin_ent.graph_used == "21-node enterprise"
    assert len(r_twin_ent.nodes) == 21

    r_route = api_main.network_route(
        LatticeRouteRequest(
            graph_id="demo_12",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="DC-US-ORD",
            excluded_nodes=["PORT-US-LAX"],
        )
    )
    assert r_route.reachable is True
    assert r_route.node_path == ["SUP-ASIA-01", "PORT-US-SAV", "DC-US-ORD"]

    r_halo = api_main.hazards_geofence(graph="demo_12")
    assert r_halo.data_label == "SYNTHETIC_DEMO"
    assert len(r_halo.matches) >= 1

    r_aur = api_main.simulation_auralis(AuralisScoreRequest(graph_id="demo_12"))
    assert r_aur.data_label == "SYNTHETIC_DEMO"
    assert r_aur.accuracy_reported is False
    assert r_aur.execution_performed is False

    r_carb = api_main.carbon_calculate(
        VerdantCarbonRequest(transport_mode="OCEAN", distance_km=5000.0, weight_tonnes=10.0)
    )
    assert r_carb.calculation_basis == "tonne_km"
    assert r_carb.result_kg_co2e > 0

    r_models = api_main.get_intelligence_models_summary()
    assert r_models.models["ledger"]["shipped"] is False
    assert r_models.models["pulse"]["methodology"]["accuracy_reported"] is False
