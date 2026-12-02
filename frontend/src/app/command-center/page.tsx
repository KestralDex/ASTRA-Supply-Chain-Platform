"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpDown,
  Clock,
  Compass,
  Database,
  Gauge,
  Globe,
  Loader2,
  PanelRightOpen,
  Search,
  Send,
  ShieldAlert,
} from "lucide-react";
import {
  api,
  GovernanceLedgerEntry,
  HealthResponse,
  RiskPredictPayload,
  RiskPredictResponse,
} from "@/lib/api";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import { formatCurrency, formatPercent, cn } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  MetricTile,
  PanelHeader,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";
import { GeoNetworkMap } from "@/components/astra/GeoNetworkMap";
import { useDetailDrawer } from "@/components/DrawerContext";

const SHIPPING_MODES = ["Standard Class", "Second Class", "First Class", "Same Day"];
const PAYMENT_TYPES = ["DEBIT", "TRANSFER", "CASH", "PAYMENT"];
const MARKETS = ["Europe", "Pacific Asia", "USCA", "LATAM", "Africa"];
const SEGMENTS = ["Consumer", "Corporate", "Home Office"];
const CATEGORIES = [
  "Cleats",
  "Men's Footwear",
  "Women's Apparel",
  "Water Sports",
  "Cardio Equipment",
  "Indoor/Outdoor Games",
  "Fishing",
  "Camping & Hiking",
];
const DEPARTMENTS = ["Apparel", "Footwear", "Fan Shop", "Fitness", "Golf", "Outdoors"];

const DEFAULT_ORDER: RiskPredictPayload = {
  "Shipping Mode": "First Class",
  Type: "DEBIT",
  Market: "Pacific Asia",
  "Customer Segment": "Consumer",
  "Category Name": "Cleats",
  "Department Name": "Apparel",
  "Order Item Quantity": 3,
  "Order Item Product Price": 185.0,
  "Order Item Discount Rate": 0.1,
};

interface UnifiedOrderRow {
  id: string;
  product: string;
  destination: string;
  expectedDays: number;
  status: string;
  riskScore: number;
  riskTier: "LOW" | "MEDIUM" | "HIGH";
  valueUsd: number;
  source: "SYNTHETIC_TWIN" | "HISTORICAL_DATACO";
  raw: Record<string, unknown>;
}

function HeroRiskGauge({
  probability,
  tier,
}: {
  probability: number;
  tier: "LOW" | "MEDIUM" | "HIGH";
}) {
  const pct = Math.round(probability * 100);
  const radius = 78;
  const circumference = Math.PI * radius;
  const dashOffset = circumference * (1 - probability);

  const strokeColor =
    tier === "HIGH" ? "#F43F5E" : tier === "MEDIUM" ? "#F59E0B" : "#14B8A6";

  return (
    <div className="flex flex-col items-center justify-center py-4">
      <svg viewBox="0 0 220 124" className="w-64 overflow-visible">
        <path
          d="M 32 104 A 78 78 0 0 1 188 104"
          fill="none"
          stroke="rgba(255,255,255,0.08)"
          strokeWidth="14"
          strokeLinecap="round"
        />
        <path
          d="M 32 104 A 78 78 0 0 1 188 104"
          fill="none"
          stroke={strokeColor}
          strokeWidth="14"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          className="transition-all duration-500 ease-out"
        />
        <text
          x="110"
          y="88"
          textAnchor="middle"
          className="fill-white font-mono text-3xl font-semibold"
        >
          {pct}%
        </text>
        <text
          x="110"
          y="110"
          textAnchor="middle"
          className="fill-slate-400 font-sans text-[11px]"
        >
          Late-delivery probability
        </text>
      </svg>
    </div>
  );
}

