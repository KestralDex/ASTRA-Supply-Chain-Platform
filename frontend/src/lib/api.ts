export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export interface HealthResponse {
  status: string;
  api_version: string;
  model_loaded: boolean;
  model_metadata: {
    model_name?: string;
    model_version?: string;
    training_timestamp?: string;
    dataset?: string;
    target?: string;
    prediction_moment?: string;
    features_categorical?: string[];
    features_numeric?: string[];
    metrics_test_set?: {
      accuracy: number;
      precision: number;
      recall: number;
      f1: number;
      roc_auc: number;
      n_samples: number;
    };
    known_limitations?: string[];
  };
  dataset_available: boolean;
  dataset_path: string;
  dataset_rows: number;
  timestamp_utc: string;
}

export interface RiskPredictPayload {
  "Shipping Mode": string;
  Type: string;
  Market: string;
  "Customer Segment": string;
  "Category Name": string;
  "Department Name": string;
  "Order Item Quantity": number;
  "Order Item Product Price": number;
  "Order Item Discount Rate": number;
  order_hour?: number;
  order_dayofweek?: number;
  "Order Region"?: string;
}

export interface FeatureExplanation {
  feature: string;
  value: string | number;
  importance: number;
  impact_direction: string;
  note: string;
}

export interface RiskPredictResponse {
  late_delivery_probability: number;
  predicted_class: number;
  risk_tier: "LOW" | "MEDIUM" | "HIGH";
  model_version: string;
  threshold_note: string;
  feature_explanations: FeatureExplanation[];
}

export interface GroupRateRow {
  category: string;
  sample_count: number;
  positive_count: number;
  positive_rate: number;
  low_sample_warning: boolean;
}

export interface LeakageMetricSet {
  label: string;
  features_used: string[];
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  roc_auc: number;
  n_train: number;
  n_test: number;
  notes: string;
}

export interface EdaSummaryResponse {
  dataset_name: string;
  total_rows: number;
  late_delivery_count: number;
  late_delivery_rate: number;
  avg_order_value_usd: number;
  date_range: { min: string; max: string };
  distributions: {
    shipping_mode: GroupRateRow[];
    market: GroupRateRow[];
    payment_type: GroupRateRow[];
    customer_segment: GroupRateRow[];
  };
  sample_orders: Record<string, string | number>[];
  leakage_comparison: {
    clean_split: LeakageMetricSet;
    leaked_split: LeakageMetricSet;
    explanation: string;
  };
}

export interface TwinNode {
  node_id: string;
  name: string;
  node_type: string;
  coordinates: { lat: number; lon: number };
  country: string;
  city: string;
  region: string;
  capacity_per_day: number;
  current_dwell_days: number;
  current_inventory_units: number | null;
  daily_demand_units: number | null;
  operating_status: string;
  data_source: string;
}

export interface TwinLane {
  lane_id: string;
  origin_node_id: string;
  destination_node_id: string;
  mode: string;
  transit_time_days: number;
  cost_per_unit_usd: number;
  carbon_kg_per_unit: number;
  capacity_units_per_day: number;
  distance_km: number;
  is_active: boolean;
  congestion_factor: number;
}

export interface TwinShipment {
  shipment_id: string;
  order_id: string;
  item_category: string;
  quantity: number;
  total_value_usd: number;
  scheduled_days: number;
  current_node_id: string;
  destination_node_id: string;
  active_lane_id: string | null;
  predicted_delay_prob: number;
}

export interface NetworkTwinResponse {
  name: string;
  graph_id?: string;
  graph_used?: string;
  metrics: {
    total_nodes: number;
    total_lanes: number;
    nodes_by_type: Record<string, number>;
    lanes_by_mode: Record<string, number>;
    isolated_nodes: string[];
    bottleneck_nodes: string[];
    average_degree: number;
  };
  nodes: TwinNode[];
  lanes: TwinLane[];
  shipments: TwinShipment[];
}

export type DatasetCategoryKey =
  | "GEOSPATIAL_INFRASTRUCTURE"
  | "WEATHER_CLIMATE"
  | "NATURAL_DISASTERS"
  | "MARITIME_TRANSPORT"
  | "TRADE_ECONOMICS"
  | "OPERATIONAL_SUPPLY_CHAINS"
  | "DISRUPTION_INTELLIGENCE";

