"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Compass,
  Cpu,
  Database,
  GitBranch,
  Globe,
  Layers,
  Leaf,
  Loader2,
  Route,
  Send,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  api,
  AuralisScoreResponse,
  DemandForecastResponse,
  DurationPredictResponse,
  FraudScoreResponse,
  HaloGeofenceResponse,
  IntelligenceModelsSummaryResponse,
  LatticeRouteResponse,
  NetworkTwinResponse,
  RiskPredictPayload,
  RiskPredictResponse,
  VerdantCarbonResponse,
} from "@/lib/api";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import { cn, formatCurrency, formatPercent } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  MetricTile,
  NodeHealthState,
  PanelHeader,
  ProvenanceBadge,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";
import { GeoNetworkMap } from "@/components/astra/GeoNetworkMap";

type IntelligenceTab =
  | "SCORING"
  | "FORECAST"
  | "NETWORK"
  | "MODELS"
  | "DATASETS";

const SHIPPING_MODES = [
  "Standard Class",
  "Second Class",
  "First Class",
  "Same Day",
];
const PAYMENT_TYPES = ["DEBIT", "CREDIT", "CASH", "PAYMENT", "TRANSFER"];
const MARKETS = ["Europe", "LATAM", "Pacific Asia", "USCA", "Africa"];
const REGIONS = [
  "Western Europe",
  "Central America",
  "South America",
  "Northern Europe",
  "Southern Europe",
  "Southeast Asia",
  "East Asia",
  "US Center",
  "West of USA ",
  "Eastern Europe",
  "South Asia",
];
const SEGMENTS = ["Consumer", "Corporate", "Home Office"];
const CATEGORIES = [
  "Cleats",
  "Men's Footwear",
  "Women's Apparel",
  "Indoor/Outdoor Games",
  "Fishing",
  "Water Sports",
  "Camping & Hiking",
  "Cardio Equipment",
  "Shop By Sport",
];
const DEPARTMENTS = [
  "Apparel",
  "Fan Shop",
  "Footwear",
  "Golf",
  "Outdoors",
  "Fitness",
];

function statusToneForTier(tier: string): "teal" | "amber" | "crimson" {
  if (tier === "LOW") return "teal";
  if (tier === "MEDIUM") return "amber";
  return "crimson";
}