export default function CommandCenterPage() {
  const router = useRouter();
  const { openDrawer } = useDetailDrawer();
  const {
    catalog,
    eda,
    twin,
    loading: intelLoading,
    error: intelError,
    refreshIntelligence,
    stageEntityForScenario,
    scenarioHistory,
  } = useIntelligenceLayer();

  const [viewMode, setViewMode] = useState<"DEMO" | "ONBOARDING">("DEMO");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [ledger, setLedger] = useState<GovernanceLedgerEntry[]>([]);
  const [healthError, setHealthError] = useState<string | null>(null);

  // Operations table filters
  const [orderSearch, setOrderSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState<"ALL" | "HIGH" | "MEDIUM" | "LOW">("ALL");
  const [sortAsc, setSortAsc] = useState(false);

  // Preserved Pre-Dispatch Risk Scorer state
  const [form, setForm] = useState<RiskPredictPayload>(DEFAULT_ORDER);
  const [prediction, setPrediction] = useState<RiskPredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  const loadOperationalState = () => {
    setHealthError(null);
    api
      .health()
      .then((data) => setHealth(data))
      .catch((err: Error) => setHealthError(err.message));
    api
      .governanceLedger()
      .then((res) => setLedger(res.entries))
      .catch(() => {});
  };

  const runPrediction = (payload: RiskPredictPayload) => {
    setPredicting(true);
    setPredictError(null);
    api
      .predictRisk(payload)
      .then((res) => setPrediction(res))
      .catch((err: Error) => setPredictError(err.message))
      .finally(() => setPredicting(false));
  };

  useEffect(() => {
    loadOperationalState();
    runPrediction(DEFAULT_ORDER);
  }, []);

  // Compute minimum inventory DOI deterministically from Twin nodes
  const minInventoryDoi = useMemo(() => {
    if (!twin) return null;
    let minDoi: number | null = null;
    for (const n of twin.nodes) {
      if (
        n.current_inventory_units != null &&
        n.daily_demand_units != null &&
        n.daily_demand_units > 0
      ) {
        const doi = n.current_inventory_units / n.daily_demand_units;
        minDoi = minDoi === null ? doi : Math.min(minDoi, doi);
      }
    }
    return minDoi !== null ? Number(minDoi.toFixed(1)) : null;
  }, [twin]);

  // Section B: Evidence-backed Priority Attention alerts
  const priorityAlerts = useMemo(() => {
    const alerts: Array<{
      id: string;
      urgency: "CRITICAL" | "HIGH" | "MEDIUM";
      what: string;
      affected: string;
      impact: string;
      nextAction: string;
      nodeId?: string;
      category?: string;
      delayHours?: number;
      radiusKm?: number;
      sourceLabel: string;
    }> = [];

    (catalog?.weather_hazards || []).forEach((hz) => {
      const isGeo = hz.properties.category === "Geo";
      const targetNode = isGeo ? "DC-JP-TYO" : "PORT-US-LAX";
      alerts.push({
        id: hz.id,
        urgency: hz.properties.severity === "Extreme" ? "CRITICAL" : "HIGH",
        what: hz.properties.event,
        affected: `${hz.properties.affected_corridors.join(", ")} (${targetNode})`,
        impact: `Estimated +${hz.properties.delay_hours}h transit shock within ${hz.properties.radius_km} km`,
        nextAction: "Simulate cascading delay and recovery reroutes in Scenario Lab",
        nodeId: targetNode,
        category: isGeo ? "GEOPOLITICAL" : "WEATHER",
        delayHours: hz.properties.delay_hours,
        radiusKm: hz.properties.radius_km,
        sourceLabel: "GeoJSON Hazard Fixture",
      });
    });

    (twin?.metrics.bottleneck_nodes || []).slice(0, 2).forEach((nodeId) => {
      const node = twin?.nodes.find((n) => n.node_id === nodeId);
      if (!node) return;
      alerts.push({
        id: `BN-${node.node_id}`,
        urgency: "MEDIUM",
        what: `Single-hub dependency at ${node.name}`,
        affected: `${node.node_id} (${node.city}, ${node.country})`,
        impact: `High network centrality; capacity ${node.capacity_per_day.toLocaleString()} units/day`,
        nextAction: "Inspect alternative corridors in Intelligence or simulate outage",
        nodeId: node.node_id,
        category: node.node_type === "PORT" ? "PORT_CONGESTION" : "LABOR_STRIKE",
        delayHours: 72,
        radiusKm: 50,
        sourceLabel: "Digital Twin Topology",
      });
    });

    return alerts;
  }, [catalog, twin]);

  // Section C: Unified Orders & Operations rows
  const orderRows = useMemo<UnifiedOrderRow[]>(() => {
    const rows: UnifiedOrderRow[] = [];

    (twin?.shipments || []).forEach((s) => {
      const prob = s.predicted_delay_prob;
      const tier = prob >= 0.65 ? "HIGH" : prob >= 0.35 ? "MEDIUM" : "LOW";
      rows.push({
        id: s.order_id,
        product: s.item_category,
        destination: s.destination_node_id,
        expectedDays: s.scheduled_days,
        status: s.active_lane_id ? "In transit" : "Staged",
        riskScore: prob,
        riskTier: tier,
        valueUsd: s.total_value_usd,
        source: "SYNTHETIC_TWIN",
        raw: s as unknown as Record<string, unknown>,
      });
    });

    (eda?.sample_orders || []).slice(0, 25).forEach((o, idx) => {
      const isLate = Number(o["Late_delivery_risk"]) === 1;
      rows.push({
        id: `ORD-${String(o["Order Id"] ?? idx)}`,
        product: String(o["Category Name"] ?? "General"),
        destination: `${String(o["Order Region"] ?? "Global")} (${String(o["Market"] ?? "")})`,
        expectedDays: 4,
        status: String(o["Shipping Mode"] ?? "Standard Class"),
        riskScore: isLate ? 0.85 : 0.18,
        riskTier: isLate ? "HIGH" : "LOW",
        valueUsd: Number(o["Order Item Total"] ?? 0),
        source: "HISTORICAL_DATACO",
        raw: o,
      });
    });

    const q = orderSearch.trim().toLowerCase();
    return rows
      .filter((r) => {
        if (riskFilter !== "ALL" && r.riskTier !== riskFilter) return false;
        if (!q) return true;
        return (
          r.id.toLowerCase().includes(q) ||
          r.product.toLowerCase().includes(q) ||
          r.destination.toLowerCase().includes(q) ||
          r.status.toLowerCase().includes(q)
        );
      })
      .sort((a, b) =>
        sortAsc ? a.riskScore - b.riskScore : b.riskScore - a.riskScore
      );
  }, [twin, eda, orderSearch, riskFilter, sortAsc]);

  // Section F: Recent Developments feed
  const recentDevelopments = useMemo(() => {
    const items: Array<{
      id: string;
      title: string;
      detail: string;
      source: string;
      timestamp: string;
      provenance: "VERIFIED" | "CONTEXTUAL" | "SYNTHETIC";
    }> = [];

    (catalog?.weather_hazards || []).forEach((hz) => {
      items.push({
        id: hz.id,
        title: hz.properties.event,
        detail: hz.properties.headline,
        source: hz.properties.category === "Geo" ? "USGS Fixture" : "NOAA Fixture",
        timestamp: hz.properties.effective,
        provenance: "SYNTHETIC",
      });
    });

    ledger.slice(0, 4).forEach((entry) => {
      items.push({
        id: entry.review_id,
        title: `Governance ${entry.decision.toLowerCase()}: ${entry.scenario_title}`,
        detail: entry.strategy_profile
          ? `Strategy: ${entry.strategy_profile} (execution_performed=False)`
          : "Human review recorded",
        source: "Governance Ledger",
        timestamp: entry.timestamp_utc,
        provenance: "VERIFIED",
      });
    });

    scenarioHistory.slice(0, 3).forEach((run) => {
      items.push({
        id: run.runId,
        title: `Scenario simulated: ${run.label}`,
        detail: `Exposure ${formatCurrency(
          run.result.cascade_result.financial_exposure
            .deterministic_scenario_exposure_usd
        )} · ${run.result.cascade_result.total_impacted_orders} orders`,
        source: "Scenario Lab",
        timestamp: run.createdAtUtc,
        provenance: "CONTEXTUAL",
      });
    });

    return items.sort(
      (a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
    );
  }, [catalog, ledger, scenarioHistory]);

  const inspectOrder = (row: UnifiedOrderRow) => {
    openDrawer({
      title: `Order ${row.id}`,
      subtitle: `${row.product} · ${row.destination}`,
      content: (
        <div className="space-y-4 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              tone={
                row.riskTier === "HIGH"
                  ? "crimson"
                  : row.riskTier === "MEDIUM"
                    ? "amber"
                    : "teal"
              }
            >
              {row.riskTier} risk ({Math.round(row.riskScore * 100)}%)
            </StatusBadge>
            <StatusBadge tone="violet">
              {row.source === "SYNTHETIC_TWIN" ? "Synthetic twin" : "Historical DataCo"}
            </StatusBadge>
          </div>
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-white/[0.08] bg-black/30 p-3.5">
            <div>
              <div className="text-[11px] text-slate-400">Status / Mode</div>
              <div className="mt-0.5 text-slate-100">{row.status}</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Order Value</div>
              <div className="mt-0.5 font-mono text-slate-100 tabular-nums">
                {formatCurrency(row.valueUsd)}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Scheduled Lead</div>
              <div className="mt-0.5 font-mono text-slate-100 tabular-nums">
                {row.expectedDays} days
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Destination</div>
              <div className="mt-0.5 text-slate-200">{row.destination}</div>
            </div>
          </div>
          <div className="rounded-xl border border-white/[0.08] bg-black/20 p-3">
            <div className="mb-1.5 text-[11px] text-slate-400">Raw record attributes</div>
            <pre className="max-h-56 overflow-auto font-mono text-[10px] text-slate-300">
              {JSON.stringify(row.raw, null, 2)}
            </pre>
          </div>
        </div>
      ),
    });
  };

  const inspectDrivers = () => {
    if (!prediction) return;
    openDrawer({
      title: "Risk driver breakdown",
      subtitle: `Model ${prediction.model_version} · Class ${prediction.predicted_class}`,
      content: (
        <div className="space-y-4">
          <div className="rounded-xl border border-white/[0.08] bg-white/[0.04] p-4 text-xs text-slate-300">
            {prediction.threshold_note}
          </div>
          <div className="space-y-3">
            {prediction.feature_explanations.map((item) => (
              <div
                key={item.feature}
                className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-3.5"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-white">{item.feature}</span>
                  <span className="font-mono text-sky-300 tabular-nums">
                    {(item.importance * 100).toFixed(1)}% weight
                  </span>
                </div>
                <div className="mt-1 font-mono text-xs text-slate-300">
                  Value: {String(item.value)}
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.08]">
                  <div
                    className="h-full rounded-full bg-sky-400"
                    style={{
                      width: `${Math.min(100, Math.round(item.importance * 220))}%`,
                    }}
                  />
                </div>
                <p className="mt-2 text-xs text-slate-400">{item.note}</p>
              </div>
            ))}
          </div>
        </div>
      ),
    });
  };

  const highRiskOrdersCount = orderRows.filter((r) => r.riskTier === "HIGH").length;

  return (
    <div className="space-y-6">
      {/* Header + View Mode Switch */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-white sm:text-4xl">
            Command Center
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-300/90 leading-relaxed">
            Operational overview of supply-chain health, active disruptions, orders at risk, and recommended next actions.
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-xl border border-white/[0.08] bg-black/40 p-1">
          <button
            type="button"
            onClick={() => setViewMode("DEMO")}
            className={cn(
              "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
              viewMode === "DEMO"
                ? "bg-sky-400 font-semibold text-slate-950"
                : "text-slate-400 hover:text-white"
            )}
          >
            Demo intelligence
          </button>
          <button
            type="button"
            onClick={() => setViewMode("ONBOARDING")}
            className={cn(
              "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
              viewMode === "ONBOARDING"
                ? "bg-sky-400 font-semibold text-slate-950"
                : "text-slate-400 hover:text-white"
            )}
          >
            Merchant onboarding
          </button>
        </div>
      </div>

      {(healthError || intelError) && (
        <AerospaceErrorBanner
          message={healthError || intelError || "Telemetry connection issue"}
          onRetry={() => {
            loadOperationalState();
            refreshIntelligence();
          }}
        />
      )}

      {/* 5. First-Time Merchant Onboarding View (No Fabricated KPIs) */}
      {viewMode === "ONBOARDING" ? (
        <TelemetryPanel>
          <PanelHeader
            title="Welcome to ASTRA"
            subtitle="Connect your business data to activate live supply-chain monitoring"
            badge={<StatusBadge tone="cyan">No merchant data uploaded</StatusBadge>}
          />
          <div className="grid grid-cols-1 gap-6 p-6 lg:grid-cols-3">
            <div className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-5 space-y-3">
              <div className="font-mono text-xs text-sky-300">Step 01 · My Data</div>
              <h3 className="text-base font-medium text-white">
                Upload orders, suppliers &amp; inventory
              </h3>
              <p className="text-xs leading-relaxed text-slate-400">
                Bring CSV, Excel, JSON, or ERP records into ASTRA to establish your suppliers, purchase orders, facilities, and baseline inventory coverage.
              </p>
              <Link
                href="/my-data"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-50"
              >
                <Database className="h-4 w-4" strokeWidth={1.5} />
                <span>Go to My Data</span>
              </Link>
            </div>

            <div className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-5 space-y-3">
              <div className="font-mono text-xs text-sky-300">Step 02 · Market Discovery</div>
              <h3 className="text-base font-medium text-white">
                Connect external market &amp; hazard feeds
              </h3>
              <p className="text-xs leading-relaxed text-slate-400">
                Select freight benchmarks, weather/hazard feeds, and authorized supplier directories with transparent licensing and provenance.
              </p>
              <Link
                href="/market-discovery"
                className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-medium text-white hover:bg-white/[0.1]"
              >
                <Globe className="h-4 w-4" strokeWidth={1.5} />
                <span>Explore Market Discovery</span>
              </Link>
            </div>

            <div className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-5 space-y-3">
              <div className="font-mono text-xs text-slate-400">Preview · Demo Mode</div>
              <h3 className="text-base font-medium text-white">
                Explore with historical DataCo + Twin
              </h3>
              <p className="text-xs leading-relaxed text-slate-400">
                Want to test ASTRA before uploading? Switch to Demo intelligence to inspect historical DataCo orders and the synthetic 12-node digital twin.
              </p>
              <button
                type="button"
                onClick={() => setViewMode("DEMO")}
                className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-medium text-white hover:bg-white/[0.1]"
              >
                <Compass className="h-4 w-4" strokeWidth={1.5} />
                <span>Switch to Demo Intelligence</span>
              </button>
            </div>
          </div>
        </TelemetryPanel>
      ) : (
        <>
          {/* A. Business Health Overview */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
            <MetricTile
              label="Active records"
              value={
                eda && twin
                  ? (eda.total_rows + twin.shipments.length).toLocaleString()
                  : "—"
              }
              sublabel="DataCo + Twin demo"
              tone="slate"
              loading={intelLoading}
            />
            <MetricTile
              label="Orders at risk"
              value={eda ? eda.late_delivery_count.toLocaleString() : "—"}
              sublabel={
                eda ? `${formatPercent(eda.late_delivery_rate)} historical late` : "Risk"
              }
              tone="crimson"
              loading={intelLoading}
            />
            <MetricTile
              label="Min inventory DOI"
              value={minInventoryDoi != null ? `${minInventoryDoi}d` : "Unavailable"}
              sublabel="Across twin nodes"
              tone="cyan"
              loading={intelLoading}
            />
            <MetricTile
              label="Supplier bottlenecks"
              value={twin?.metrics.bottleneck_nodes.length ?? "—"}
              sublabel="High-centrality hubs"
              tone="amber"
              loading={intelLoading}
            />
            <MetricTile
              label="Shipments in transit"
              value={twin?.shipments.length ?? "—"}
              sublabel="Synthetic twin lanes"
              tone="slate"
              loading={intelLoading}
            />
            <MetricTile
              label="Data freshness"
              value={
                health?.timestamp_utc
                  ? new Date(health.timestamp_utc).toLocaleTimeString([], {
                      hour: "2-digit",
                      minute: "2-digit",
                    })
                  : "—"
              }
              sublabel={health?.status === "healthy" ? "API synced" : "Checking"}
              tone="teal"
              loading={intelLoading}
            />
          </div>

          {/* B. Priority Attention + E. Recommended Actions */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <TelemetryPanel className="lg:col-span-7">
              <PanelHeader
                title="Priority attention"
                subtitle="Evidence-backed alerts from active hazard fixtures and network bottlenecks"
              />
              <div className="divide-y divide-white/[0.06]">
                {priorityAlerts.map((alert) => (
                  <div key={alert.id} className="space-y-2.5 px-6 py-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <AlertTriangle
                          className={cn(
                            "h-4 w-4",
                            alert.urgency === "CRITICAL"
                              ? "text-rose-400"
                              : alert.urgency === "HIGH"
                                ? "text-amber-400"
                                : "text-sky-400"
                          )}
                          strokeWidth={1.5}
                        />
                        <span className="text-sm font-medium text-white">
                          {alert.what}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge
                          tone={
                            alert.urgency === "CRITICAL"
                              ? "crimson"
                              : alert.urgency === "HIGH"
                                ? "amber"
                                : "cyan"
                          }
                        >
                          {alert.urgency}
                        </StatusBadge>
                        <span className="font-mono text-[10px] text-slate-400">
                          {alert.sourceLabel}
                        </span>
                      </div>
                    </div>
                    <div className="grid grid-cols-1 gap-1 text-xs text-slate-300 sm:grid-cols-2">
                      <div>
                        <span className="text-slate-500">Affected: </span>
                        {alert.affected}
                      </div>
                      <div>
                        <span className="text-slate-500">Impact: </span>
                        {alert.impact}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <span className="text-xs text-slate-400">{alert.nextAction}</span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            setRiskFilter("HIGH");
                            document
                              .getElementById("orders-operations-section")
                              ?.scrollIntoView({ behavior: "smooth" });
                          }}
                          className="rounded-lg border border-white/[0.08] bg-white/[0.04] px-2.5 py-1 text-[11px] text-slate-200 hover:bg-white/[0.08]"
                        >
                          View high-risk orders
                        </button>
                        {alert.nodeId && (
                          <button
                            type="button"
                            onClick={() => {
                              stageEntityForScenario({
                                entityType: "NODE",
                                id: alert.nodeId!,
                                label: alert.what,
                                suggestedCategory: alert.category,
                                suggestedDelayHours: alert.delayHours,
                                suggestedRadiusKm: alert.radiusKm,
                                suggestedSeverity:
                                  alert.urgency === "CRITICAL" ? "CRITICAL" : "HIGH",
                              });
                              router.push("/simulator");
                            }}
                            className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-950 hover:bg-sky-50"
                          >
                            <Send className="h-3 w-3" strokeWidth={1.5} />
                            Simulate recovery
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </TelemetryPanel>

            {/* E. Recommended Actions */}
            <TelemetryPanel className="lg:col-span-5">
              <PanelHeader
                title="Recommended actions"
                subtitle="Next workflow steps backed by current system observations"
              />
              <div className="space-y-3 p-5 text-xs">
                {[
                  {
                    title: "Upload merchant-owned operational records",
                    why: "Command Center is currently displaying DataCo historical demo data and the synthetic twin.",
                    href: "/my-data",
                    cta: "Open My Data",
                  },
                  {
                    title: "Inspect single-hub supplier dependencies",
                    why: `${twin?.metrics.bottleneck_nodes.length ?? 0} bottleneck nodes carry disproportionate downstream traffic.`,
                    href: "/intelligence",
                    cta: "Open Intelligence",
                  },
                  {
                    title: "Simulate Pacific coastal storm & port delay",
                    why: "Active GeoJSON hazard fixture projects +96h delay near PORT-US-LAX.",
                    href: "/simulator",
                    cta: "Open Scenario Lab",
                  },
                  {
                    title: "Review & approve recovery trade-offs",
                    why: `${ledger.length} governance reviews recorded; no autonomous actions executed.`,
                    href: "/decision-center",
                    cta: "Open Decision Center",
                  },
                ].map((rec) => (
                  <div
                    key={rec.title}
                    className="flex items-start justify-between gap-3 rounded-xl border border-white/[0.08] bg-white/[0.03] p-3.5"
                  >
                    <div className="space-y-1">
                      <div className="font-medium text-white">{rec.title}</div>
                      <p className="text-slate-400 leading-relaxed">{rec.why}</p>
                    </div>
                    <Link
                      href={rec.href}
                      className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-white/15 bg-white/[0.06] px-2.5 py-1.5 font-medium text-slate-100 hover:bg-white/[0.12]"
                    >
                      <span>{rec.cta}</span>
                      <ArrowRight className="h-3 w-3" strokeWidth={1.5} />
                    </Link>
                  </div>
                ))}
              </div>
            </TelemetryPanel>
          </div>

          {/* C. Orders & Operations Table */}
          <div id="orders-operations-section">
            <TelemetryPanel>
              <PanelHeader
                title="Orders & operations"
                subtitle="Click any order to open its operational detail drawer"
                badge={
                  <StatusBadge tone="slate">
                    {highRiskOrdersCount} high-risk
                  </StatusBadge>
                }
                actions={
                  <div className="flex flex-wrap items-end gap-2.5">
                    <div>
                      <label
                        htmlFor="cc-order-search"
                        className="mb-1 block text-[11px] text-slate-400"
                      >
                        Search orders
                      </label>
                      <div className="relative">
                        <Search
                          className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
                          strokeWidth={1.5}
                        />
                        <input
                          id="cc-order-search"
                          type="text"
                          value={orderSearch}
                          onChange={(e) => setOrderSearch(e.target.value)}
                          placeholder="Order ID, product, destination"
                          className="w-52 rounded-xl border border-white/[0.08] bg-black/40 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
                        />
                      </div>
                    </div>
                    <div>
                      <label
                        htmlFor="cc-risk-filter"
                        className="mb-1 block text-[11px] text-slate-400"
                      >
                        Risk tier
                      </label>
                      <select
                        id="cc-risk-filter"
                        value={riskFilter}
                        onChange={(e) =>
                          setRiskFilter(
                            e.target.value as "ALL" | "HIGH" | "MEDIUM" | "LOW"
                          )
                        }
                        className="rounded-xl border border-white/[0.08] bg-black/40 px-3 py-1.5 text-xs text-slate-100 focus:border-sky-400 focus:outline-none"
                      >
                        <option value="ALL">All tiers</option>
                        <option value="HIGH">High risk</option>
                        <option value="MEDIUM">Medium risk</option>
                        <option value="LOW">Low risk</option>
                      </select>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSortAsc((v) => !v)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-black/40 px-3 py-1.5 text-xs text-slate-300 hover:text-white"
                    >
                      <ArrowUpDown className="h-3.5 w-3.5" strokeWidth={1.5} />
                      <span>Sort risk</span>
                    </button>
                  </div>
                }
              />
              <div className="overflow-x-auto">
                {orderRows.length === 0 ? (
                  <div className="flex flex-col items-center justify-center gap-3 px-6 py-10 text-center">
                    <p className="text-sm text-slate-300">
                      No orders match your current filter.
                    </p>
                    <button
                      type="button"
                      onClick={() => {
                        setOrderSearch("");
                        setRiskFilter("ALL");
                      }}
                      className="rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950"
                    >
                      Reset order filters
                    </button>
                  </div>
                ) : (
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-white/[0.08] bg-black/30 text-[11px] text-slate-400">
                        <th className="px-4 py-2.5 font-medium">Order ID</th>
                        <th className="px-4 py-2.5 font-medium">Product</th>
                        <th className="px-4 py-2.5 font-medium">Destination</th>
                        <th className="px-4 py-2.5 font-medium">Status / Mode</th>
                        <th className="px-4 py-2.5 font-medium">Provenance</th>
                        <th className="px-4 py-2.5 text-right font-medium">Lead</th>
                        <th className="px-4 py-2.5 text-right font-medium">Value</th>
                        <th className="px-4 py-2.5 text-center font-medium">Risk</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05]">
                      {orderRows.slice(0, 14).map((row) => (
                        <tr
                          key={row.id}
                          onClick={() => inspectOrder(row)}
                          className="cursor-pointer hover:bg-white/[0.04]"
                        >
                          <td className="px-4 py-2.5 font-mono text-sky-300">
                            {row.id}
                          </td>
                          <td className="px-4 py-2.5 text-slate-200">{row.product}</td>
                          <td className="px-4 py-2.5 text-slate-300">
                            {row.destination}
                          </td>
                          <td className="px-4 py-2.5 text-slate-300">{row.status}</td>
                          <td className="px-4 py-2.5 font-mono text-[10px] text-slate-400">
                            {row.source === "SYNTHETIC_TWIN" ? "Twin demo" : "DataCo hist"}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono text-slate-300 tabular-nums">
                            {row.expectedDays}d
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono text-slate-200 tabular-nums">
                            {formatCurrency(row.valueUsd)}
                          </td>
                          <td className="px-4 py-2.5 text-center">
                            <StatusBadge
                              tone={
                                row.riskTier === "HIGH"
                                  ? "crimson"
                                  : row.riskTier === "MEDIUM"
                                    ? "amber"
                                    : "teal"
                              }
                            >
                              {row.riskTier}
                            </StatusBadge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </TelemetryPanel>
          </div>

          {/* D. Supply Chain Exposure + Preserved Pre-Dispatch ML Scorer */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <TelemetryPanel className="lg:col-span-7">
              <PanelHeader
                title="Supply chain geographic & market exposure"
                subtitle="Digital twin corridors overlaid with active GeoJSON hazard zones"
              />
              <div className="space-y-4 p-5">
                <GeoNetworkMap
                  nodes={twin?.nodes || []}
                  lanes={twin?.lanes || []}
                  hazards={catalog?.weather_hazards || []}
                  heightClass="h-[290px]"
                />
                {eda && (
                  <div className="h-[170px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={(eda.distributions.market || []).map((m) => ({
                          market: m.category,
                          latePct: Number((m.positive_rate * 100).toFixed(1)),
                        }))}
                        margin={{ top: 6, right: 12, left: 0, bottom: 4 }}
                      >
                        <CartesianGrid
                          strokeDasharray="3 3"
                          stroke="rgba(255,255,255,0.06)"
                          vertical={false}
                        />
                        <XAxis
                          dataKey="market"
                          tick={{ fontSize: 11, fill: "#94A3B8" }}
                        />
                        <YAxis
                          domain={[0, 100]}
                          tickFormatter={(v) => `${v}%`}
                          tick={{ fontSize: 11, fill: "#94A3B8" }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#040812",
                            borderColor: "rgba(255,255,255,0.1)",
                            fontSize: "12px",
                            color: "#E2E8F0",
                          }}
                        />
                        <Bar
                          dataKey="latePct"
                          name="Historical late rate %"
                          fill="#38BDF8"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            </TelemetryPanel>

            {/* Preserved Pre-Dispatch ML Risk Scorer */}
            <TelemetryPanel className="lg:col-span-5">
              <PanelHeader
                title="Pre-dispatch ML risk scorer"
                subtitle="RandomForest inference on order-time features (/api/risk/predict)"
                badge={<Gauge className="h-4 w-4 text-sky-400" strokeWidth={1.5} />}
              />
              <div className="space-y-4 p-5">
                {predictError && (
                  <AerospaceErrorBanner
                    message={predictError}
                    onRetry={() => runPrediction(form)}
                  />
                )}
                {prediction && (
                  <div className="rounded-xl border border-white/[0.08] bg-black/30 p-3">
                    <HeroRiskGauge
                      probability={prediction.late_delivery_probability}
                      tier={prediction.risk_tier}
                    />
                    <div className="flex items-center justify-between border-t border-white/[0.06] pt-2.5 text-xs">
                      <StatusBadge
                        tone={
                          prediction.risk_tier === "HIGH"
                            ? "crimson"
                            : prediction.risk_tier === "MEDIUM"
                              ? "amber"
                              : "teal"
                        }
                      >
                        {prediction.risk_tier} risk tier
                      </StatusBadge>
                      <button
                        type="button"
                        onClick={inspectDrivers}
                        className="inline-flex items-center gap-1.5 text-xs text-sky-300 hover:underline"
                      >
                        <PanelRightOpen className="h-3.5 w-3.5" strokeWidth={1.5} />
                        <span>Inspect drivers</span>
                      </button>
                    </div>
                  </div>
                )}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    runPrediction(form);
                  }}
                  className="grid grid-cols-2 gap-3 text-xs"
                >
                  <div>
                    <label className="mb-1 block text-[11px] text-slate-400">
                      Shipping mode
                    </label>
                    <select
                      value={form["Shipping Mode"]}
                      onChange={(e) =>
                        setForm({ ...form, "Shipping Mode": e.target.value })
                      }
                      className="w-full rounded-lg border border-white/[0.08] bg-black/40 px-2.5 py-1.5 text-slate-100"
                    >
                      {SHIPPING_MODES.map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-slate-400">
                      Market
                    </label>
                    <select
                      value={form.Market}
                      onChange={(e) => setForm({ ...form, Market: e.target.value })}
                      className="w-full rounded-lg border border-white/[0.08] bg-black/40 px-2.5 py-1.5 text-slate-100"
                    >
                      {MARKETS.map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-slate-400">
                      Payment type
                    </label>
                    <select
                      value={form.Type}
                      onChange={(e) => setForm({ ...form, Type: e.target.value })}
                      className="w-full rounded-lg border border-white/[0.08] bg-black/40 px-2.5 py-1.5 text-slate-100"
                    >
                      {PAYMENT_TYPES.map((p) => (
                        <option key={p} value={p}>
                          {p}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-slate-400">
                      Segment
                    </label>
                    <select
                      value={form["Customer Segment"]}
                      onChange={(e) =>
                        setForm({ ...form, "Customer Segment": e.target.value })
                      }
                      className="w-full rounded-lg border border-white/[0.08] bg-black/40 px-2.5 py-1.5 text-slate-100"
                    >
                      {SEGMENTS.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-slate-400">
                      Category
                    </label>
                    <select
                      value={form["Category Name"]}
                      onChange={(e) =>
                        setForm({ ...form, "Category Name": e.target.value })
                      }
                      className="w-full rounded-lg border border-white/[0.08] bg-black/40 px-2.5 py-1.5 text-slate-100"
                    >
                      {CATEGORIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] text-slate-400">
                      Department
                    </label>
                    <select
                      value={form["Department Name"]}
                      onChange={(e) =>
                        setForm({ ...form, "Department Name": e.target.value })
                      }
                      className="w-full rounded-lg border border-white/[0.08] bg-black/40 px-2.5 py-1.5 text-slate-100"
                    >
                      {DEPARTMENTS.map((d) => (
                        <option key={d} value={d}>
                          {d}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="col-span-2 pt-1">
                    <button
                      type="submit"
                      disabled={predicting}
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-white py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50 disabled:opacity-60"
                    >
                      {predicting ? (
                        <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.5} />
                      ) : (
                        <ShieldAlert className="h-4 w-4" strokeWidth={1.5} />
                      )}
                      <span>{predicting ? "Scoring..." : "Score order risk"}</span>
                    </button>
                  </div>
                </form>
              </div>
            </TelemetryPanel>
          </div>

          {/* F. Recent Developments */}
          <TelemetryPanel>
            <PanelHeader
              title="Recent developments"
              subtitle="Chronological operational, hazard, and governance signals with source provenance"
              badge={<Clock className="h-4 w-4 text-slate-400" strokeWidth={1.5} />}
            />
            <div className="divide-y divide-white/[0.06]">
              {recentDevelopments.map((ev) => (
                <div
                  key={ev.id}
                  className="flex flex-col gap-2 px-6 py-3.5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-medium text-white">
                        {ev.title}
                      </span>
                      <StatusBadge
                        tone={
                          ev.provenance === "VERIFIED"
                            ? "teal"
                            : ev.provenance === "CONTEXTUAL"
                              ? "cyan"
                              : "violet"
                        }
                      >
                        {ev.provenance === "VERIFIED"
                          ? "Verified"
                          : ev.provenance === "CONTEXTUAL"
                            ? "Contextual signal"
                            : "Synthetic demo"}
                      </StatusBadge>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-400">{ev.detail}</p>
                  </div>
                  <div className="shrink-0 text-right font-mono text-[11px] text-slate-400">
                    <div>{ev.source}</div>
                    <div>{new Date(ev.timestamp).toLocaleString()}</div>
                  </div>
                </div>
              ))}
            </div>
          </TelemetryPanel>
        </>
      )}
    </div>
  );
}
