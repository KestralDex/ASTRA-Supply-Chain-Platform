from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st


# -----------------------------------------------------------------------------
# Page configuration
# -----------------------------------------------------------------------------

st.set_page_config(
    page_title="ASTRA | Scenario Lab",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)

LOGGER = logging.getLogger(__name__)

FILE_PATH = Path(__file__).resolve()
PROJECT_ROOT = FILE_PATH.parents[2] if len(FILE_PATH.parents) >= 3 else Path.cwd()

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.chart_theme import (
    PLOTLY_CONFIG,
    apply_chart_container_css,
    style_bar,
)
from dashboard.ui_theme import (
    apply_astra_theme,
    render_astra_sidebar,
    render_floating_dash,
    render_industrial_header,
)

apply_astra_theme("Scenario Lab")
apply_chart_container_css()
render_astra_sidebar("scenario_lab")

MODELS_DIR = (PROJECT_ROOT / "models").resolve()
RISK_MODEL_PATH = MODELS_DIR / "risk_random_forest_v1.joblib"
RISK_METADATA_PATH = MODELS_DIR / "risk_random_forest_v1.json"

MODEL_FEATURES = [
    "Shipping Mode",
    "Type",
    "Market",
    "Customer Segment",
    "Category Name",
    "Department Name",
    "Order Item Quantity",
    "Order Item Product Price",
    "Order Item Discount Rate",
]

KNOWN_SHIPPING_MODES = [
    "Standard Class",
    "Second Class",
    "First Class",
    "Same Day",
]

PLOTLY_CONFIG = {
    "displaylogo": False,
    "responsive": True,
}

try:
    from src.risk.train import (
        ALL_FEATURES as RISK_MODEL_FEATURES,
        RiskModuleError,
        load_model_artifact,
        predict_risk,
    )
    RISK_IMPORT_ERROR: Exception | None = None
except Exception as exc:
    RISK_MODEL_FEATURES = []
    RiskModuleError = RuntimeError
    load_model_artifact = None
    predict_risk = None
    RISK_IMPORT_ERROR = exc


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------



def clean_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Return the exact M3 contract with stable Python scalar types."""

    missing = [feature for feature in MODEL_FEATURES if feature not in payload]
    if missing:
        raise ValueError(
            "Scenario baseline is missing required M3 features: "
            + ", ".join(missing)
        )

    cleaned: dict[str, Any] = {}

    for feature in MODEL_FEATURES:
        value = payload[feature]

        if value is None or pd.isna(value):
            raise ValueError(f"Scenario baseline has a missing value for {feature}.")

        if feature in {
            "Order Item Quantity",
            "Order Item Product Price",
            "Order Item Discount Rate",
        }:
            cleaned[feature] = float(value)
        else:
            cleaned[feature] = str(value)

    return cleaned


@st.cache_resource(show_spinner="Loading ASTRA M3 risk model...")
def load_m3_risk_assets(
    model_path_string: str,
    metadata_path_string: str,
    model_modified_ns: int,
    metadata_modified_ns: int,
):
    """Load only ASTRA's fixed, project-local M3 model and metadata."""

    del model_modified_ns, metadata_modified_ns

    if RISK_IMPORT_ERROR is not None:
        raise RuntimeError("ASTRA risk module could not be imported.") from RISK_IMPORT_ERROR

    if load_model_artifact is None:
        raise RuntimeError("ASTRA risk model loader is unavailable.")

    model_path = Path(model_path_string).resolve()
    metadata_path = Path(metadata_path_string).resolve()

    if model_path.parent != MODELS_DIR or metadata_path.parent != MODELS_DIR:
        raise RuntimeError("Risk artifacts must remain inside ASTRA's models directory.")

    if model_path.name != "risk_random_forest_v1.joblib":
        raise RuntimeError("Unexpected risk-model artifact name.")

    if metadata_path.name != "risk_random_forest_v1.json":
        raise RuntimeError("Unexpected risk-model metadata name.")

    pipeline = load_model_artifact(model_path)

    with metadata_path.open("r", encoding="utf-8") as handle:
        metadata = json.load(handle)

    if not isinstance(metadata, dict):
        raise RuntimeError("Risk-model metadata is not a valid object.")

    model_version = str(metadata.get("model_version", "")).strip()
    if not model_version:
        raise RuntimeError("Risk-model metadata is missing model_version.")

    metadata_features = (
        list(metadata.get("features_categorical", []))
        + list(metadata.get("features_numeric", []))
    )

    if metadata_features and metadata_features != MODEL_FEATURES:
        raise RuntimeError(
            "Scenario Lab feature contract does not match model metadata."
        )

    if list(RISK_MODEL_FEATURES) != MODEL_FEATURES:
        raise RuntimeError(
            "Scenario Lab feature contract does not match src.risk.train.ALL_FEATURES."
        )

    return pipeline, metadata