export interface DatasetCatalogItem {
  dataset_id: string;
  name: string;
  provider: string;
  category: DatasetCategoryKey;
  provenance: "HISTORICAL_DATASET" | "BENCHMARK_REFERENCE" | "SYNTHETIC_DEMO" | "UNAVAILABLE";
  verification_status: "VERIFIED" | "DEMO_FIXTURE" | "NOT_CONNECTED";
  availability: "ACTIVE" | "UNAVAILABLE";
  geographic_coverage: string;
  historical_coverage: string;
  data_format: string;
  api_endpoint: string;
  update_frequency: string;
  last_ingested_utc: string | null;
  license: string;
  commercial_use: string;
  quality_score: number | null;
  completeness_pct: number | null;
  record_count: number;
  entity_scope: string[];
  description: string;
}

export interface WeatherHazardFeature {
  type: string;
  id: string;
  properties: {
    event: string;
    headline: string;
    severity: string;
    urgency: string;
    category: string;
    delay_hours: number;
    affected_corridors: string[];
    radius_km: number;
    effective: string;
    expires: string;
  };
  geometry: {
    type: "Point" | "Polygon";
    coordinates: number[] | number[][][];
  };
}

export interface FreightBenchmarkRow {
  origin_region: string;
  destination_region: string;
  transport_mode: string;
  standard_cost_per_unit_usd: number;
  expedited_cost_per_unit_usd: number;
  standard_transit_days: number;
  expedited_transit_days: number;
  co2e_kg_per_unit: number;
  daily_capacity_units: number;
  market_index: string;
  effective_quarter: string;
}

export interface EmissionsFactorRow {
  transport_mode: string;
  sub_mode: string;
  fuel_or_propulsion: string;
  co2e_g_per_tonne_km: number;
  co2e_kg_per_unit_1000km: number;
  source: string;
  standard: string;
}

export interface IntelligenceCatalogResponse {
  generated_at_utc: string;
  summary: {
    total_datasets: number;
    active_datasets: number;
    unavailable_datasets: number;
    avg_quality_score: number;
    total_indexed_records: number;
    twin_nodes_count: number;
    twin_lanes_count: number;
    weather_hazards_count: number;
  };
  datasets: DatasetCatalogItem[];
  weather_hazards: WeatherHazardFeature[];
  freight_benchmarks: FreightBenchmarkRow[];
  emissions_factors: EmissionsFactorRow[];
}

export interface CascadeSimulationRequest {
  disrupted_node_ids: string[];
  disrupted_lane_ids: string[];
  delay_hours: number;
  radius_km: number;
  category: string;
  severity: string;
  preferred_profile: string;
  max_depth: number;
}

export interface CascadeSimulationResponse {
  disruption_event: Record<string, unknown>;
  geofenced_node_ids: string[];
  cascade_result: {
    simulation_id: string;
    disruption_title: string;
    initial_shock_days: number;
    max_depth_reached: number;
    total_impacted_nodes: number;
    total_impacted_shipments: number;
    total_impacted_orders: number;
    impacted_nodes: Array<{
      node_id: string;
      node_name: string;
      node_type: string;
      level: number;
      propagation_path: string[];
      accumulated_delay_days: number;
    }>;
    stockout_facilities: Array<{
      node_id: string;
      node_name: string;
      doi_days: number | null;
      stockout_projected_day: number | null;
      shortage_duration_days: number;
      shortage_quantity_units: number;
      estimated_shortage_cost_usd: number;
    }>;
    financial_exposure: {
      gross_affected_order_value_usd: number;
      delay_penalty_exposure_usd: number;
      inventory_shortage_exposure_usd: number;
      deterministic_scenario_exposure_usd: number;
      probability_weighted_expected_loss_usd: number;
      unique_orders_count: number;
      unique_shipments_count: number;
    };
  };
  optimization_result: {
    pareto_frontier: Array<{
      plan_id: string;
      profile: { name: string; label: string; description: string };
      total_expedite_cost_usd: number;
      total_sla_penalty_usd: number;
      total_cost_usd: number;
      delay_mitigated_days: number;
      residual_delay_days: number;
      total_carbon_kg: number;
      carbon_change_pct: number;
      solver_used: string;
      solve_time_ms: number;
      execution_performed: boolean;
      selected_actions: Array<{
        shipment_id: string;
        order_id: string;
        action_type: string;
        route_nodes: string[];
        expedite_cost_usd: number;
        sla_penalty_usd: number;
        delay_mitigated_days: number;
        resulting_delay_days: number;
      }>;
    }>;
    recommended_plan: {
      plan_id: string;
      profile: { name: string; label: string; description: string };
      total_expedite_cost_usd: number;
      total_sla_penalty_usd: number;
      total_cost_usd: number;
      delay_mitigated_days: number;
      residual_delay_days: number;
      total_carbon_kg: number;
      carbon_change_pct: number;
      solver_used: string;
      execution_performed: boolean;
      selected_actions: Array<{
        shipment_id: string;
        order_id: string;
        action_type: string;
        route_nodes: string[];
        expedite_cost_usd: number;
        sla_penalty_usd: number;
        delay_mitigated_days: number;
        resulting_delay_days: number;
      }>;
    };
  };
  execution_performed: false;
}

