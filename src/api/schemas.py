"""Pydantic v2 schemas for the ASTRA FastAPI service."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str
    api_version: str
    model_loaded: bool
    model_metadata: dict[str, Any]
    dataset_available: bool
    dataset_path: str
    dataset_rows: int
    timestamp_utc: str


class RiskPredictRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    shipping_mode: str = Field(..., alias="Shipping Mode", examples=["Standard Class"])
    payment_type: str = Field(..., alias="Type", examples=["DEBIT"])
    market: str = Field(..., alias="Market", examples=["Europe"])
    customer_segment: str = Field(..., alias="Customer Segment", examples=["Consumer"])
    category_name: str = Field(..., alias="Category Name", examples=["Cleats"])
    department_name: str = Field(..., alias="Department Name", examples=["Apparel"])
    order_item_quantity: int = Field(..., alias="Order Item Quantity", ge=1, le=1000, examples=[2])
    order_item_product_price: float = Field(
        ..., alias="Order Item Product Price", gt=0, le=100000, examples=[120.0]
    )
    order_item_discount_rate: float = Field(
        ..., alias="Order Item Discount Rate", ge=0.0, le=1.0, examples=[0.1]
    )
    order_hour: int | None = Field(default=None, ge=0, le=23, examples=[14])
    order_dayofweek: int | None = Field(default=None, ge=0, le=6, examples=[2])
    order_region: str | None = Field(default=None, alias="Order Region", examples=["Western Europe"])


class FeatureExplanation(BaseModel):
    feature: str
    value: str | float | int
    importance: float
    impact_direction: str
    note: str


class RiskPredictResponse(BaseModel):
    late_delivery_probability: float
    predicted_class: int
    risk_tier: Literal["LOW", "MEDIUM", "HIGH"]
    model_version: str
    threshold_note: str
    feature_explanations: list[FeatureExplanation]


class GroupRateRow(BaseModel):
    category: str
    sample_count: int
    positive_count: int
    positive_rate: float
    low_sample_warning: bool


class LeakageMetricSet(BaseModel):
    label: str
    features_used: list[str]
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float
    n_train: int
    n_test: int
    notes: str


class LeakageComparison(BaseModel):
    clean_split: LeakageMetricSet
    leaked_split: LeakageMetricSet
    explanation: str


class EdaSummaryResponse(BaseModel):
    dataset_name: str
    total_rows: int
    late_delivery_count: int
    late_delivery_rate: float
    avg_order_value_usd: float
    date_range: dict[str, str]
    distributions: dict[str, list[GroupRateRow]]
    sample_orders: list[dict[str, Any]]
    leakage_comparison: LeakageComparison


class NetworkTwinResponse(BaseModel):
    name: str
    graph_id: str | None = None
    graph_used: str | None = None
    metrics: dict[str, Any]
    nodes: list[dict[str, Any]]
    lanes: list[dict[str, Any]]
    shipments: list[dict[str, Any]]


class DatasetCatalogItem(BaseModel):
    dataset_id: str
    name: str
    provider: str
    category: Literal[
        "GEOSPATIAL_INFRASTRUCTURE",
        "WEATHER_CLIMATE",
        "NATURAL_DISASTERS",
        "MARITIME_TRANSPORT",
        "TRADE_ECONOMICS",
        "OPERATIONAL_SUPPLY_CHAINS",
        "DISRUPTION_INTELLIGENCE",
    ]
    provenance: Literal[
        "HISTORICAL_DATASET",
        "BENCHMARK_REFERENCE",
        "SYNTHETIC_DEMO",
        "UNAVAILABLE",
    ]
    verification_status: Literal["VERIFIED", "DEMO_FIXTURE", "NOT_CONNECTED"]
    availability: Literal["ACTIVE", "UNAVAILABLE"]
    geographic_coverage: str
    historical_coverage: str
    data_format: str
    api_endpoint: str
    update_frequency: str
    last_ingested_utc: str | None = None
    license: str
    commercial_use: str
    quality_score: float | None = None
    completeness_pct: float | None = None
    record_count: int
    entity_scope: list[str] = Field(default_factory=list)
    description: str


class IntelligenceCatalogResponse(BaseModel):
    generated_at_utc: str
    summary: dict[str, Any]
    datasets: list[DatasetCatalogItem]
    weather_hazards: list[dict[str, Any]]
    freight_benchmarks: list[dict[str, Any]]
    emissions_factors: list[dict[str, Any]]


class CascadeSimulationRequest(BaseModel):
    disrupted_node_ids: list[str] = Field(default_factory=lambda: ["PORT-US-LAX"])
    disrupted_lane_ids: list[str] = Field(default_factory=list)
    delay_hours: float = Field(default=96.0, ge=1.0, le=720.0)
    radius_km: float = Field(default=45.0, ge=1.0, le=2000.0)
    category: str = Field(default="PORT_CONGESTION")
    severity: str = Field(default="HIGH")
    preferred_profile: str = Field(default="BALANCED")
    max_depth: int = Field(default=5, ge=1, le=10)


class CascadeSimulationResponse(BaseModel):
    disruption_event: dict[str, Any]
    geofenced_node_ids: list[str]
    cascade_result: dict[str, Any]
    optimization_result: dict[str, Any]
    execution_performed: Literal[False] = False


class GovernanceApproveRequest(BaseModel):
    reviewer_id: str = Field(..., min_length=2, max_length=120)
    decision: Literal["APPROVED", "REJECTED", "DEFERRED"]
    scenario_title: str = Field(default="Supply Chain Disruption Recovery Review")
    plan_id: str | None = None
    strategy_profile: str | None = None
    disrupted_nodes: list[str] = Field(default_factory=list)
    risk_probability: float | None = Field(default=None, ge=0.0, le=1.0)
    notes: str = Field(default="", max_length=1000)


class GovernanceLedgerEntry(BaseModel):
    review_id: str
    timestamp_utc: str
    reviewer_id: str
    decision: Literal["APPROVED", "REJECTED", "DEFERRED"]
    scenario_title: str
    plan_id: str | None = None
    strategy_profile: str | None = None
    disrupted_nodes: list[str] = Field(default_factory=list)
    risk_probability: float | None = None
    notes: str = ""
    execution_performed: Literal[False] = False


class GovernanceLedgerResponse(BaseModel):
    total_entries: int
    entries: list[GovernanceLedgerEntry]


class GovernanceComplianceResponse(BaseModel):
    model_card: dict[str, Any]
    kpi_summary: dict[str, Any]
    compliance_matrix: list[dict[str, str]]
    security_controls: list[dict[str, str]]
    operational_boundaries: list[dict[str, str]]
    eu_ai_act_annex_iii: list[dict[str, str]]
    nist_ai_rmf_mappings: list[dict[str, str]]


class SignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    organization: str = Field(default="Enterprise Ops", max_length=120)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class AuthUserResponse(BaseModel):
    user_id: str
    full_name: str
    email: str
    organization: str
    role: str
    token: str | None = None


class AuthSessionResponse(BaseModel):
    authenticated: bool
    user: AuthUserResponse | None = None


class DurationPredictResponse(BaseModel):
    predicted_days: float
    p10_days: float
    p50_days: float
    p90_days: float
    scheduled_days_reference: float
    mode_median_baseline_days: float
    expected_delay_vs_scheduled_days: float
    model_version: str
    data_classification: str
    notice: str


class DemandForecastResponse(BaseModel):
    series_id: str
    category: str
    market: str
    selected_model: str
    is_baseline: bool
    model_version: str
    last_observed_date: str
    raw_data_end_date: str
    historical_demonstration: Literal[True] = True
    data_classification: str
    label: str
    backtest_metrics: dict[str, Any]
    history: list[dict[str, Any]]
    forecast: list[dict[str, Any]]
    available_series: list[dict[str, Any]]


class FraudScoreRequest(RiskPredictRequest):
    order_total_qty: int | None = Field(default=None, ge=1, le=10000)
    order_item_lines: int | None = Field(default=None, ge=1, le=200)
    order_gross_amount: float | None = Field(default=None, ge=0.0)
    order_net_amount: float | None = Field(default=None, ge=0.0)


class FraudScoreResponse(BaseModel):
    fraud_probability: float
    review_flag: bool
    review_action: Literal["HUMAN_REVIEW_RECOMMENDED", "NO_REVIEW_FLAG"]
    auto_rejected: Literal[False] = False
    reasons: list[str]
    dataset_artifact_note: str
    model_version: str
    data_classification: str


class LatticeRouteRequest(BaseModel):
    graph_id: str = Field(default="demo_12")
    origin_node_id: str
    destination_node_id: str
    weight_by: Literal["transit_time_days", "cost_per_unit_usd", "carbon_kg_per_unit"] = "transit_time_days"
    excluded_nodes: list[str] = Field(default_factory=list)
    excluded_lanes: list[str] = Field(default_factory=list)


class LatticeRouteResponse(BaseModel):
    graph_id: str
    graph_used: str
    origin_node_id: str
    destination_node_id: str
    weight_by: str
    reachable: bool
    node_path: list[str] = Field(default_factory=list)
    lane_path: list[str] = Field(default_factory=list)
    total_weight: float | None = None
    upstream_dependencies_dest: list[str] = Field(default_factory=list)
    downstream_reach_origin: list[str] = Field(default_factory=list)
    data_label: Literal["SYNTHETIC_DEMO"] = "SYNTHETIC_DEMO"


class HaloGeofenceResponse(BaseModel):
    graph_id: str
    graph_used: str
    data_label: Literal["SYNTHETIC_DEMO"] = "SYNTHETIC_DEMO"
    alerts: list[dict[str, Any]]
    matches: list[dict[str, Any]]


class AuralisScoreRequest(BaseModel):
    graph_id: str = Field(default="demo_12")
    hazard_id: str | None = None
    fallback_node_id: str | None = Field(default="PORT-US-LAX")
    preferred_profile: str = Field(default="BALANCED")
    shipment_wink_inputs: dict[str, dict[str, Any]] | None = None


class AuralisScoreResponse(BaseModel):
    service_name: str
    generated_at_utc: str
    data_label: Literal["SYNTHETIC_DEMO"] = "SYNTHETIC_DEMO"
    graph_used: str
    graph_id: str
    accuracy_reported: Literal[False] = False
    inputs_used: dict[str, Any]
    rule_path: list[str]
    assumptions: list[str]
    ranked_nodes: list[dict[str, Any]]
    ranked_lanes: list[dict[str, Any]]
    ranked_shipments: list[dict[str, Any]]
    financial_exposure: dict[str, Any]
    helm_recovery: dict[str, Any]
    execution_performed: Literal[False] = False


class VerdantCarbonRequest(BaseModel):
    transport_mode: str = Field(..., examples=["OCEAN"])
    distance_km: float = Field(..., ge=0.0, examples=[10400.0])
    quantity_units: float = Field(default=1.0, ge=0.0)
    weight_tonnes: float | None = Field(default=None, ge=0.0)
    sub_mode: str | None = None


class VerdantCarbonResponse(BaseModel):
    transport_mode: str
    sub_mode: str
    fuel_or_propulsion: str
    co2e_g_per_tonne_km: float
    co2e_kg_per_unit_1000km: float
    distance_km: float
    quantity_units: float
    weight_tonnes: float | None = None
    calculation_basis: str
    result_kg_co2e: float
    unit: str
    source: str
    standard: str


class IntelligenceModelsSummaryResponse(BaseModel):
    generated_at_utc: str
    historical_data_notice: str
    models: dict[str, Any]