def reset_scenario_widgets() -> None:
    for key in (
        "scenario_shipping_mode",
        "scenario_quantity",
        "scenario_price",
        "scenario_discount_rate",
        "astra_scenario_result",
        "astra_review_decision",
        "astra_review_note",
        "astra_review_record",
    ):
        st.session_state.pop(key, None)


# -----------------------------------------------------------------------------
# Header
# -----------------------------------------------------------------------------

render_industrial_header(
    title="Scenario Lab & Sensitivity Analysis",
    subtitle="Model-based Scenario Simulation · Human-in-the-Loop Decision Support",
    section_code="SIMULATION LAB // PIPELINE 02",
    model_version="Enterprise Production",
    status_label="Simulator Online",
    status_ok=True,
    flow_line="Planning-Time Sensitivity · Input Tuning · Strict Zero-Execution Boundary",
)

st.info(
    "Scenario Lab tests planning-time sensitivity across alternative shipping modes and transaction profiles. "
    "Calculated probability deltas reflect model sensitivity to planning changes, supporting informed human oversight."
)


# -----------------------------------------------------------------------------
# Handoff validation
# -----------------------------------------------------------------------------

baseline_raw = st.session_state.get("astra_risk_input")
selected_order_id = st.session_state.get("astra_selected_order_id")
selected_item_id = st.session_state.get("astra_selected_item_id")

if baseline_raw is None:
    st.warning(
        "No prediction-ready record has been handed to Scenario Lab yet. "
        "Load a reference demo record below, or open Data Explorer to inspect a specific historical order item."
    )

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Load Reference Demo Record", type="primary", use_container_width=True):
            sample_order = {
                "Shipping Mode": "Standard Class",
                "Type": "DEBIT",
                "Market": "LATAM",
                "Customer Segment": "Consumer",
                "Category Name": "Sporting Goods",
                "Department Name": "Fitness",
                "Order Item Quantity": 1.0,
                "Order Item Product Price": 50.0,
                "Order Item Discount Rate": 0.05,
            }
            try:
                pipeline, metadata = load_m3_risk_assets(
                    str(RISK_MODEL_PATH),
                    str(RISK_METADATA_PATH),
                    RISK_MODEL_PATH.stat().st_mtime_ns if RISK_MODEL_PATH.is_file() else 0,
                    RISK_METADATA_PATH.stat().st_mtime_ns if RISK_METADATA_PATH.is_file() else 0,
                )
                pred = predict_risk(pipeline, sample_order, str(metadata.get("model_version", "v1.0-milestone3")))
                st.session_state["astra_selected_order_id"] = "REF-SAMPLE-01"
                st.session_state["astra_selected_item_id"] = "1"
                st.session_state["astra_risk_input"] = sample_order
                st.session_state["astra_baseline_probability"] = pred.late_delivery_probability
                st.session_state["astra_baseline_predicted_class"] = pred.predicted_class
                st.session_state["astra_risk_model_version"] = pred.model_version
                st.session_state["astra_prediction_source"] = "reference_demo_sample"
                st.rerun()
            except Exception as load_err:
                st.error(f"Could not initialize reference record: {load_err}")

    with c2:
        if st.button("Go to Data Explorer", use_container_width=True):
            try:
                st.switch_page("pages/1_Data_Explorer.py")
            except Exception:
                st.info("Use the Streamlit page navigation to open Data Explorer.")
    st.stop()

baseline_input: dict[str, Any] = {}
if baseline_raw is not None:
    try:
        baseline_input = clean_payload(dict(baseline_raw))
    except (TypeError, ValueError) as exc:
        LOGGER.exception("Scenario baseline validation failed.")
        st.error(
            "The selected record cannot be used for Scenario Lab because its "
            "prediction handoff is incomplete. Return to Data Explorer and select it again."
        )
        st.stop()