export interface GovernanceApprovePayload {
  reviewer_id: string;
  decision: "APPROVED" | "REJECTED" | "DEFERRED";
  scenario_title: string;
  plan_id?: string | null;
  strategy_profile?: string | null;
  disrupted_nodes?: string[];
  risk_probability?: number | null;
  notes?: string;
}

export interface GovernanceLedgerEntry {
  review_id: string;
  timestamp_utc: string;
  reviewer_id: string;
  decision: "APPROVED" | "REJECTED" | "DEFERRED";
  scenario_title: string;
  plan_id?: string | null;
  strategy_profile?: string | null;
  disrupted_nodes: string[];
  risk_probability?: number | null;
  notes: string;
  execution_performed: false;
}

export interface GovernanceComplianceResponse {
  model_card: HealthResponse["model_metadata"];
  kpi_summary: {
    tracked_controls: number;
    implemented: number;
    inherent_by_design: number;
    non_applicable: number;
    release_status: string;
  };
  compliance_matrix: Array<{ requirement: string; status: string; control_position: string }>;
  security_controls: Array<{ control: string; detail: string }>;
  operational_boundaries: Array<{ code: string; detail: string }>;
  eu_ai_act_annex_iii: Array<{ article: string; status: string; evidence: string }>;
  nist_ai_rmf_mappings: Array<{ function: string; control: string; implementation: string }>;
}

export interface AuthUser {
  user_id: string;
  full_name: string;
  email: string;
  organization: string;
  role: string;
  token?: string | null;
}

export interface AuthSessionResponse {
  authenticated: boolean;
  user: AuthUser | null;
}

export interface ExplorerColumnInfo {
  name: string;
  type: "text" | "number" | "date" | "empty";
  missing: number;
}

export interface ExplorerDatasetProfile {
  id: string;
  title: string;
  description: string | null;
  category: string;
  entity_type?: string;
  priority?: number;
  origin: "MERCHANT" | "EXTERNAL" | "DEMONSTRATION" | "UNCLASSIFIED";
  status: string;
  record_count: number;
  columns: ExplorerColumnInfo[];
  hidden_sensitive_columns: string[];
  dimensions: string[];
  measures: string[];
  observation_period: [string, string] | null;
  quality: {
    completeness_pct: number | null;
    duplicate_rows: number | null;
  };
  provenance: {
    source: string | null;
    source_url?: string | null;
    file: string;
    version: string | null;
    collected_at: string | null;
    last_updated: string | null;
    licence: string | null;
    tenant: string | null;
    transformations: string[];
  };
  scenario_lab_ready: boolean;
}

export interface ExplorerUploadResponse {
  sync_id: string;
  dataset_id: string;
  entity_type: string;
  rows_received: number;
  rows_inserted: number;
  rows_deduplicated: number;
  profile: ExplorerDatasetProfile;
}

export interface ExplorerSyncLog {
  sync_id: string;
  tenant_id: string;
  dataset_id: string;
  source: string;
  status: "SUCCESS" | "PARTIAL" | "FAILED";
  rows_received: number;
  rows_inserted: number;
  rows_deduplicated: number;
  rows_rejected: number;
  started_at: string;
  finished_at: string;
  error_detail: string | null;
}

export interface ExplorerGeoFeature {
  dataset: string;
  line: number;
  label: string | null;
  lat: number;
  lon: number;
  origin: string;
  attributes: Record<string, string>;
  source: string | null;
  observed: string | null;
}

export interface ExplorerRelationship {
  from: string;
  to: string;
  relation: string;
  status: string;
  evidence: {
    key: string;
    matched_rows: number;
    rows_with_key: number;
  };
}