export default function IntelligencePage() {
  const router = useRouter();
  const {
    eda,
    twin: defaultTwin,
    catalog,
    activeDatasets,
    loading,
    error,
    refreshIntelligence,
    stageEntityForScenario,
  } = useIntelligenceLayer();

  const [activeTab, setActiveTab] = useState<IntelligenceTab>("SCORING");

  // Suite summary artifact state (MIRROR, WINK, TEMPO, FLUX, SENTRY, LEDGER, COHORT, PULSE, COMPASS)
  const [modelsSummary, setModelsSummary] =
    useState<IntelligenceModelsSummaryResponse | null>(null);
  const [modelsError, setModelsError] = useState<string | null>(null);

  // Order Scoring Workbench (WINK + TEMPO + SENTRY)
  const [orderForm, setOrderForm] = useState<RiskPredictPayload>({
    "Shipping Mode": "First Class",
    Type: "DEBIT",
    Market: "Europe",
    "Order Region": "Western Europe",
    "Customer Segment": "Consumer",
    "Category Name": "Cleats",
    "Department Name": "Apparel",
    "Order Item Quantity": 2,
    "Order Item Product Price": 180,
    "Order Item Discount Rate": 0.1,
    order_hour: 14,
    order_dayofweek: 2,
  });
  const [scoringBusy, setScoringBusy] = useState(false);
  const [scoringError, setScoringError] = useState<string | null>(null);
  const [winkResult, setWinkResult] = useState<RiskPredictResponse | null>(null);
  const [tempoResult, setTempoResult] = useState<DurationPredictResponse | null>(null);
  const [sentryResult, setSentryResult] = useState<FraudScoreResponse | null>(null);

  // FLUX Demand Forecast
  const [fluxCategory, setFluxCategory] = useState<string>("ALL_CATEGORIES");
  const [fluxMarket, setFluxMarket] = useState<string>("ALL_MARKETS");
  const [fluxData, setFluxData] = useState<DemandForecastResponse | null>(null);
  const [fluxBusy, setFluxBusy] = useState(false);
  const [fluxError, setFluxError] = useState<string | null>(null);

  // Network / HALO / LATTICE / AURALIS / VERDANT
  const [graphId, setGraphId] = useState<"demo_12" | "enterprise_21">("demo_12");
  const [activeTwin, setActiveTwin] = useState<NetworkTwinResponse | null>(null);
  const [haloData, setHaloData] = useState<HaloGeofenceResponse | null>(null);
  const [auralisData, setAuralisData] = useState<AuralisScoreResponse | null>(null);
  const [networkBusy, setNetworkBusy] = useState(false);
  const [networkError, setNetworkError] = useState<string | null>(null);
  const [selectedMapNodeId, setSelectedMapNodeId] = useState<string | null>(null);

  // LATTICE Shortest Path
  const [routeOrigin, setRouteOrigin] = useState<string>("SUP-TW-TSMC");
  const [routeDest, setRouteDest] = useState<string>("MKT-US-WEST");
  const [routeWeight, setRouteWeight] = useState<
    "transit_time_days" | "cost_per_unit_usd" | "carbon_kg_per_unit"
  >("transit_time_days");
  const [excludedNodeInput, setExcludedNodeInput] = useState<string>("");
  const [routeResult, setRouteResult] = useState<LatticeRouteResponse | null>(null);
  const [routeBusy, setRouteBusy] = useState(false);

  // VERDANT Carbon Calculator
  const [carbonMode, setCarbonMode] = useState<string>("OCEAN");
  const [carbonDistance, setCarbonDistance] = useState<number>(10400);
  const [carbonWeightTonnes, setCarbonWeightTonnes] = useState<string>("18.5");
  const [carbonResult, setCarbonResult] = useState<VerdantCarbonResponse | null>(null);
  const [carbonError, setCarbonError] = useState<string | null>(null);

  // Initial load of model evaluation summary + default scoring + FLUX
  useEffect(() => {
    let cancelled = false;
    api
      .intelligenceModels()
      .then((res) => {
        if (!cancelled) setModelsSummary(res);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setModelsError(
            err instanceof Error ? err.message : "Failed to load model summaries"
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const runOrderSuite = useCallback(async () => {
    setScoringBusy(true);
    setScoringError(null);
    try {
      const [w, t, s] = await Promise.all([
        api.predictRisk(orderForm),
        api.predictDuration(orderForm),
        api.scoreFraud({
          ...orderForm,
          order_total_qty: orderForm["Order Item Quantity"],
          order_item_lines: 1,
        }),
      ]);
      setWinkResult(w);
      setTempoResult(t);
      setSentryResult(s);
    } catch (err: unknown) {
      setScoringError(
        err instanceof Error ? err.message : "Order scoring failed."
      );
    } finally {
      setScoringBusy(false);
    }
  }, [orderForm]);

  const loadFlux = useCallback(async (cat?: string, mkt?: string) => {
    setFluxBusy(true);
    setFluxError(null);
    try {
      const res = await api.forecastDemand({
        category: cat && cat !== "ALL_CATEGORIES" ? cat : undefined,
        market: mkt && mkt !== "ALL_MARKETS" ? mkt : undefined,
      });
      setFluxData(res);
    } catch (err: unknown) {
      setFluxError(
        err instanceof Error ? err.message : "Failed to load FLUX demand forecast."
      );
    } finally {
      setFluxBusy(false);
    }
  }, []);

  const loadNetworkSuite = useCallback(async (gid: "demo_12" | "enterprise_21") => {
    setNetworkBusy(true);
    setNetworkError(null);
    try {
      const [tw, halo, aur] = await Promise.all([
        api.networkTwin(gid),
        api.geofenceHazards(gid),
        api.scoreAuralis({
          graph_id: gid,
          fallback_node_id: gid === "demo_12" ? "PORT-US-LAX" : "PORT-TW-KHH",
        }),
      ]);
      setActiveTwin(tw);
      setHaloData(halo);
      setAuralisData(aur);
      if (tw.nodes.length >= 2) {
        setRouteOrigin(tw.nodes[0].node_id);
        setRouteDest(tw.nodes[tw.nodes.length - 1].node_id);
        setSelectedMapNodeId(aur.ranked_nodes[0]?.node_id ?? tw.nodes[0].node_id);
      }
    } catch (err: unknown) {
      setNetworkError(
        err instanceof Error ? err.message : "Failed to load spatial exposure suite."
      );
    } finally {
      setNetworkBusy(false);
    }
  }, []);

  const runLatticeRoute = useCallback(async () => {
    setRouteBusy(true);
    try {
      const excluded = excludedNodeInput
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
      const res = await api.routeNetwork({
        graph_id: graphId,
        origin_node_id: routeOrigin,
        destination_node_id: routeDest,
        weight_by: routeWeight,
        excluded_nodes: excluded,
      });
      setRouteResult(res);
    } catch (err: unknown) {
      setNetworkError(err instanceof Error ? err.message : "Routing failed.");
    } finally {
      setRouteBusy(false);
    }
  }, [graphId, routeOrigin, routeDest, routeWeight, excludedNodeInput]);

  const runVerdantCarbon = useCallback(async () => {
    setCarbonError(null);
    try {
      const wt = carbonWeightTonnes.trim()
        ? Number.parseFloat(carbonWeightTonnes)
        : null;
      const res = await api.calculateCarbon({
        transport_mode: carbonMode,
        distance_km: carbonDistance,
        quantity_units: 100,
        weight_tonnes: Number.isFinite(wt as number) ? wt : null,
      });
      setCarbonResult(res);
    } catch (err: unknown) {
      setCarbonError(
        err instanceof Error ? err.message : "Carbon calculation failed."
      );
      setCarbonResult(null);
    }
  }, [carbonMode, carbonDistance, carbonWeightTonnes]);

  useEffect(() => {
    if (activeTab === "SCORING" && !winkResult && !scoringBusy) {
      void runOrderSuite();
    } else if (activeTab === "FORECAST" && !fluxData && !fluxBusy) {
      void loadFlux("ALL_CATEGORIES", "ALL_MARKETS");
    } else if (activeTab === "NETWORK" && !auralisData && !networkBusy) {
      void loadNetworkSuite(graphId);
      void runVerdantCarbon();
    }
  }, [
    activeTab,
    winkResult,
    scoringBusy,
    fluxData,
    fluxBusy,
    auralisData,
    networkBusy,
    graphId,
    runOrderSuite,
    loadFlux,
    loadNetworkSuite,
    runVerdantCarbon,
  ]);

  const fluxChartData = useMemo(() => {
    if (!fluxData) return [];
    const hist = fluxData.history.map((h) => ({
      week_start: h.week_start,
      actual: h.quantity,
      p50: null as number | null,
      p10Base: null as number | null,
      p10P90Width: null as number | null,
      p10: null as number | null,
      p90: null as number | null,
    }));
    const fc = fluxData.forecast.map((f) => ({
      week_start: f.week_start,
      actual: null as number | null,
      p50: f.p50,
      p10Base: f.p10,
      p10P90Width: Math.max(0, Number((f.p90 - f.p10).toFixed(2))),
      p10: f.p10,
      p90: f.p90,
    }));
    return [...hist, ...fc];
  }, [fluxData]);

  const mapNodeStates = useMemo(() => {
    const states: Record<string, NodeHealthState> = {};
    for (const rn of auralisData?.ranked_nodes || []) {
      states[rn.node_id] = rn.directly_geofenced ? "DISRUPTED" : "AT_RISK";
    }
    return states;
  }, [auralisData]);

  const winkCard = modelsSummary?.models?.wink;
  const tempoCard = modelsSummary?.models?.tempo;
  const mirrorCard = modelsSummary?.models?.mirror;
  const sentryCard = modelsSummary?.models?.sentry;
  const ledgerCard = modelsSummary?.models?.ledger;
  const cohortCard = modelsSummary?.models?.cohort;
  const pulseCard = modelsSummary?.models?.pulse;
  const compassCard = modelsSummary?.models?.compass;

  const displayTwin = activeTwin || defaultTwin;
  const bottlenecks = displayTwin?.metrics.bottleneck_nodes || [];

  const tempoContradictsWink = useMemo(() => {
    if (!winkResult || !tempoResult) return false;
    return (
      winkResult.risk_tier === "HIGH" &&
      tempoResult.p50_days <= tempoResult.scheduled_days_reference
    );
  }, [winkResult, tempoResult]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-white sm:text-4xl">
            Intelligence
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-300/90">
            Unified operational intelligence: historical DataCo models (WINK, TEMPO, FLUX, SENTRY, COHORT, PULSE, MIRROR),
            deterministic digital twin engines (LATTICE, HALO, AURALIS, HELM), GLEC v3.0 carbon accounting (VERDANT),
            and natural-language discovery rules (COMPASS).
          </p>
        </div>

        <Link
          href="/simulator"
          className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
        >
          <span>Test in Scenario Lab</span>
          <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
        </Link>
      </div>

      {error && <AerospaceErrorBanner message={error} onRetry={refreshIntelligence} />}
      {modelsError && <AerospaceErrorBanner message={modelsError} />}

      {/* Top KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile
          label="Active datasets & benchmarks"
          value={`${activeDatasets.length} / ${catalog?.summary?.total_datasets ?? 0}`}
          sublabel={
            eda
              ? `${eda.total_rows.toLocaleString()} historical DataCo rows (2015-2018)`
              : "DataCo + GLEC + Freight"
          }
          tone="cyan"
          loading={loading}
        />
        <MetricTile
          label="WINK v2 delivery risk ROC-AUC"
          value={
            winkCard?.test_comparison_same_rows?.wink_v2_candidate?.roc_auc
              ? Number(winkCard.test_comparison_same_rows.wink_v2_candidate.roc_auc).toFixed(4)
              : "0.7703"
          }
          sublabel={
            winkCard?.test_comparison_same_rows?.risk_random_forest_v1?.roc_auc
              ? `Promoted vs v1 (${Number(
                  winkCard.test_comparison_same_rows.risk_random_forest_v1.roc_auc
                ).toFixed(4)})`
              : "Promoted HistGradientBoosting + Sigmoid"
          }
          tone="teal"
          loading={loading}
        />
        <MetricTile
          label="TEMPO duration MAE"
          value={
            tempoCard?.test_results?.point_hgb?.mae
              ? `${Number(tempoCard.test_results.point_hgb.mae).toFixed(2)} d`
              : "0.95 d"
          }
          sublabel={
            tempoCard?.test_results?.baseline_scheduled_days?.mae
              ? `Beats scheduled (${Number(
                  tempoCard.test_results.baseline_scheduled_days.mae
                ).toFixed(2)} d)`
              : "With P10/P50/P90 uncertainty"
          }
          tone="slate"
          loading={loading}
        />
        <MetricTile
          label="Twin topology & hazards"
          value={`${displayTwin?.nodes.length ?? 12} nodes · ${
            catalog?.weather_hazards.length ?? 2
          } hazards`}
          sublabel="SYNTHETIC_DEMO fixtures · No live AIS"
          tone="amber"
          loading={loading}
        />
      </div>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-white/[0.08] pb-3">
        {(
          [
            { id: "SCORING", label: "Order Scoring (WINK · TEMPO · SENTRY)", icon: Activity },
            { id: "FORECAST", label: "Demand Forecast (FLUX)", icon: TrendingUp },
            { id: "NETWORK", label: "Twin, Hazards & Carbon (LATTICE · HALO · AURALIS · VERDANT)", icon: Globe },
            { id: "MODELS", label: "Model Diagnostics (MIRROR · LEDGER · COHORT · PULSE · COMPASS)", icon: BarChart3 },
            { id: "DATASETS", label: "Datasets & Benchmarks", icon: Database },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "inline-flex items-center gap-2 rounded-xl border px-4 py-2 text-xs font-medium transition-colors",
                active
                  ? "border-sky-400/40 bg-sky-400/15 text-sky-200"
                  : "border-white/[0.08] bg-white/[0.03] text-slate-400 hover:bg-white/[0.06] hover:text-white"
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* TAB 1: WINK + TEMPO + SENTRY */}
      {activeTab === "SCORING" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-amber-400/25 bg-amber-400/10 px-4 py-3 text-xs text-amber-200">
            <strong>Historical Demonstration Data:</strong> WINK, TEMPO, and SENTRY are trained on historical DataCo Supply Chain records (2015-01-01 to 2018-01-31), not live merchant telemetry. Features restricted strictly to order-time attributes (`FORBIDDEN_FEATURES` and PII excluded).
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            {/* Order Form */}
            <TelemetryPanel className="xl:col-span-5">
              <PanelHeader
                title="Order-time parameters"
                subtitle="Evaluates WINK (risk), TEMPO (days), and SENTRY (advisory fraud review) together"
              />
              <div className="grid grid-cols-1 gap-3.5 p-6 sm:grid-cols-2">
                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Shipping Mode</span>
                  <select
                    value={orderForm["Shipping Mode"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, "Shipping Mode": e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {SHIPPING_MODES.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Payment Type</span>
                  <select
                    value={orderForm.Type}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, Type: e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {PAYMENT_TYPES.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Market</span>
                  <select
                    value={orderForm.Market}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, Market: e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {MARKETS.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Order Region</span>
                  <select
                    value={orderForm["Order Region"] || "Western Europe"}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, "Order Region": e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {REGIONS.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Category</span>
                  <select
                    value={orderForm["Category Name"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, "Category Name": e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Customer Segment</span>
                  <select
                    value={orderForm["Customer Segment"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, "Customer Segment": e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {SEGMENTS.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Department</span>
                  <select
                    value={orderForm["Department Name"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({ ...p, "Department Name": e.target.value }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  >
                    {DEPARTMENTS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Quantity</span>
                  <input
                    type="number"
                    min={1}
                    max={500}
                    value={orderForm["Order Item Quantity"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({
                        ...p,
                        "Order Item Quantity": Math.max(1, Number(e.target.value) || 1),
                      }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  />
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Unit Price (USD)</span>
                  <input
                    type="number"
                    min={1}
                    step={5}
                    value={orderForm["Order Item Product Price"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({
                        ...p,
                        "Order Item Product Price": Math.max(1, Number(e.target.value) || 1),
                      }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  />
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Discount Rate (0-1)</span>
                  <input
                    type="number"
                    min={0}
                    max={1}
                    step={0.05}
                    value={orderForm["Order Item Discount Rate"]}
                    onChange={(e) =>
                      setOrderForm((p) => ({
                        ...p,
                        "Order Item Discount Rate": Math.min(
                          1,
                          Math.max(0, Number(e.target.value) || 0)
                        ),
                      }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  />
                </label>

                <label className="space-y-1 text-xs">
                  <span className="text-slate-400">Order Hour (0-23)</span>
                  <input
                    type="number"
                    min={0}
                    max={23}
                    value={orderForm.order_hour ?? 14}
                    onChange={(e) =>
                      setOrderForm((p) => ({
                        ...p,
                        order_hour: Math.min(23, Math.max(0, Number(e.target.value) || 0)),
                      }))
                    }
                    className="w-full rounded-lg border border-white/15 bg-slate-950/80 px-3 py-2 text-xs text-white"
                  />
                </label>

                <div className="flex items-end sm:col-span-2">
                  <button
                    type="button"
                    disabled={scoringBusy}
                    onClick={() => void runOrderSuite()}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-sky-500 px-4 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-400 disabled:opacity-60"
                  >
                    {scoringBusy ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Activity className="h-4 w-4" />
                    )}
                    <span>Score WINK + TEMPO + SENTRY</span>
                  </button>
                </div>
              </div>
            </TelemetryPanel>

            {/* Right Column Results */}
            <div className="space-y-6 xl:col-span-7">
              {scoringError && <AerospaceErrorBanner message={scoringError} />}

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {/* WINK Card */}
                <TelemetryPanel>
                  <PanelHeader
                    title="WINK · Late-delivery risk"
                    badge={
                      winkResult ? (
                        <StatusBadge tone={statusToneForTier(winkResult.risk_tier)}>
                          {winkResult.risk_tier}
                        </StatusBadge>
                      ) : null
                    }
                    subtitle={winkResult?.model_version || "v2.0-wink-hgb"}
                  />
                  <div className="space-y-3 p-5 text-xs">
                    <div className="flex items-baseline justify-between">
                      <span className="text-slate-400">Calibrated Probability</span>
                      <span className="font-mono text-2xl font-semibold text-white">
                        {winkResult ? formatPercent(winkResult.late_delivery_probability) : "—"}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400">{winkResult?.threshold_note}</p>
                    <div className="space-y-1.5 border-t border-white/[0.06] pt-2">
                      {(winkResult?.feature_explanations || []).slice(0, 6).map((fe) => (
                        <div key={fe.feature} className="flex items-center justify-between gap-2">
                          <span className="truncate text-slate-300">
                            {fe.feature}: <strong className="text-white">{String(fe.value)}</strong>
                          </span>
                          <span className="font-mono text-[11px] text-sky-300">
                            {(fe.importance * 100).toFixed(1)}%
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </TelemetryPanel>

                {/* TEMPO Card */}
                <TelemetryPanel>
                  <PanelHeader
                    title="TEMPO · Shipping duration"
                    badge={
                      tempoContradictsWink ? (
                        <StatusBadge tone="amber">WINK vs TEMPO nuance</StatusBadge>
                      ) : tempoResult ? (
                        <StatusBadge tone="cyan">{tempoResult.model_version}</StatusBadge>
                      ) : null
                    }
                    subtitle="Point MAE + P10/P50/P90 quantile prediction intervals"
                  />
                  <div className="space-y-3 p-5 text-xs">
                    <div className="flex items-baseline justify-between">
                      <span className="text-slate-400">Expected Transit Days</span>
                      <span className="font-mono text-2xl font-semibold text-white">
                        {tempoResult ? `${tempoResult.predicted_days.toFixed(2)} d` : "—"}
                      </span>
                    </div>
                    {tempoResult && (
                      <>
                        <div className="grid grid-cols-3 gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5 text-center">
                          <div>
                            <div className="text-[10px] text-slate-400">P10</div>
                            <div className="font-mono text-sm font-medium text-emerald-300">
                              {tempoResult.p10_days.toFixed(1)}d
                            </div>
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-400">P50</div>
                            <div className="font-mono text-sm font-medium text-white">
                              {tempoResult.p50_days.toFixed(1)}d
                            </div>
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-400">P90</div>
                            <div className="font-mono text-sm font-medium text-amber-300">
                              {tempoResult.p90_days.toFixed(1)}d
                            </div>
                          </div>
                        </div>
                        <div className="flex justify-between text-slate-400">
                          <span>Scheduled SLA ref:</span>
                          <span className="font-mono text-white">
                            {tempoResult.scheduled_days_reference.toFixed(1)} d
                          </span>
                        </div>
                        <div className="flex justify-between text-slate-400">
                          <span>Mode-median baseline:</span>
                          <span className="font-mono text-white">
                            {tempoResult.mode_median_baseline_days.toFixed(1)} d
                          </span>
                        </div>
                        {tempoContradictsWink && (
                          <div className="rounded-lg border border-amber-400/25 bg-amber-400/10 p-2 text-[11px] text-amber-200">
                            Contradiction noted: WINK flags HIGH late probability because tight SLAs (e.g., Same Day = 0d) trigger late flags even when P50 duration is compact.
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </TelemetryPanel>
              </div>

              {/* SENTRY Advisory Card */}
              <TelemetryPanel>
                <PanelHeader
                  title="SENTRY · Advisory suspected-fraud triage"
                  badge={
                    sentryResult ? (
                      <StatusBadge tone={sentryResult.review_flag ? "crimson" : "teal"}>
                        {sentryResult.review_action}
                      </StatusBadge>
                    ) : null
                  }
                  subtitle="Human review recommendation only (auto_rejected: false)"
                />
                <div className="space-y-3 p-5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-slate-400">
                      Calibrated Fraud Score:{" "}
                      <strong className="font-mono text-sm text-white">
                        {sentryResult ? formatPercent(sentryResult.fraud_probability) : "—"}
                      </strong>
                    </span>
                    <StatusBadge tone="slate">Auto-reject disabled (human review only)</StatusBadge>
                  </div>
                  {sentryResult?.dataset_artifact_note && (
                    <div className="rounded-lg border border-amber-400/25 bg-amber-400/10 p-2.5 text-[11px] text-amber-200">
                      <strong>Dataset Artifact Warning:</strong> {sentryResult.dataset_artifact_note}
                    </div>
                  )}
                  <ul className="space-y-1 text-slate-300">
                    {(sentryResult?.reasons || []).map((r, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                        <span>{r}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </TelemetryPanel>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: FLUX DEMAND FORECAST */}
      {activeTab === "FORECAST" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-amber-400/25 bg-amber-400/10 px-4 py-3 text-xs text-amber-200">
            <strong>Historical Demonstration Forecast (DataCo 2015–2018):</strong>{" "}
            {fluxData?.label ||
              "Grouped by order week x Category x Market. Because series are from 2015-01-05 to 2018-01-22 and exhibit a -81.4% volume regime shift in Oct 2017, treat this strictly as a historical demonstration."}
          </div>

          <TelemetryPanel>
            <PanelHeader
              title="FLUX · Weekly demand forecast (1–8 weeks ahead)"
              subtitle={
                fluxData
                  ? `Model: ${fluxData.selected_model} (${fluxData.is_baseline ? "Baseline Won Backtest" : "Global HGB Selected"}) · Last full week: ${fluxData.last_observed_date}`
                  : "Loading weekly demand history and P10/P50/P90 quantiles"
              }
              badge={
                fluxData ? (
                  <StatusBadge tone={fluxData.is_baseline ? "amber" : "teal"}>
                    {fluxData.selected_model}
                  </StatusBadge>
                ) : null
              }
              actions={
                <select
                  aria-label="Demand forecast series"
                  value={fluxData?.series_id || "ALL_CATEGORIES__ALL_MARKETS"}
                  onChange={(e) => {
                    const chosen = fluxData?.available_series.find(
                      (s) => s.series_id === e.target.value
                    );
                    if (chosen) {
                      setFluxCategory(chosen.category);
                      setFluxMarket(chosen.market);
                      void loadFlux(chosen.category, chosen.market);
                    }
                  }}
                  className="rounded-lg border border-white/15 bg-slate-950/90 px-3 py-1.5 text-xs text-white"
                >
                  {(fluxData?.available_series || []).slice(0, 40).map((s) => (
                    <option key={s.series_id} value={s.series_id}>
                      {s.category} · {s.market} ({s.selected_model})
                    </option>
                  ))}
                </select>
              }
            />

            {fluxError && (
              <div className="p-4">
                <AerospaceErrorBanner message={fluxError} />
              </div>
            )}

            <div className="space-y-5 p-6">
              {fluxData && (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                    <div className="text-[11px] text-slate-400">Rolling WAPE</div>
                    <div className="font-mono text-base font-semibold text-white">
                      {fluxData.backtest_metrics.wape != null
                        ? formatPercent(Number(fluxData.backtest_metrics.wape))
                        : "—"}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                    <div className="text-[11px] text-slate-400">MASE</div>
                    <div className="font-mono text-base font-semibold text-white">
                      {fluxData.backtest_metrics.mase != null
                        ? Number(fluxData.backtest_metrics.mase).toFixed(3)
                        : "—"}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                    <div className="text-[11px] text-slate-400">Mean Bias</div>
                    <div className="font-mono text-base font-semibold text-white">
                      {fluxData.backtest_metrics.bias != null
                        ? Number(fluxData.backtest_metrics.bias).toFixed(1)
                        : "—"}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                    <div className="text-[11px] text-slate-400">80% Coverage</div>
                    <div className="font-mono text-base font-semibold text-sky-300">
                      {fluxData.backtest_metrics.interval_coverage_80 != null
                        ? formatPercent(Number(fluxData.backtest_metrics.interval_coverage_80))
                        : "—"}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                    <div className="text-[11px] text-slate-400">Last Full Week</div>
                    <div className="font-mono text-sm font-semibold text-amber-300">
                      {fluxData.last_observed_date}
                    </div>
                  </div>
                </div>
              )}

              <div className="h-[340px] w-full">
                {fluxBusy ? (
                  <div className="flex h-full items-center justify-center text-xs text-slate-400">
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading FLUX series...
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={fluxChartData}>
                      <CartesianGrid stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                      <XAxis
                        dataKey="week_start"
                        tick={{ fill: "#94a3b8", fontSize: 11 }}
                        minTickGap={24}
                      />
                      <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#040812",
                          borderColor: "rgba(255,255,255,0.12)",
                          fontSize: 12,
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Area
                        type="monotone"
                        dataKey="p10Base"
                        stackId="iqr"
                        stroke="none"
                        fill="transparent"
                        legendType="none"
                        name="P10 Base"
                      />
                      <Area
                        type="monotone"
                        dataKey="p10P90Width"
                        stackId="iqr"
                        stroke="rgba(56,189,248,0.45)"
                        fill="rgba(56,189,248,0.18)"
                        name="P10–P90 Interval"
                      />
                      <Line
                        type="monotone"
                        dataKey="actual"
                        stroke="#14b8a6"
                        strokeWidth={2}
                        dot={false}
                        name="Historical Ordered Qty"
                      />
                      <Line
                        type="monotone"
                        dataKey="p50"
                        stroke="#38bdf8"
                        strokeWidth={2.5}
                        strokeDasharray="4 4"
                        dot={{ r: 3 }}
                        name="Forecast P50"
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </TelemetryPanel>
        </div>
      )}

      {/* TAB 3: LATTICE + HALO + AURALIS + HELM + VERDANT */}
      {activeTab === "NETWORK" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-violet-400/25 bg-violet-400/10 px-4 py-3 text-xs text-violet-200">
            <div>
              <strong>SYNTHETIC_DEMO Digital Twin & Hazard Fixtures:</strong>{" "}
              {auralisData?.graph_used || "12-node demo"} · Accuracy is{" "}
              <strong>not</strong> claimed on synthetic disruptions (`accuracy_reported: false`).
              HELM enforces human approval (`execution_performed: false`).
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setGraphId("demo_12");
                  void loadNetworkSuite("demo_12");
                }}
                className={cn(
                  "rounded-lg border px-3 py-1 text-xs font-medium",
                  graphId === "demo_12"
                    ? "border-sky-400 bg-sky-400/20 text-white"
                    : "border-white/15 bg-white/[0.04] text-slate-300"
                )}
              >
                12-node demo
              </button>
              <button
                type="button"
                onClick={() => {
                  setGraphId("enterprise_21");
                  void loadNetworkSuite("enterprise_21");
                }}
                className={cn(
                  "rounded-lg border px-3 py-1 text-xs font-medium",
                  graphId === "enterprise_21"
                    ? "border-sky-400 bg-sky-400/20 text-white"
                    : "border-white/15 bg-white/[0.04] text-slate-300"
                )}
              >
                21-node enterprise
              </button>
            </div>
          </div>

          {networkError && <AerospaceErrorBanner message={networkError} />}

          {/* Geo Map */}
          {displayTwin && (
            <TelemetryPanel>
              <PanelHeader
                title={`AURALIS + HALO · Spatial exposure map (${displayTwin.graph_used || graphId})`}
                subtitle="Directly geofenced nodes shown in crimson; downstream tier impact shown in amber"
                badge={<StatusBadge tone="violet">SYNTHETIC_DEMO</StatusBadge>}
              />
              <div className="p-4">
                <GeoNetworkMap
                  nodes={displayTwin.nodes}
                  lanes={displayTwin.lanes}
                  hazards={catalog?.weather_hazards || []}
                  selectedNodeId={selectedMapNodeId}
                  nodeStates={mapNodeStates}
                  onSelectNode={(n) => setSelectedMapNodeId(n.node_id)}
                  heightClass="h-[340px]"
                />
              </div>
            </TelemetryPanel>
          )}

          {/* HALO Geofence Matches + AURALIS Exposure */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <TelemetryPanel>
              <PanelHeader
                title="HALO · Hazard geofence matches"
                subtitle="Point-in-polygon, boundary segment, and Haversine vertex buffer rules"
                badge={<StatusBadge tone="amber">{haloData?.matches.length ?? 0} hits</StatusBadge>}
              />
              <div className="divide-y divide-white/[0.06] text-xs">
                {(haloData?.matches || []).length === 0 ? (
                  <div className="p-5 text-slate-400">
                    No direct hazard polygon intersection in {graphId}; AURALIS falls back to explicit node seed.
                  </div>
                ) : (
                  (haloData?.matches || []).map((m, idx) => (
                    <div key={`${m.hazard_id}-${m.node_id}-${idx}`} className="flex items-center justify-between px-5 py-3">
                      <div>
                        <div className="font-medium text-white">
                          {m.node_id} · {m.node_name}
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Hazard {m.hazard_id} · Rule: {m.rule_used} ({m.fixture_label})
                        </div>
                      </div>
                      <span className="font-mono text-sky-300">{m.distance_km.toFixed(1)} km</span>
                    </div>
                  ))
                )}
              </div>
            </TelemetryPanel>

            <TelemetryPanel>
              <PanelHeader
                title="AURALIS + HELM · Exposure & recovery"
                subtitle="CascadingEngine propagation + HiGHS MILP recovery plan"
                badge={<StatusBadge tone="teal">execution_performed: false</StatusBadge>}
              />
              <div className="space-y-3 p-5 text-xs">
                {auralisData && (
                  <>
                    <div className="grid grid-cols-2 gap-3">
                      <div className="rounded-lg border border-white/[0.07] bg-white/[0.02] p-3">
                        <div className="text-[11px] text-slate-400">Expected Delay Loss</div>
                        <div className="font-mono text-base font-semibold text-rose-300">
                          {formatCurrency(
                            Number(auralisData.financial_exposure.expected_loss_usd || 0)
                          )}
                        </div>
                      </div>
                      <div className="rounded-lg border border-white/[0.07] bg-white/[0.02] p-3">
                        <div className="text-[11px] text-slate-400">Ranked Exposure</div>
                        <div className="font-mono text-base font-semibold text-white">
                          {auralisData.ranked_nodes.length} nodes ·{" "}
                          {auralisData.ranked_lanes.length} lanes ·{" "}
                          {auralisData.ranked_shipments.length} shipments
                        </div>
                      </div>
                    </div>
                    <div className="space-y-1 text-[11px] text-slate-300">
                      {auralisData.rule_path.map((rp, i) => (
                        <div key={i}>• {rp}</div>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </TelemetryPanel>
          </div>

          {/* LATTICE Shortest Path + VERDANT Carbon Calculator */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <TelemetryPanel>
              <PanelHeader
                title="LATTICE · Shortest path & reachability"
                subtitle="Dijkstra shortest path by time, cost, or CO2e with node/lane exclusions"
              />
              <div className="space-y-4 p-5 text-xs">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <label className="space-y-1">
                    <span className="text-slate-400">Origin Node</span>
                    <select
                      value={routeOrigin}
                      onChange={(e) => setRouteOrigin(e.target.value)}
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    >
                      {(displayTwin?.nodes || []).map((n) => (
                        <option key={n.node_id} value={n.node_id}>
                          {n.node_id} ({n.node_type})
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="space-y-1">
                    <span className="text-slate-400">Destination Node</span>
                    <select
                      value={routeDest}
                      onChange={(e) => setRouteDest(e.target.value)}
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    >
                      {(displayTwin?.nodes || []).map((n) => (
                        <option key={n.node_id} value={n.node_id}>
                          {n.node_id} ({n.node_type})
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="space-y-1">
                    <span className="text-slate-400">Weight Metric</span>
                    <select
                      value={routeWeight}
                      onChange={(e) =>
                        setRouteWeight(
                          e.target.value as
                            | "transit_time_days"
                            | "cost_per_unit_usd"
                            | "carbon_kg_per_unit"
                        )
                      }
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    >
                      <option value="transit_time_days">Transit Time (congestion-adjusted days)</option>
                      <option value="cost_per_unit_usd">Cost per Unit (USD)</option>
                      <option value="carbon_kg_per_unit">Carbon (kg CO2e/unit)</option>
                    </select>
                  </label>
                  <label className="space-y-1">
                    <span className="text-slate-400">Exclude Nodes (comma IDs)</span>
                    <input
                      type="text"
                      placeholder="e.g. PORT-US-LAX"
                      value={excludedNodeInput}
                      onChange={(e) => setExcludedNodeInput(e.target.value)}
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    />
                  </label>
                </div>

                <button
                  type="button"
                  disabled={routeBusy}
                  onClick={() => void runLatticeRoute()}
                  className="inline-flex items-center gap-2 rounded-xl bg-white/10 px-4 py-2 text-xs font-medium text-white hover:bg-white/15"
                >
                  <Route className="h-3.5 w-3.5" />
                  <span>Find Shortest Path</span>
                </button>

                {routeResult && (
                  <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] p-3.5 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-slate-400">Reachable ({routeResult.graph_used}):</span>
                      <StatusBadge tone={routeResult.reachable ? "teal" : "crimson"}>
                        {routeResult.reachable
                          ? `Total: ${routeResult.total_weight}`
                          : "Unreachable under exclusions"}
                      </StatusBadge>
                    </div>
                    {routeResult.reachable && (
                      <div className="font-mono text-[11px] text-sky-300">
                        {routeResult.node_path.join(" -> ")}
                      </div>
                    )}
                    <div className="text-[11px] text-slate-400">
                      Origin downstream reach: {routeResult.downstream_reach_origin.length} node(s) ·
                      Dest upstream suppliers: {routeResult.upstream_dependencies_dest.length} node(s)
                    </div>
                  </div>
                )}
              </div>
            </TelemetryPanel>

            <TelemetryPanel>
              <PanelHeader
                title="VERDANT · GLEC v3.0 carbon calculator"
                subtitle="Strict transport-mode factor matching (unmapped modes raise explicit validation error)"
              />
              <div className="space-y-4 p-5 text-xs">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <label className="space-y-1">
                    <span className="text-slate-400">Transport Mode</span>
                    <select
                      value={carbonMode}
                      onChange={(e) => setCarbonMode(e.target.value)}
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    >
                      <option value="OCEAN">OCEAN</option>
                      <option value="AIR">AIR</option>
                      <option value="RAIL">RAIL</option>
                      <option value="TRUCK">TRUCK</option>
                    </select>
                  </label>
                  <label className="space-y-1">
                    <span className="text-slate-400">Distance (km)</span>
                    <input
                      type="number"
                      min={0}
                      value={carbonDistance}
                      onChange={(e) => setCarbonDistance(Number(e.target.value) || 0)}
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="text-slate-400">Weight (tonnes, opt)</span>
                    <input
                      type="text"
                      value={carbonWeightTonnes}
                      onChange={(e) => setCarbonWeightTonnes(e.target.value)}
                      className="w-full rounded-lg border border-white/15 bg-slate-950/90 px-3 py-2 text-white"
                    />
                  </label>
                </div>

                <button
                  type="button"
                  onClick={() => void runVerdantCarbon()}
                  className="inline-flex items-center gap-2 rounded-xl bg-white/10 px-4 py-2 text-xs font-medium text-white hover:bg-white/15"
                >
                  <Leaf className="h-3.5 w-3.5 text-emerald-300" />
                  <span>Calculate CO2e Emissions</span>
                </button>

                {carbonError && <AerospaceErrorBanner message={carbonError} />}

                {carbonResult && (
                  <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3.5 space-y-1">
                    <div className="flex items-baseline justify-between">
                      <span className="text-slate-300">
                        {carbonResult.transport_mode} · {carbonResult.sub_mode} ({carbonResult.calculation_basis})
                      </span>
                      <span className="font-mono text-lg font-semibold text-emerald-300">
                        {carbonResult.result_kg_co2e.toLocaleString()} {carbonResult.unit}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Factor: {carbonResult.co2e_g_per_tonne_km} g CO2e/tonne-km · Source: {carbonResult.source} ({carbonResult.standard})
                    </div>
                  </div>
                )}
              </div>
            </TelemetryPanel>
          </div>
        </div>
      )}

      {/* TAB 4: MIRROR, LEDGER, COHORT, PULSE, COMPASS DIAGNOSTICS */}
      {activeTab === "MODELS" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* MIRROR */}
          <TelemetryPanel>
            <PanelHeader
              title="MIRROR · Reproducibility & leakage gate"
              subtitle="Clean vs. post-order leaked benchmark on identical 144,415 / 36,104 split"
              badge={
                <StatusBadge
                  tone={mirrorCard?.reproducibility_check?.exact_reproduction ? "teal" : "amber"}
                >
                  {mirrorCard?.reproducibility_check?.exact_reproduction
                    ? "Exact reproduction verified"
                    : "Loaded"}
                </StatusBadge>
              }
            />
            <div className="space-y-2 p-5 text-xs">
              {(mirrorCard?.results || []).map((row: Record<string, any>) => (
                <div
                  key={String(row.model_name)}
                  className="flex items-center justify-between rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2"
                >
                  <div>
                    <div className="font-medium text-white">{String(row.model_name)}</div>
                    <div className="text-[11px] text-slate-400">{String(row.role || row.split_note || "")}</div>
                  </div>
                  <span className="font-mono text-sky-300">
                    ROC-AUC {Number(row.roc_auc || 0).toFixed(4)}
                  </span>
                </div>
              ))}
            </div>
          </TelemetryPanel>

          {/* LEDGER */}
          <TelemetryPanel>
            <PanelHeader
              title="LEDGER · Loss-making order risk"
              subtitle="Order Profit Per Order < 0 evaluated on order-time fields"
              badge={<StatusBadge tone="crimson">NOT SHIPPED (No Signal)</StatusBadge>}
            />
            <div className="space-y-3 p-5 text-xs">
              <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-rose-200">
                <strong>Honest Evaluation Result:</strong> {ledgerCard?.verdict_note ||
                  "Order-time features show negligible discrimination beyond category base rate (ROC-AUC ~0.518 vs baseline ~0.502). Model intentionally withheld from serving."}
              </div>
              {Object.entries(ledgerCard?.test_results || {}).map(([name, m]: [string, any]) => (
                <div key={name} className="flex items-center justify-between border-b border-white/[0.06] pb-1.5">
                  <span className="text-slate-300">{name}</span>
                  <span className="font-mono text-slate-200">
                    ROC-AUC {Number(m.roc_auc || 0).toFixed(4)} · PR-AUC {Number(m.pr_auc || 0).toFixed(4)}
                  </span>
                </div>
              ))}
            </div>
          </TelemetryPanel>

          {/* COHORT */}
          <TelemetryPanel>
            <PanelHeader
              title="COHORT · Customer segmentation (KMeans)"
              subtitle="Customer-level RFM, category mix, shipping mode mix (no PII)"
              badge={
                <StatusBadge tone="amber">
                  {cohortCard?.stability?.verdict || "UNSTABLE_TEMPORALLY"}
                </StatusBadge>
              }
            />
            <div className="space-y-3 p-5 text-xs">
              <div className="rounded-lg border border-amber-400/25 bg-amber-400/10 p-3 text-amber-200">
                k={cohortCard?.selected_k ?? 5} · Silhouette{" "}
                {cohortCard?.best_silhouette_score != null
                  ? Number(cohortCard.best_silhouette_score).toFixed(4)
                  : "0.2321"}{" "}
                · Seed ARI{" "}
                {cohortCard?.stability?.seed_stability?.ari_seed_7_vs_42 != null
                  ? Number(cohortCard.stability.seed_stability.ari_seed_7_vs_42).toFixed(4)
                  : "0.9997"}{" "}
                · <strong>Temporal ARI</strong>{" "}
                {cohortCard?.stability?.temporal_ari_early_vs_late != null
                  ? Number(cohortCard.stability.temporal_ari_early_vs_late).toFixed(4)
                  : "0.4344"}{" "}
                (weak temporal stability reported).
              </div>
              <div className="space-y-1.5">
                {(cohortCard?.clusters || []).map((c: Record<string, any>) => (
                  <div
                    key={String(c.cluster_id)}
                    className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5"
                  >
                    <div className="flex justify-between font-medium text-white">
                      <span>Cluster {String(c.cluster_id)}</span>
                      <span className="font-mono text-sky-300">
                        {Number(c.size_customers || 0).toLocaleString()} customers
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400">{String(c.description)}</div>
                  </div>
                ))}
              </div>
            </div>
          </TelemetryPanel>

          {/* PULSE & COMPASS */}
          <TelemetryPanel>
            <PanelHeader
              title="PULSE & COMPASS · Anomaly telemetry & query parser"
              subtitle="Unsupervised causal rolling MAD (no accuracy claimed) + deterministic search rules"
              badge={<StatusBadge tone="cyan">Verified</StatusBadge>}
            />
            <div className="space-y-4 p-5 text-xs">
              <div className="rounded-lg border border-white/[0.08] bg-white/[0.02] p-3 space-y-1">
                <div className="flex justify-between font-medium text-white">
                  <span>PULSE · Unusual weeks by Market</span>
                  <span className="font-mono text-amber-300">
                    {pulseCard?.summary?.unusual_mad_flags ?? 50} /{" "}
                    {pulseCard?.summary?.total_evaluated_week_market_metric_points ?? 404} flagged
                  </span>
                </div>
                <p className="text-[11px] text-slate-400">
                  Method: causal rolling median + MAD (past weeks only), compared against IsolationForest (
                  {pulseCard?.summary?.isolation_forest_flags ?? 31} flags,{" "}
                  {pulseCard?.summary?.overlap_mad_and_isolation_forest_weeks ?? 25} overlap). A flag is an observation, not a cause; accuracy_reported=false.
                </p>
              </div>

              <div className="rounded-lg border border-white/[0.08] bg-white/[0.02] p-3 space-y-1">
                <div className="flex justify-between font-medium text-white">
                  <span>COMPASS · Market discovery rule parser</span>
                  <span className="font-mono text-emerald-300">
                    {compassCard?.after_correct ?? 12} / {compassCard?.total_queries ?? 12} passed (was{" "}
                    {compassCard?.before_correct ?? 2}/12)
                  </span>
                </div>
                <p className="text-[11px] text-slate-400">
                  Strict operator precedence &ldquo;before X&rdquo; -&gt; &ldquo;after Y&rdquo;, regional phrase preservation, and explicit &ldquo;not understood&rdquo; on unrecognized phrasing without guessing defaults.
                </p>
              </div>
            </div>
          </TelemetryPanel>
        </div>
      )}

      {/* TAB 5: DATASETS & BOTTLE-NECK STAGING */}
      {activeTab === "DATASETS" && (
        <div className="space-y-6">
          <TelemetryPanel>
            <PanelHeader
              title="Data sources, benchmarks & APIs"
              subtitle="Verified active feeds alongside unconfigured external connectors (no fabricated live AIS/UN Comtrade streams)"
            />
            <div className="divide-y divide-white/[0.06] text-xs">
              {(catalog?.datasets || []).map((ds) => (
                <div
                  key={ds.dataset_id}
                  className="flex flex-col gap-2 px-6 py-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-white">{ds.name}</span>
                      <ProvenanceBadge provenance={ds.provenance} />
                      <StatusBadge tone={ds.availability === "ACTIVE" ? "teal" : "slate"}>
                        {ds.availability}
                      </StatusBadge>
                    </div>
                    <p className="text-slate-400">
                      {ds.provider} · Endpoint:{" "}
                      <code className="font-mono text-sky-300">{ds.api_endpoint}</code> · Records:{" "}
                      <span className="font-mono text-white">
                        {ds.record_count.toLocaleString()}
                      </span>
                    </p>
                  </div>
                  <span className="font-mono text-[11px] text-slate-400">
                    {ds.historical_coverage}
                  </span>
                </div>
              ))}
            </div>
          </TelemetryPanel>

          <TelemetryPanel>
            <PanelHeader
              title="Detected network bottlenecks & port staging"
              subtitle="Stage any bottleneck directly into Scenario Lab for cascade simulation"
            />
            <div className="divide-y divide-white/[0.06]">
              {(displayTwin?.nodes || [])
                .filter((n) => bottlenecks.includes(n.node_id) || n.node_type === "PORT")
                .map((node) => {
                  const isBottleneck = bottlenecks.includes(node.node_id);
                  return (
                    <div
                      key={node.node_id}
                      className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Cpu className="h-4 w-4 text-slate-400" strokeWidth={1.5} />
                          <span className="font-mono text-xs text-sky-300">{node.node_id}</span>
                          <span className="text-sm font-medium text-white">{node.name}</span>
                          {isBottleneck && <StatusBadge tone="amber">Bottleneck</StatusBadge>}
                        </div>
                        <p className="text-xs text-slate-400">
                          {node.city}, {node.country} · Capacity{" "}
                          {node.capacity_per_day.toLocaleString()} units/day · Source:{" "}
                          {node.data_source}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          stageEntityForScenario({
                            entityType: "NODE",
                            id: node.node_id,
                            label: node.name,
                            region: node.region,
                            suggestedCategory:
                              node.node_type === "PORT" ? "PORT_CONGESTION" : "LABOR_STRIKE",
                            suggestedDelayHours: 96,
                            suggestedRadiusKm: 60,
                            suggestedSeverity: "HIGH",
                            sourceDatasetId: "ASTRA-GEO-TOPOLOGY-V2",
                          });
                          router.push("/simulator");
                        }}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/[0.06] px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-white/[0.12]"
                      >
                        <Send className="h-3.5 w-3.5" strokeWidth={1.5} />
                        Simulate shock
                      </button>
                    </div>
                  );
                })}
            </div>
          </TelemetryPanel>
        </div>
      )}
    </div>
  );
}