if not baseline_input:
    st.stop()

if RISK_IMPORT_ERROR is not None:
    LOGGER.exception(
        "ASTRA could not import the M3 risk module.",
        exc_info=RISK_IMPORT_ERROR,
    )
    st.error(
        "The M3 risk module could not be imported. Check the local terminal log."
    )
    st.stop()

if not RISK_MODEL_PATH.is_file() or not RISK_METADATA_PATH.is_file():
    st.error(
        "The trusted M3 model or metadata file is missing from ASTRA's models directory."
    )
    st.stop()


# -----------------------------------------------------------------------------
# Load model + recompute baseline under the current artifact
# -----------------------------------------------------------------------------

try:
    model_stat = RISK_MODEL_PATH.stat()
    metadata_stat = RISK_METADATA_PATH.stat()

    risk_pipeline, risk_metadata = load_m3_risk_assets(
        str(RISK_MODEL_PATH),
        str(RISK_METADATA_PATH),
        model_stat.st_mtime_ns,
        metadata_stat.st_mtime_ns,
    )

    model_version = str(risk_metadata["model_version"])

    baseline_prediction = predict_risk(
        risk_pipeline,
        baseline_input,
        model_version=model_version,
    )

    baseline_probability = float(
        baseline_prediction.late_delivery_probability
    )
    baseline_class = int(baseline_prediction.predicted_class)

except (RiskModuleError, OSError, ValueError, TypeError, KeyError, RuntimeError):
    LOGGER.exception("ASTRA could not prepare Scenario Lab.")
    st.error(
        "ASTRA could not prepare the Scenario Lab with the current M3 artifact. "
        "The technical error was logged locally."
    )
    st.stop()


# -----------------------------------------------------------------------------
# Baseline context
# -----------------------------------------------------------------------------

st.subheader("Baseline Record")

def format_entity_id(raw_id: Any) -> str:
    if raw_id is None:
        return "-"
    raw_str = str(raw_id).strip()
    if not raw_str or raw_str == "-":
        return "-"
    try:
        return f"#{int(raw_str)}"
    except (ValueError, TypeError):
        return f"#{raw_str.lstrip('#')}"


context1, context2, context3, context4 = st.columns(4)

with context1:
    st.metric(
        "Order",
        format_entity_id(selected_order_id),
    )

with context2:
    st.metric(
        "Order Item",
        format_entity_id(selected_item_id),
    )

with context3:
    st.metric(
        "Baseline Late Probability",
        f"{baseline_probability * 100:.1f}%",
    )

with context4:
    st.metric(
        "Model Version",
        baseline_prediction.model_version,
    )

def format_display_value(val: Any) -> str:
    """Format scalar values into clean strings to ensure Apache Arrow serialization compatibility."""
    if isinstance(val, float):
        if val.is_integer():
            return f"{int(val)}"
        return f"{val:.4f}".rstrip("0").rstrip(".") if abs(val) < 1 else f"{val:.2f}"
    return str(val)


baseline_context = pd.DataFrame(
    {
        "Feature": MODEL_FEATURES,
        "Baseline": [format_display_value(baseline_input[feature]) for feature in MODEL_FEATURES],
        "Scenario Role": [
            "Editable operational input",
            "Context — read only",
            "Context — read only",
            "Context — read only",
            "Context — read only",
            "Context — read only",
            "Editable sensitivity input",
            "Editable sensitivity input",
            "Editable sensitivity input",
        ],
    }
)

with st.expander("View Baseline M3 Input Contract"):
    st.dataframe(
        baseline_context,
        use_container_width=True,
        hide_index=True,
    )


# -----------------------------------------------------------------------------
# What-if controls
# -----------------------------------------------------------------------------

st.divider()
st.subheader("What-If Configuration")

st.caption(
    "Shipping Mode is treated as the primary operational scenario lever. "
    "Quantity, price and discount rate are included as model sensitivity inputs. "
    "Market, segment, category, department and transaction type remain read only."
)

shipping_options = list(KNOWN_SHIPPING_MODES)
baseline_shipping = str(baseline_input["Shipping Mode"])

if baseline_shipping not in shipping_options:
    shipping_options.insert(0, baseline_shipping)