export interface ExplorerSnapshotResponse {
  generated_at: string;
  telemetry: {
    datasets: number;
    records: number;
    connected_sources: number;
    completeness_pct: number | null;
    last_sync: string | null;
    records_by_origin: Record<string, number>;
  };
  datasets: ExplorerDatasetProfile[];
  geography: ExplorerGeoFeature[];
  relationships: ExplorerRelationship[];
}

export interface ExplorerRecordsResponse {
  total: number;
  page: number;
  size: number;
  rows: Array<{
    values: Record<string, string>;
    provenance: {
      file: string;
      line: number;
      origin: string;
      record_id?: string;
      source?: string;
      source_url?: string | null;
      collected_at?: string;
      observed_at?: string | null;
      licence?: string;
      verification_status?: string;
    };
  }>;
}

export interface ExplorerAggregateResponse {
  dimension: string;
  measure: string | null;
  aggregation: "count" | "sum" | "avg" | "min" | "max";
  status: string;
  series: Array<{
    label: string;
    value: number;
  }>;
}

export interface MarketMapFeature {
  id: string;
  name: string;
  layer: string;
  node_type: string;
  lat: number;
  lon: number;
  country: string;
  city: string;
  region: string;
  capacity_per_day: number | null;
  dwell_days: number;
  source: string;
  verification: string;
  origin_type: string;
}

export interface MarketMapRoute {
  lane_id: string;
  from_id: string;
  to_id: string;
  from_name: string;
  to_name: string;
  from_lat: number;
  from_lon: number;
  to_lat: number;
  to_lon: number;
  mode: string;
  transit_time_days: number;
  cost_per_unit_usd: number;
  carbon_kg_per_unit: number;
}

export interface MarketDiscoveryResultItem {
  id: string;
  title: string;
  badge: string;
  subtitle: string;
  detail: string;
  score: number;
  lat: number;
  lon: number;
  origin_type: string;
}

export interface MarketPartnerCard {
  id: string;
  legal_name: string;
  category: string;
  country: string;
  city: string;
  region: string;
  address: string | null;
  website: string | null;
  public_contact: string | null;
  registration_id: string | null;
  services: string;
  source: string;
  last_checked: string;
  stage_completed: number;
  badge: string;
}

export interface MarketLogisticsOption {
  id: string;
  origin_region: string;
  destination_region: string;
  transport_mode: string;
  standard_cost_per_unit_usd: number;
  expedited_cost_per_unit_usd: number;
  standard_transit_days: number;
  expedited_transit_days: number;
  co2e_kg_per_unit: number;
  daily_capacity_units: number;
  market_index: string;
  effective_quarter: string;
  note: string;
}

export interface MarketTradeIndicator {
  indicator: string;
  country_a: string;
  country_b: string;
  basis: string;
  source: string;
  connected: boolean;
}

export interface MarketSourceItem {
  id: string;
  name: string;
  description: string;
  status: string;
  connected: boolean;
}

export interface MarketDiscoveryResponse {
  generated_at: string;
  query: string;
  intent: {
    category: string;
    destination: string;
    origin: string;
    mode: string;
    product: string;
  };
  external_connected_count: number;
  local_active_count: number;
  map_features: MarketMapFeature[];
  map_routes: MarketMapRoute[];
  results: MarketDiscoveryResultItem[];
  partners: MarketPartnerCard[];
  logistics_options: MarketLogisticsOption[];
  trade_indicators: MarketTradeIndicator[];
  external_sources: MarketSourceItem[];
  local_sources: MarketSourceItem[];
}