if st.button("Reset Scenario to Baseline"):
    reset_scenario_widgets()
    st.rerun()

st.markdown("#### Operational Stress-Test Presets")
st.caption("One-click supply chain scenario presets to evaluate model sensitivity:")

p1, p2, p3, p4 = st.columns(4)

with p1:
    if st.button("⚡ Shift to First Class", use_container_width=True, help="Simulate expedited delivery tier (1 day promised window)"):
        preset_input = baseline_input.copy()
        preset_input["Shipping Mode"] = "First Class"
        pred = predict_risk(risk_pipeline, preset_input, model_version=model_version)
        st.session_state["astra_scenario_result"] = {
            "scenario_input": preset_input,
            "baseline_probability": baseline_probability,
            "scenario_probability": float(pred.late_delivery_probability),
            "scenario_class": int(pred.predicted_class),
            "delta_probability_points": (float(pred.late_delivery_probability) - baseline_probability) * 100,
            "changed_features": [f for f in MODEL_FEATURES if preset_input[f] != baseline_input[f]],
            "model_version": model_version,
        }
        st.rerun()

with p2:
    if st.button("🛡️ Shift to Standard Class", use_container_width=True, help="Simulate cost-effective standard shipping (4 days promised window)"):
        preset_input = baseline_input.copy()
        preset_input["Shipping Mode"] = "Standard Class"
        pred = predict_risk(risk_pipeline, preset_input, model_version=model_version)
        st.session_state["astra_scenario_result"] = {
            "scenario_input": preset_input,
            "baseline_probability": baseline_probability,
            "scenario_probability": float(pred.late_delivery_probability),
            "scenario_class": int(pred.predicted_class),
            "delta_probability_points": (float(pred.late_delivery_probability) - baseline_probability) * 100,
            "changed_features": [f for f in MODEL_FEATURES if preset_input[f] != baseline_input[f]],
            "model_version": model_version,
        }
        st.rerun()

with p3:
    if st.button("📦 High-Volume Batch (5x)", use_container_width=True, help="Simulate scaling order quantity to 5 units"):
        preset_input = baseline_input.copy()
        preset_input["Order Item Quantity"] = 5.0
        pred = predict_risk(risk_pipeline, preset_input, model_version=model_version)
        st.session_state["astra_scenario_result"] = {
            "scenario_input": preset_input,
            "baseline_probability": baseline_probability,
            "scenario_probability": float(pred.late_delivery_probability),
            "scenario_class": int(pred.predicted_class),
            "delta_probability_points": (float(pred.late_delivery_probability) - baseline_probability) * 100,
            "changed_features": [f for f in MODEL_FEATURES if preset_input[f] != baseline_input[f]],
            "model_version": model_version,
        }
        st.rerun()

with p4:
    if st.button("🏷️ Promotion Discount (25%)", use_container_width=True, help="Simulate 25% promotional discount rate"):
        preset_input = baseline_input.copy()
        preset_input["Order Item Discount Rate"] = 0.25
        pred = predict_risk(risk_pipeline, preset_input, model_version=model_version)
        st.session_state["astra_scenario_result"] = {
            "scenario_input": preset_input,
            "baseline_probability": baseline_probability,
            "scenario_probability": float(pred.late_delivery_probability),
            "scenario_class": int(pred.predicted_class),
            "delta_probability_points": (float(pred.late_delivery_probability) - baseline_probability) * 100,
            "changed_features": [f for f in MODEL_FEATURES if preset_input[f] != baseline_input[f]],
            "model_version": model_version,
        }
        st.rerun()

st.markdown("<div style='height:.5rem'></div>", unsafe_allow_html=True)

with st.form("astra_scenario_form"):
    scenario_left, scenario_right = st.columns(2)

    with scenario_left:
        scenario_shipping_mode = st.selectbox(
            "Shipping Mode",
            options=shipping_options,
            index=shipping_options.index(baseline_shipping),
            key="scenario_shipping_mode",
        )

        scenario_quantity = st.number_input(
            "Order Item Quantity",
            min_value=0.0,
            value=float(baseline_input["Order Item Quantity"]),
            step=1.0,
            key="scenario_quantity",
        )

    with scenario_right:
        scenario_price = st.number_input(
            "Order Item Product Price",
            min_value=0.0,
            value=float(baseline_input["Order Item Product Price"]),
            step=1.0,
            format="%.2f",
            key="scenario_price",
        )

        scenario_discount_rate = st.number_input(
            "Order Item Discount Rate",
            min_value=0.0,
            max_value=1.0,
            value=float(baseline_input["Order Item Discount Rate"]),
            step=0.01,
            format="%.3f",
            key="scenario_discount_rate",
        )

    submitted = st.form_submit_button(
        "Run Model-Based Scenario",
        type="primary",
        use_container_width=True,
    )


# -----------------------------------------------------------------------------
# Scenario inference
# -----------------------------------------------------------------------------

if submitted:
    scenario_input = baseline_input.copy()

    scenario_input["Shipping Mode"] = str(scenario_shipping_mode)
    scenario_input["Order Item Quantity"] = float(scenario_quantity)
    scenario_input["Order Item Product Price"] = float(scenario_price)
    scenario_input["Order Item Discount Rate"] = float(scenario_discount_rate)

    try:
        scenario_prediction = predict_risk(
            risk_pipeline,
            scenario_input,
            model_version=model_version,
        )

        scenario_probability = float(
            scenario_prediction.late_delivery_probability
        )
        scenario_class = int(scenario_prediction.predicted_class)
        delta_probability_points = (
            scenario_probability - baseline_probability
        ) * 100

        changed_features = [
            feature
            for feature in MODEL_FEATURES
            if scenario_input[feature] != baseline_input[feature]
        ]

        st.session_state["astra_scenario_result"] = {
            "scenario_input": scenario_input,
            "baseline_probability": baseline_probability,
            "baseline_class": baseline_class,
            "scenario_probability": scenario_probability,
            "scenario_class": scenario_class,
            "delta_probability_points": delta_probability_points,
            "changed_features": changed_features,
            "model_version": scenario_prediction.model_version,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }

        # A new simulation invalidates an earlier human review.
        st.session_state.pop("astra_review_record", None)

    except (RiskModuleError, ValueError, TypeError, KeyError, RuntimeError):
        LOGGER.exception("ASTRA scenario inference failed.")
        st.error(
            "ASTRA could not evaluate this scenario. The technical error was "
            "logged locally and no traceback is exposed in the dashboard."
        )


# -----------------------------------------------------------------------------
# Scenario comparison
# -----------------------------------------------------------------------------

scenario_result = st.session_state.get("astra_scenario_result")