export interface SignupPayload {
  full_name: string;
  email: string;
  organization: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

const AUTH_TOKEN_KEY = "astra_token";
const AUTH_USER_KEY = "astra_user";

export function getStoredAuthUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(AUTH_USER_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function setStoredAuthSession(user: AuthUser): void {
  if (typeof window === "undefined") return;
  try {
    if (user.token) {
      window.sessionStorage.setItem(AUTH_TOKEN_KEY, user.token);
    }
    const { token: _omit, ...publicUser } = user;
    void _omit;
    window.sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(publicUser));
    window.localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

export function clearStoredAuthSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
    window.sessionStorage.removeItem(AUTH_USER_KEY);
    window.localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

const _inflightGets = new Map<string, Promise<unknown>>();

function dedupedGet<T>(path: string): Promise<T> {
  const existing = _inflightGets.get(path);
  if (existing) return existing as Promise<T>;
  const promise = apiFetch<T>(path).finally(() => {
    _inflightGets.delete(path);
  });
  _inflightGets.set(path, promise);
  return promise;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const isCredentialSubmit =
    path === "/api/auth/login" || path === "/api/auth/signup";
  const token =
    !isCredentialSubmit && typeof window !== "undefined"
      ? window.sessionStorage.getItem(AUTH_TOKEN_KEY)
      : null;
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    if (
      res.status === 401 &&
      typeof window !== "undefined" &&
      !isCredentialSubmit
    ) {
      clearStoredAuthSession();
      if (path !== "/api/auth/me" && path !== "/api/auth/session") {
        window.dispatchEvent(new Event("astra:unauthorized"));
      }
    }
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => dedupedGet<HealthResponse>("/api/health"),
  signup: async (payload: SignupPayload) => {
    const user = await apiFetch<AuthUser>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredAuthSession(user);
    return user;
  },
  login: async (payload: LoginPayload) => {
    const user = await apiFetch<AuthUser>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredAuthSession(user);
    return user;
  },
  logout: async () => {
    try {
      return await apiFetch<{ ok: boolean }>("/api/auth/logout", {
        method: "POST",
      });
    } finally {
      clearStoredAuthSession();
    }
  },
  me: () => apiFetch<AuthUser>("/api/auth/me"),
  session: () => dedupedGet<AuthSessionResponse>("/api/auth/session"),
  predictRisk: (payload: RiskPredictPayload) =>
    apiFetch<RiskPredictResponse>("/api/risk/predict", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  edaSummary: (limit = 50) => dedupedGet<EdaSummaryResponse>(`/api/eda/summary?limit=${limit}`),
  intelligenceCatalog: () => dedupedGet<IntelligenceCatalogResponse>("/api/intelligence/catalog"),
  explorerSnapshot: () => dedupedGet<ExplorerSnapshotResponse>("/api/explorer"),
  explorerSyncLogs: () =>
    dedupedGet<{ tenant_id: string; logs: ExplorerSyncLog[] }>("/api/explorer/sync-logs"),
  uploadExplorerCsv: async (payload: {
    file: File;
    title?: string;
    entity_type?: string;
    source?: string;
    licence?: string;
  }): Promise<ExplorerUploadResponse> => {
    const token =
      typeof window !== "undefined" ? window.sessionStorage.getItem("astra_token") : null;
    const form = new FormData();
    form.append("file", payload.file);
    if (payload.title) form.append("title", payload.title);
    if (payload.entity_type && payload.entity_type !== "auto") {
      form.append("entity_type", payload.entity_type);
    }
    if (payload.source) form.append("source", payload.source);
    if (payload.licence) form.append("licence", payload.licence);

    const res = await fetch(`${API_BASE_URL}/api/explorer/upload`, {
      method: "POST",
      credentials: "include",
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      body: form,
      cache: "no-store",
    });
    if (!res.ok) {
      let detail = `Upload failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (errBody?.detail) detail = String(errBody.detail);
      } catch {
        // ignore json parse error
      }
      throw new Error(detail);
    }
    return res.json() as Promise<ExplorerUploadResponse>;
  },
  explorerRecords: (params: {
    dataset: string;
    page?: number;
    size?: number;
    sort?: string | null;
    desc?: boolean;
    search?: string;
    start?: string;
    end?: string;
    filters?: Record<string, string>;
  }) => {
    const qs = new URLSearchParams();
    qs.set("dataset", params.dataset);
    if (params.page) qs.set("page", String(params.page));
    if (params.size) qs.set("size", String(params.size));
    if (params.sort) qs.set("sort", params.sort);
    if (params.desc) qs.set("desc", "1");
    if (params.search) qs.set("search", params.search);
    if (params.start) qs.set("start", params.start);
    if (params.end) qs.set("end", params.end);
    if (params.filters) {
      for (const [k, v] of Object.entries(params.filters)) {
        if (v !== "") qs.set(`f.${k}`, v);
      }
    }
    return apiFetch<ExplorerRecordsResponse>(`/api/records?${qs.toString()}`);
  },
  explorerAggregate: (params: {
    dataset: string;
    dimension: string;
    measure?: string | null;
    agg?: "count" | "sum" | "avg" | "min" | "max";
    limit?: number;
    search?: string;
    start?: string;
    end?: string;
    filters?: Record<string, string>;
  }) => {
    const qs = new URLSearchParams();
    qs.set("dataset", params.dataset);
    qs.set("dimension", params.dimension);
    if (params.measure) qs.set("measure", params.measure);
    if (params.agg) qs.set("agg", params.agg);
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.search) qs.set("search", params.search);
    if (params.start) qs.set("start", params.start);
    if (params.end) qs.set("end", params.end);
    if (params.filters) {
      for (const [k, v] of Object.entries(params.filters)) {
        if (v !== "") qs.set(`f.${k}`, v);
      }
    }
    return apiFetch<ExplorerAggregateResponse>(`/api/aggregate?${qs.toString()}`);
  },
  marketDiscovery: (params?: {
    q?: string;
    layer?: string;
    partner_type?: string;
    mode?: string;
    origin?: string;
    destination?: string;
    product?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set("q", params.q);
    if (params?.layer && params.layer !== "ALL") qs.set("layer", params.layer);
    if (params?.partner_type && params.partner_type !== "ALL")
      qs.set("partner_type", params.partner_type);
    if (params?.mode && params.mode !== "ALL") qs.set("mode", params.mode);
    if (params?.origin) qs.set("origin", params.origin);
    if (params?.destination) qs.set("destination", params.destination);
    if (params?.product && params.product !== "ALL")
      qs.set("product", params.product);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<MarketDiscoveryResponse>(`/api/market-discovery${suffix}`);
  },
  networkTwin: (graph: "demo_12" | "enterprise_21" = "demo_12") =>
    dedupedGet<NetworkTwinResponse>(`/api/network/twin?graph=${encodeURIComponent(graph)}`),
  simulateCascade: (payload: CascadeSimulationRequest) =>
    apiFetch<CascadeSimulationResponse>("/api/simulation/cascade", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  predictDuration: (payload: RiskPredictPayload) =>
    apiFetch<DurationPredictResponse>("/api/duration/predict", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  forecastDemand: (params?: { category?: string; market?: string }) => {
    const qs = new URLSearchParams();
    if (params?.category) qs.set("category", params.category);
    if (params?.market) qs.set("market", params.market);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<DemandForecastResponse>(`/api/forecast/demand${suffix}`);
  },
  scoreFraud: (payload: FraudScorePayload) =>
    apiFetch<FraudScoreResponse>("/api/fraud/score", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  routeNetwork: (payload: LatticeRoutePayload) =>
    apiFetch<LatticeRouteResponse>("/api/network/route", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  geofenceHazards: (graph: "demo_12" | "enterprise_21" = "demo_12") =>
    apiFetch<HaloGeofenceResponse>(`/api/hazards/geofence?graph=${encodeURIComponent(graph)}`),
  scoreAuralis: (payload: AuralisScorePayload) =>
    apiFetch<AuralisScoreResponse>("/api/simulation/auralis", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  calculateCarbon: (payload: VerdantCarbonPayload) =>
    apiFetch<VerdantCarbonResponse>("/api/carbon/calculate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  intelligenceModels: () =>
    apiFetch<IntelligenceModelsSummaryResponse>("/api/intelligence/models"),
  approveGovernance: (payload: GovernanceApprovePayload) =>
    apiFetch<GovernanceLedgerEntry>("/api/governance/approve", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  governanceLedger: () =>
    dedupedGet<{ total_entries: number; entries: GovernanceLedgerEntry[] }>("/api/governance/ledger"),
  governanceCompliance: () => dedupedGet<GovernanceComplianceResponse>("/api/governance/compliance"),
};

export interface DurationPredictResponse {
  predicted_days: number;
  p10_days: number;
  p50_days: number;
  p90_days: number;
  scheduled_days_reference: number;
  mode_median_baseline_days: number;
  expected_delay_vs_scheduled_days: number;
  model_version: string;
  data_classification: string;
  notice: string;
}

export interface DemandForecastPoint {
  horizon_week?: number;
  week_start: string;
  quantity?: number;
  p10?: number;
  p50?: number;
  p90?: number;
}

export interface DemandForecastResponse {
  series_id: string;
  category: string;
  market: string;
  selected_model: string;
  is_baseline: boolean;
  model_version: string;
  last_observed_date: string;
  raw_data_end_date: string;
  historical_demonstration: true;
  data_classification: string;
  label: string;
  backtest_metrics: {
    wape?: number | null;
    mase?: number | null;
    mae?: number | null;
    bias?: number | null;
    interval_coverage_80?: number | null;
  };
  history: Array<{ week_start: string; quantity: number }>;
  forecast: Array<{
    horizon_week: number;
    week_start: string;
    p10: number;
    p50: number;
    p90: number;
  }>;
  available_series: Array<{
    series_id: string;
    category: string;
    market: string;
    selected_model: string;
    is_baseline: boolean;
    wape?: number | null;
    mase?: number | null;
  }>;
}

export interface FraudScorePayload extends RiskPredictPayload {
  order_total_qty?: number;
  order_item_lines?: number;
  order_gross_amount?: number;
  order_net_amount?: number;
}

export interface FraudScoreResponse {
  fraud_probability: number;
  review_flag: boolean;
  review_action: "HUMAN_REVIEW_RECOMMENDED" | "NO_REVIEW_FLAG";
  auto_rejected: false;
  reasons: string[];
  dataset_artifact_note: string;
  model_version: string;
  data_classification: string;
}

export interface LatticeRoutePayload {
  graph_id?: "demo_12" | "enterprise_21";
  origin_node_id: string;
  destination_node_id: string;
  weight_by?: "transit_time_days" | "cost_per_unit_usd" | "carbon_kg_per_unit";
  excluded_nodes?: string[];
  excluded_lanes?: string[];
}

export interface LatticeRouteResponse {
  graph_id: string;
  graph_used: string;
  origin_node_id: string;
  destination_node_id: string;
  weight_by: string;
  reachable: boolean;
  node_path: string[];
  lane_path: string[];
  total_weight: number | null;
  upstream_dependencies_dest: string[];
  downstream_reach_origin: string[];
  data_label: "SYNTHETIC_DEMO";
}

export interface HaloGeofenceResponse {
  graph_id: string;
  graph_used: string;
  data_label: "SYNTHETIC_DEMO";
  alerts: Array<{
    alert_id: string;
    event_type: string;
    severity: string;
    headline: string;
    geometry_type: string;
    delay_hours: number;
    radius_km: number;
  }>;
  matches: Array<{
    hazard_id: string;
    node_id: string;
    node_name: string;
    distance_km: number;
    rule_used: string;
    fixture_label: string;
  }>;
}

export interface AuralisScorePayload {
  graph_id?: "demo_12" | "enterprise_21";
  hazard_id?: string | null;
  fallback_node_id?: string | null;
  preferred_profile?: string;
}

export interface AuralisScoreResponse {
  service_name: string;
  generated_at_utc: string;
  data_label: "SYNTHETIC_DEMO";
  graph_used: string;
  graph_id: string;
  accuracy_reported: false;
  inputs_used: Record<string, unknown>;
  rule_path: string[];
  assumptions: string[];
  ranked_nodes: Array<{
    node_id: string;
    node_name: string;
    node_type: string;
    tier_level: number;
    directly_geofenced: boolean;
    accumulated_delay_days: number;
    doi_days: number | null;
    shortage_cost_usd: number;
    exposure_score: number;
    propagation_path: string[];
  }>;
  ranked_lanes: Array<{
    lane_id: string;
    origin_node_id: string;
    destination_node_id: string;
    mode: string;
    transit_time_days: number;
    congestion_factor: number;
    exposure_score: number;
  }>;
  ranked_shipments: Array<{
    shipment_id: string;
    order_id: string;
    item_category: string;
    accumulated_delay_days: number;
    delay_exposure_usd: number;
    predicted_delay_prob: number;
    probability_provenance: Record<string, unknown>;
    expected_loss_usd: number;
  }>;
  financial_exposure: Record<string, number>;
  helm_recovery: Record<string, unknown>;
  execution_performed: false;
}

export interface VerdantCarbonPayload {
  transport_mode: string;
  distance_km: number;
  quantity_units?: number;
  weight_tonnes?: number | null;
  sub_mode?: string | null;
}

export interface VerdantCarbonResponse {
  transport_mode: string;
  sub_mode: string;
  fuel_or_propulsion: string;
  co2e_g_per_tonne_km: number;
  co2e_kg_per_unit_1000km: number;
  distance_km: number;
  quantity_units: number;
  weight_tonnes: number | null;
  calculation_basis: string;
  result_kg_co2e: number;
  unit: string;
  source: string;
  standard: string;
}

export interface IntelligenceModelsSummaryResponse {
  generated_at_utc: string;
  historical_data_notice: string;
  models: Record<string, any>;
}