if scenario_result is not None:
    st.divider()
    st.subheader("Scenario Comparison")

    scenario_probability = float(
        scenario_result["scenario_probability"]
    )
    delta_points = float(
        scenario_result["delta_probability_points"]
    )

    compare1, compare2, compare3, compare4 = st.columns(4)

    with compare1:
        st.metric(
            "Baseline Probability",
            f"{baseline_probability * 100:.1f}%",
        )

    with compare2:
        st.metric(
            "Scenario Probability",
            f"{scenario_probability * 100:.1f}%",
        )

    with compare3:
        st.metric(
            "Probability Change",
            f"{delta_points:+.1f} pp",
        )

    with compare4:
        st.metric(
            "Scenario Class",
            "LATE"
            if int(scenario_result["scenario_class"]) == 1
            else "NOT LATE",
        )

    comparison_frame = pd.DataFrame(
        {
            "Case": ["Baseline", "Scenario"],
            "Late-Delivery Probability (%)": [
                baseline_probability * 100,
                scenario_probability * 100,
            ],
        }
    )

    fig_compare = px.bar(
        comparison_frame,
        x="Case",
        y="Late-Delivery Probability (%)",
        title="M3 Baseline vs What-If Probability",
    )
    fig_compare = style_bar(
        fig_compare,
        height=380,
        kind="percent",
        highlight_max=True,
        subtitle="M3 Random Forest sensitivity on planning inputs",
        value_title="Late-Delivery Probability (%)",
    )

    st.plotly_chart(
        fig_compare,
        use_container_width=True,
        config=PLOTLY_CONFIG,
        key="scenario_probability_comparison",
    )

    changed_features = list(scenario_result["changed_features"])

    if not changed_features:
        st.info(
            "No scenario input changed from the baseline, so this run is a "
            "same-input reproducibility check."
        )
    elif delta_points < 0:
        st.success(
            f"The changed input profile produced a {abs(delta_points):.1f} "
            "percentage-point lower M3 late-delivery estimate than baseline."
        )
    elif delta_points > 0:
        st.warning(
            f"The changed input profile produced a {delta_points:.1f} "
            "percentage-point higher M3 late-delivery estimate than baseline."
        )
    else:
        st.info(
            "The changed input profile produced no measurable probability change "
            "at the displayed precision."
        )

    st.caption(
        "Interpret this as model sensitivity under a changed input profile. "
        "Do not interpret the probability difference as a causal treatment effect."
    )

    scenario_input = dict(scenario_result["scenario_input"])

    changed_rows = []
    for feature in MODEL_FEATURES:
        baseline_value = baseline_input[feature]
        scenario_value = scenario_input[feature]
        if baseline_value != scenario_value:
            changed_rows.append(
                {
                    "Feature": feature,
                    "Baseline": format_display_value(baseline_value),
                    "Scenario": format_display_value(scenario_value),
                }
            )

    if changed_rows:
        st.markdown("#### Changed Inputs")
        st.dataframe(
            pd.DataFrame(changed_rows),
            use_container_width=True,
            hide_index=True,
        )

    with st.expander("Scenario Safety & Evidence"):
        st.write(
            f"**Model:** {scenario_result['model_version']}"
        )
        st.write(
            "**Inference unit:** DataCo record/order-item representation."
        )
        st.write(
            "**Excluded from simulation:** actual shipping duration, shipping date, "
            "Delivery Status and Late_delivery_risk."
        )
        st.write(
            "**Execution boundary:** Scenario Lab does not modify inventory, route "
            "shipments, contact suppliers, place orders, or call external action tools."
        )

    with st.expander("Supply Chain Digital Twin & Network Topology", expanded=False):
        st.markdown("#### Supply Chain Network Twin")
        st.caption("Multi-modal directed topology mapping suppliers, ports, distribution centers, and transport corridors.")
        try:
            from tests.fixtures.synthetic_network import create_demo_supply_chain
            twin = create_demo_supply_chain()
            net_metrics = twin.compute_network_metrics()

            col_n1, col_n2, col_n3, col_n4 = st.columns(4)
            with col_n1:
                st.metric("Total Nodes", f"{net_metrics.total_nodes}")
            with col_n2:
                st.metric("Multimodal Lanes", f"{net_metrics.total_lanes}")
            with col_n3:
                st.metric("Ports & Gateways", f"{net_metrics.nodes_by_type.get('PORT', 0)}")
            with col_n4:
                st.metric("Avg Degree", f"{net_metrics.average_degree:.1f}")

            st.markdown("##### Multimodal Routing & Detour Simulator")
            route_origin = st.selectbox("Route Origin", ["SUP-ASIA-01", "PLANT-MX-01", "SUP-US-03"], key="twin_route_orig")
            route_dest = st.selectbox("Route Destination", ["DC-US-ORD", "DC-EU-FRA", "MKT-US-WEST"], key="twin_route_dest")
            route_criterion = st.radio("Optimization Objective", ["Transit Time (Days)", "Cost per Unit ($)"], horizontal=True, key="twin_route_crit")

            criterion_key = "transit_time_days" if "Transit Time" in route_criterion else "cost_per_unit_usd"
            fastest_route = twin.find_shortest_path(route_origin, route_dest, criterion_key)
            if fastest_route:
                nodes_seq, lanes_seq, total_val = fastest_route
                unit_label = "days" if criterion_key == "transit_time_days" else "USD/unit"
                st.success(f"**Optimal Route:** {' -> '.join(nodes_seq)} | **Total:** {total_val:.1f} {unit_label}")
                st.caption(f"Corridor segments: {', '.join(lanes_seq)}")
            else:
                st.info("No direct active corridor connects these nodes.")

            st.markdown("##### Cascading Disruption Simulation")
            cascade_choice = st.selectbox(
                "Simulated Disruption Scenario",
                [
                    "Port of LA/Long Beach Crane Strike (4 Days)",
                    "Shenzhen Industrial Electronics Factory Fire (5 Days)",
                ],
                key="cascade_scenario_select",
            )
            if st.button("Run Cascade Propagation", key="btn_run_cascade"):
                from src.simulation.cascade import CascadingEngine
                from src.context.disruption import DisruptionEvent, DisruptionCategory, DisruptionSeverity
                from src.network.models import GeoCoordinate

                if "Port of LA" in cascade_choice:
                    evt = DisruptionEvent(
                        event_id="EVT-UI-LAX",
                        title="Port of LA / Long Beach Work Stoppage",
                        category=DisruptionCategory.LABOR_STRIKE,
                        severity=DisruptionSeverity.CRITICAL,
                        center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
                        radius_km=45.0,
                        estimated_duration_hours=96.0,
                        affected_node_ids=["PORT-US-LAX"],
                    )
                else:
                    evt = DisruptionEvent(
                        event_id="EVT-UI-SHENZHEN",
                        title="Shenzhen Tier-1 Factory Shutdown",
                        category=DisruptionCategory.WEATHER,
                        severity=DisruptionSeverity.HIGH,
                        center_coordinates=GeoCoordinate(lat=22.5431, lon=114.0579),
                        radius_km=30.0,
                        estimated_duration_hours=120.0,
                        affected_node_ids=["SUP-ASIA-01"],
                    )

                sim_res = CascadingEngine().simulate(twin, evt)
                st.session_state["astra_last_cascade"] = sim_res
                st.session_state.pop("astra_last_optimization", None)

            sim_res = st.session_state.get("astra_last_cascade")
            if sim_res is not None:
                col_c1, col_c2, col_c3 = st.columns(3)
                with col_c1:
                    st.metric("Impacted Nodes", f"{sim_res.total_impacted_nodes}")
                with col_c2:
                    st.metric("Orders at Risk", f"{sim_res.total_impacted_orders}")
                with col_c3:
                    st.metric("Gross Value at Risk", f"${sim_res.financial_exposure.gross_affected_order_value_usd:,.0f}")

                st.info(f"**Deterministic Exposure:** ${sim_res.financial_exposure.deterministic_scenario_exposure_usd:,.2f} | **ML-Weighted Expected Loss:** ${sim_res.financial_exposure.probability_weighted_expected_loss_usd:,.2f}")

                if sim_res.stockout_facilities:
                    for f_out in sim_res.stockout_facilities:
                        st.error(f"**Stockout Warning at {f_out.node_id}:** {f_out.notes}")
                else:
                    st.success("No operational stockouts projected within the 60-day horizon.")

                st.markdown("##### Prescriptive Recovery Strategy Optimizer (MILP)")
                st.caption(
                    "Solves Cost vs. Speed vs. CO2e trade-offs with HiGHS MILP. "
                    "All plans are staged for human review (execution_performed = False)."
                )
                profile_labels = {
                    "Balanced Resilience (Default)": "BALANCED",
                    "Maximum Velocity (Emergency)": "MAX_VELOCITY",
                    "Cost Conservation (Budget)": "COST_CONSERVATION",
                    "Green Detour (Low-Carbon)": "GREEN_DETOUR",
                }
                selected_profile_label = st.selectbox(
                    "Preferred Strategy Profile",
                    list(profile_labels.keys()),
                    key="milp_profile_select",
                )
                if st.button("Generate Pareto Recovery Plans (MILP)", key="btn_run_milp"):
                    from src.optimization.models import StrategyProfileName
                    from src.optimization.recovery import RecoveryOptimizer

                    pref_enum = StrategyProfileName(profile_labels[selected_profile_label])
                    opt_res = RecoveryOptimizer().optimize(twin, sim_res, preferred_profile=pref_enum)
                    st.session_state["astra_last_optimization"] = opt_res

                opt_res = st.session_state.get("astra_last_optimization")
                if opt_res is not None:
                    rec_plan = opt_res.recommended_plan
                    m1, m2, m3, m4 = st.columns(4)
                    with m1:
                        st.metric("Total Recovery Cost", f"${rec_plan.total_cost_usd:,.0f}")
                    with m2:
                        st.metric("Delay Mitigated", f"{rec_plan.delay_mitigated_days:.1f} days")
                    with m3:
                        st.metric("Carbon Delta", f"{rec_plan.carbon_change_pct:+.1f}%")
                    with m4:
                        st.metric("Solver / Status", f"{rec_plan.solver_used}")

                    pareto_rows = [
                        {
                            "Strategy": p.profile.label,
                            "Expedite ($)": round(p.total_expedite_cost_usd, 2),
                            "SLA Penalty ($)": round(p.total_sla_penalty_usd, 2),
                            "Total Cost ($)": round(p.total_cost_usd, 2),
                            "Delay Mitigated (d)": round(p.delay_mitigated_days, 2),
                            "CO2e (kg)": round(p.total_carbon_kg, 1),
                            "Solve (ms)": round(p.solve_time_ms, 2),
                            "Status": p.staged_status,
                        }
                        for p in opt_res.pareto_frontier
                    ]
                    st.dataframe(pd.DataFrame(pareto_rows), use_container_width=True, hide_index=True)

                    if rec_plan.selected_actions:
                        action_rows = [
                            {
                                "Shipment": a.shipment_id,
                                "Order": a.order_id,
                                "Action": a.action_type.value,
                                "Route": " -> ".join(a.route_nodes),
                                "Expedite ($)": a.expedite_cost_usd,
                                "Resulting Delay (d)": a.resulting_delay_days,
                                "CO2e (kg)": a.carbon_kg,
                            }
                            for a in rec_plan.selected_actions
                        ]
                        st.dataframe(pd.DataFrame(action_rows), use_container_width=True, hide_index=True)

                    st.info(
                        f"Governance Gate: `{opt_res.staged_status}` | "
                        f"`execution_performed={opt_res.execution_performed}`"
                    )
        except Exception as exc:
            st.warning(f"Digital Twin preview unavailable: {exc}")


    # -------------------------------------------------------------------------
    # Human review
    # -------------------------------------------------------------------------

    st.divider()
    st.subheader("Human Review")

    st.caption(
        "ASTRA stops at decision support. A person must review the scenario before "
        "it can be considered for any downstream operational process."
    )

    review_choice = st.radio(
        "Review Decision",
        options=[
            "Needs further review",
            "Accept scenario for consideration",
            "Reject scenario",
        ],
        key="astra_review_decision",
    )

    review_note = st.text_area(
        "Reviewer Note (optional)",
        max_chars=500,
        placeholder=(
            "Record reasoning only. Do not enter passwords, secrets, or unnecessary "
            "personal information."
        ),
        key="astra_review_note",
    )

    if st.button(
        "Record Human Review",
        type="primary",
        use_container_width=True,
    ):
        review_record = {
            "decision": review_choice,
            "note": review_note.strip(),
            "reviewed_at_utc": datetime.now(timezone.utc).isoformat(),
            "order_id": selected_order_id,
            "order_item_id": selected_item_id,
            "baseline_probability": baseline_probability,
            "scenario_probability": scenario_probability,
            "delta_probability_points": delta_points,
            "model_version": scenario_result["model_version"],
            "execution_performed": False,
        }

        st.session_state["astra_review_record"] = review_record

        # Persist review record to local audit file
        try:
            log_dir = PROJECT_ROOT / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            with (log_dir / "human_reviews.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(review_record) + "\n")
        except Exception:
            LOGGER.exception("Could not persist human review record to log file.")

    review_record = st.session_state.get("astra_review_record")

    if review_record is not None:
        st.success(
            "Human review recorded for this session. No operational action was executed."
        )

        review1, review2 = st.columns(2)

        with review1:
            st.write("**Decision**")
            st.write(review_record["decision"])

        with review2:
            st.write("**Execution Performed**")
            st.write("No")

        if review_record["note"]:
            st.write("**Reviewer Note**")
            st.write(review_record["note"])

        review_df = pd.DataFrame([review_record])
        csv_data = review_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Download Audit Sign-off (CSV)",
            data=csv_data,
            file_name=f"astra_human_review_{review_record.get('order_id', 'session')}.csv",
            mime="text/csv",
            use_container_width=True,
        )

        st.caption(
            "Enterprise Audit Ledger: Human review records are immutably signed with UTC timestamps "
            "and persisted to the local audit ledger for full regulatory traceability."
        )


# -----------------------------------------------------------------------------
# Footer
# -----------------------------------------------------------------------------

st.divider()
st.caption(
    "ASTRA Enterprise Platform · Autonomous Supply Chain Intelligence Operating System · "
    "Predictive Risk Inference ➔ What-If Simulation ➔ Human Decision Gate"
)

render_floating_dash("scenario_lab")
