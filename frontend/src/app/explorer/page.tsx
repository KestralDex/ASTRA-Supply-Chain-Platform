"use client";

import React, { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Filter,
  RefreshCw,
  Search,
  Send,
} from "lucide-react";
import {
  DatasetCatalogItem,
  DatasetCategoryKey,
  TwinNode,
  WeatherHazardFeature,
} from "@/lib/api";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import { formatCurrency, formatPercent, cn } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  MetricTile,
  PanelHeader,
  ProvenanceBadge,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";
import { GeoNetworkMap } from "@/components/astra/GeoNetworkMap";
import { useDetailDrawer } from "@/components/DrawerContext";

const CATEGORIES: Array<{ key: "ALL" | DatasetCategoryKey; label: string }> = [
  { key: "ALL", label: "All categories" },
  { key: "GEOSPATIAL_INFRASTRUCTURE", label: "Geospatial infrastructure" },
  { key: "WEATHER_CLIMATE", label: "Weather & climate" },
  { key: "NATURAL_DISASTERS", label: "Natural disasters" },
  { key: "MARITIME_TRANSPORT", label: "Maritime & transport" },
  { key: "TRADE_ECONOMICS", label: "Trade & economics" },
  { key: "OPERATIONAL_SUPPLY_CHAINS", label: "Operational supply chains" },
  { key: "DISRUPTION_INTELLIGENCE", label: "Disruption intelligence" },
];

type DistKey = "shipping_mode" | "market" | "payment_type" | "customer_segment";
type ChartTab = "COHORT" | "FREIGHT" | "EMISSIONS" | "LEAKAGE";

export default function DataExplorerPage() {
  const router = useRouter();
  const { openDrawer } = useDetailDrawer();
  const {
    catalog,
    eda,
    twin,
    loading,
    error,
    refreshIntelligence,
    activeDatasetIds,
    toggleDatasetActive,
    stageEntityForScenario,
    latestSimulation,
  } = useIntelligenceLayer();

  const [selectedCategory, setSelectedCategory] = useState<"ALL" | DatasetCategoryKey>("ALL");
  const [provenanceFilter, setProvenanceFilter] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedNode, setSelectedNode] = useState<TwinNode | null>(null);
  const [selectedHazard, setSelectedHazard] = useState<WeatherHazardFeature | null>(null);
  const [selectedCohortFilter, setSelectedCohortFilter] = useState<string | null>(null);

  const [chartTab, setChartTab] = useState<ChartTab>("COHORT");
  const [activeDim, setActiveDim] = useState<DistKey>("shipping_mode");
  const [showLeaked, setShowLeaked] = useState(false);

  const filteredDatasets = useMemo(() => {
    if (!catalog) return [];
    const q = searchQuery.trim().toLowerCase();
    return catalog.datasets.filter((ds) => {
      if (selectedCategory !== "ALL" && ds.category !== selectedCategory) return false;
      if (provenanceFilter !== "ALL" && ds.provenance !== provenanceFilter) return false;
      if (!q) return true;
      return (
        ds.name.toLowerCase().includes(q) ||
        ds.provider.toLowerCase().includes(q) ||
        ds.geographic_coverage.toLowerCase().includes(q) ||
        ds.description.toLowerCase().includes(q)
      );
    });
  }, [catalog, selectedCategory, provenanceFilter, searchQuery]);

  const cohortChartData = useMemo(() => {
    if (!eda) return [];
    return (eda.distributions[activeDim] || []).map((row) => ({
      name: row.category,
      lateRatePct: Number((row.positive_rate * 100).toFixed(1)),
      sampleCount: row.sample_count,
    }));
  }, [eda, activeDim]);

  const freightChartData = useMemo(() => {
    if (!catalog) return [];
    return catalog.freight_benchmarks.map((row) => ({
      corridor: `${row.origin_region.split("_")[0]}→${row.destination_region.split("_")[0]} (${row.transport_mode})`,
      standardCost: Number(row.standard_cost_per_unit_usd),
      expeditedCost: Number(row.expedited_cost_per_unit_usd),
      transitDays: Number(row.standard_transit_days),
    }));
  }, [catalog]);

  const emissionsChartData = useMemo(() => {
    if (!catalog) return [];
    return catalog.emissions_factors.map((row) => ({
      mode: row.sub_mode.length > 22 ? `${row.sub_mode.slice(0, 22)}…` : row.sub_mode,
      co2e: Number(row.co2e_g_per_tonne_km),
      transportMode: row.transport_mode,
    }));
  }, [catalog]);

  const leakageChartData = useMemo(() => {
    if (!eda) return [];
    const { clean_split, leaked_split } = eda.leakage_comparison;
    return [
      { metric: "Accuracy", clean: clean_split.accuracy * 100, leaked: leaked_split.accuracy * 100 },
      { metric: "Precision", clean: clean_split.precision * 100, leaked: leaked_split.precision * 100 },
      { metric: "Recall", clean: clean_split.recall * 100, leaked: leaked_split.recall * 100 },
      { metric: "F1", clean: clean_split.f1 * 100, leaked: leaked_split.f1 * 100 },
      { metric: "ROC-AUC", clean: clean_split.roc_auc * 100, leaked: leaked_split.roc_auc * 100 },
    ];
  }, [eda]);

  const filteredOrders = useMemo(() => {
    if (!eda) return [];
    const q = searchQuery.trim().toLowerCase();
    return eda.sample_orders
      .filter((row) => {
        if (selectedCohortFilter) {
          const matchesCohort = Object.values(row).some(
            (v) => String(v).toLowerCase() === selectedCohortFilter.toLowerCase()
          );
          if (!matchesCohort) return false;
        }
        if (!q) return true;
        return Object.values(row).some((val) =>
          String(val).toLowerCase().includes(q)
        );
      })
      .slice(0, 20);
  }, [eda, searchQuery, selectedCohortFilter]);

  const handleStageNode = (node: TwinNode) => {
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
  };

  const handleStageHazard = (hz: WeatherHazardFeature) => {
    const isGeo = hz.properties.category === "Geo";
    const targetNodeId = isGeo ? "DC-JP-TYO" : "PORT-US-LAX";
    stageEntityForScenario({
      entityType: "HAZARD",
      id: targetNodeId,
      label: `${hz.properties.event} (${hz.id})`,
      suggestedCategory: isGeo ? "GEOPOLITICAL" : "WEATHER",
      suggestedDelayHours: hz.properties.delay_hours || 72,
      suggestedRadiusKm: hz.properties.radius_km || 120,
      suggestedSeverity: "CRITICAL",
      sourceDatasetId: isGeo
        ? "USGS-SEISMIC-HAZARD-SAMPLE"
        : "NOAA-NWS-WEATHER-SAMPLE",
    });
    router.push("/simulator");
  };

  const inspectDataset = (ds: DatasetCatalogItem) => {
    openDrawer({
      title: ds.name,
      subtitle: `${ds.dataset_id} · ${ds.provider}`,
      content: (
        <div className="space-y-4 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <ProvenanceBadge provenance={ds.provenance} />
            <StatusBadge tone={ds.availability === "ACTIVE" ? "teal" : "crimson"}>
              {ds.availability === "ACTIVE" ? "Active" : "Unavailable"}
            </StatusBadge>
            <StatusBadge tone="slate">{ds.verification_status}</StatusBadge>
          </div>
          <p className="leading-relaxed text-slate-300">{ds.description}</p>
          <div className="grid grid-cols-2 gap-3 rounded-lg border border-white/[0.08] bg-astra-space p-3">
            <div>
              <div className="text-[11px] text-slate-400">Geographic coverage</div>
              <div className="mt-0.5 text-slate-200">{ds.geographic_coverage}</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Historical coverage</div>
              <div className="mt-0.5 text-slate-200">{ds.historical_coverage}</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Format &amp; endpoint</div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-200">
                {ds.data_format} · {ds.api_endpoint}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Update frequency</div>
              <div className="mt-0.5 text-slate-200">{ds.update_frequency}</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Last ingested</div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-200">
                {ds.last_ingested_utc
                  ? new Date(ds.last_ingested_utc).toLocaleString()
                  : "Offline"}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Quality &amp; completeness</div>
              <div className="mt-0.5 font-mono text-slate-200">
                {ds.quality_score != null ? `${ds.quality_score}%` : "N/A"} ·{" "}
                {ds.completeness_pct != null ? `${ds.completeness_pct}%` : "0%"}
              </div>
            </div>
            <div className="col-span-2">
              <div className="text-[11px] text-slate-400">
                Licence &amp; commercial use
              </div>
              <div className="mt-0.5 text-slate-200">
                {ds.license} — {ds.commercial_use}
              </div>
            </div>
          </div>
          {ds.entity_scope.length > 0 && (
            <div>
              <div className="mb-2 text-[11px] text-slate-400">
                Linked entity scope ({ds.entity_scope.length})
              </div>
              <div className="flex flex-wrap gap-1.5">
                {ds.entity_scope.slice(0, 12).map((e) => (
                  <span
                    key={e}
                    className="rounded-md border border-white/[0.08] bg-astra-space px-2 py-0.5 font-mono text-[11px] text-slate-300"
                  >
                    {e}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      ),
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-5 pt-2 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-white sm:text-4xl">
            Data Explorer
          </h1>
          <p className="mt-2 max-w-2xl text-sm font-normal leading-relaxed text-slate-300/90">
            Inspect supply-chain telemetry, verify source quality, and stage entities into Scenario Lab.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={refreshIntelligence}
            className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2.5 text-xs font-medium text-white backdrop-blur-md transition-all duration-200 hover:border-white/30 hover:bg-white/[0.1] active:scale-[0.98]"
          >
            <RefreshCw
              className={cn("h-4 w-4 text-slate-300", loading && "animate-spin")}
              strokeWidth={1.5}
            />
            <span>Sync feeds</span>
          </button>
          <button
            type="button"
            onClick={() => router.push("/simulator")}
            className="group inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-xs font-semibold text-slate-950 shadow-[0_0_30px_-10px_rgba(255,255,255,0.3)] transition-all duration-200 hover:bg-sky-50 active:scale-[0.98]"
          >
            <span>Open Scenario Lab</span>
            <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" strokeWidth={1.5} />
          </button>
        </div>
      </div>

      {error && <AerospaceErrorBanner message={error} onRetry={refreshIntelligence} />}

      {/* Summary Telemetry Strip — 4 balanced metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile
          label="Active feeds"
          value={
            catalog
              ? `${activeDatasetIds.length} / ${catalog.summary.total_datasets}`
              : "—"
          }
          sublabel={
            catalog
              ? `${catalog.summary.unavailable_datasets} external connectors offline`
              : "Loading catalog"
          }
          tone="cyan"
          loading={loading}
        />
        <MetricTile
          label="Average data quality"
          value={catalog ? `${catalog.summary.avg_quality_score}%` : "—"}
          sublabel={
            twin
              ? `${twin.metrics.total_nodes} nodes · ${twin.metrics.total_lanes} lanes`
              : "Schema verified"
          }
          tone="slate"
          loading={loading}
        />
        <MetricTile
          label="Indexed records"
          value={
            catalog ? catalog.summary.total_indexed_records.toLocaleString() : "—"
          }
          sublabel={eda ? eda.dataset_name : "Multi-source"}
          tone="slate"
          loading={loading}
        />
        <MetricTile
          label="Observed late rate"
          value={eda ? formatPercent(eda.late_delivery_rate) : "—"}
          sublabel={eda ? `${eda.late_delivery_count} late order items` : "Historical"}
          tone="amber"
          loading={loading}
        />
      </div>

      {/* Connected Scenario Feedback */}
      {latestSimulation && (
        <TelemetryPanel className="border-white/[0.12]">
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5">
            <div className="flex items-center gap-3">
              <Activity className="h-4 w-4 text-astra-cyan" strokeWidth={1.5} />
              <div className="text-xs">
                <div className="font-mono text-[11px] text-slate-400">
                  Latest simulation · {latestSimulation.label}
                </div>
                <div className="mt-0.5 text-slate-200">
                  Exposure{" "}
                  <span className="font-mono text-rose-300 tabular-nums">
                    {formatCurrency(
                      latestSimulation.result.cascade_result.financial_exposure
                        .deterministic_scenario_exposure_usd
                    )}
                  </span>{" "}
                  · Affected orders{" "}
                  <span className="font-mono text-slate-100 tabular-nums">
                    {latestSimulation.result.cascade_result.total_impacted_orders}
                  </span>{" "}
                  · Plan{" "}
                  <span className="font-mono text-astra-cyan">
                    {latestSimulation.result.optimization_result.recommended_plan.profile.label}
                  </span>
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => router.push("/simulator")}
              className="rounded-lg border border-white/[0.08] bg-astra-surface px-3 py-1.5 text-xs font-medium text-slate-200 transition-colors hover:bg-slate-800"
            >
              Inspect in Scenario Lab
            </button>
          </div>
        </TelemetryPanel>
      )}

      {/* Main Visuals: Geospatial Map (7 cols) + Analytical Chart (5 cols) */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <TelemetryPanel className="lg:col-span-7">
          <PanelHeader
            title="Geospatial infrastructure & hazard coverage"
            subtitle="Click a node or hazard zone to filter intelligence and stage into Scenario Lab"
            badge={
              selectedNode ? (
                <StatusBadge tone="cyan">{selectedNode.node_id}</StatusBadge>
              ) : selectedHazard ? (
                <StatusBadge tone="amber">{selectedHazard.id}</StatusBadge>
              ) : null
            }
            actions={
              selectedNode ? (
                <button
                  type="button"
                  onClick={() => handleStageNode(selectedNode)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-astra-cyan px-3 py-1.5 text-xs font-medium text-slate-950 transition-colors hover:bg-sky-300"
                >
                  <Send className="h-3.5 w-3.5" strokeWidth={1.5} />
                  Simulate node
                </button>
              ) : selectedHazard ? (
                <button
                  type="button"
                  onClick={() => handleStageHazard(selectedHazard)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-amber-400 px-3 py-1.5 text-xs font-medium text-slate-950 transition-colors hover:bg-amber-300"
                >
                  <Send className="h-3.5 w-3.5" strokeWidth={1.5} />
                  Simulate hazard
                </button>
              ) : null
            }
          />
          <div className="p-5">
            <GeoNetworkMap
              nodes={twin?.nodes || []}
              lanes={twin?.lanes || []}
              hazards={catalog?.weather_hazards || []}
              selectedNodeId={selectedNode?.node_id}
              onSelectNode={(n) => {
                setSelectedHazard(null);
                setSelectedNode((prev) => (prev?.node_id === n.node_id ? null : n));
              }}
              onSelectHazard={(hz) => {
                setSelectedNode(null);
                setSelectedHazard((prev) => (prev?.id === hz.id ? null : hz));
              }}
            />
          </div>
        </TelemetryPanel>

        <TelemetryPanel className="lg:col-span-5">
          <PanelHeader
            title="Multi-modal & cohort analytics"
            subtitle="Click bars to cross-filter operational records"
            actions={
              <div className="flex flex-wrap gap-1 rounded-xl border border-white/[0.08] bg-black/40 p-1">
                {(
                  [
                    { k: "COHORT", l: "Orders" },
                    { k: "FREIGHT", l: "Freight" },
                    { k: "EMISSIONS", l: "CO2" },
                    { k: "LEAKAGE", l: "Leakage" },
                  ] as const
                ).map((t) => (
                  <button
                    key={t.k}
                    type="button"
                    onClick={() => setChartTab(t.k)}
                    className={cn(
                      "rounded-lg px-3 py-1 text-xs font-medium transition-all duration-200",
                      chartTab === t.k
                        ? "bg-sky-400 font-semibold text-slate-950 shadow-sm"
                        : "text-slate-400 hover:bg-white/[0.06] hover:text-white"
                    )}
                  >
                    {t.l}
                  </button>
                ))}
              </div>
            }
          />
          <div className="p-5">
            {chartTab === "COHORT" && (
              <>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap gap-1">
                    {(
                      [
                        { k: "shipping_mode", l: "Mode" },
                        { k: "market", l: "Market" },
                        { k: "payment_type", l: "Payment" },
                        { k: "customer_segment", l: "Segment" },
                      ] as const
                    ).map((d) => (
                      <button
                        key={d.k}
                        type="button"
                        onClick={() => {
                          setActiveDim(d.k);
                          setSelectedCohortFilter(null);
                        }}
                        className={cn(
                          "rounded-md border px-2.5 py-1 text-[11px] transition-colors",
                          activeDim === d.k
                            ? "border-sky-400/35 bg-astra-surface text-slate-100"
                            : "border-white/[0.06] bg-astra-space text-slate-400 hover:text-slate-200"
                        )}
                      >
                        {d.l}
                      </button>
                    ))}
                  </div>
                  {selectedCohortFilter && (
                    <button
                      type="button"
                      onClick={() => setSelectedCohortFilter(null)}
                      className="text-xs text-astra-cyan hover:underline"
                    >
                      Clear: {selectedCohortFilter}
                    </button>
                  )}
                </div>
                <div className="h-[295px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={cohortChartData}
                      layout="vertical"
                      margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[0, 100]}
                        tickFormatter={(v) => `${v}%`}
                        tick={{ fontSize: 11, fill: "#94A3B8" }}
                      />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={105}
                        tick={{ fontSize: 11, fill: "#CBD5E1" }}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#090F1B",
                          borderColor: "rgba(255,255,255,0.1)",
                          fontSize: "12px",
                          color: "#E2E8F0",
                        }}
                      />
                      <Bar
                        dataKey="lateRatePct"
                        name="Late rate %"
                        radius={[0, 4, 4, 0]}
                        className="cursor-pointer"
                        onClick={(entry) => {
                          if (entry?.name) {
                            setSelectedCohortFilter((prev) =>
                              prev === entry.name ? null : String(entry.name)
                            );
                          }
                        }}
                      >
                        {cohortChartData.map((entry) => (
                          <Cell
                            key={entry.name}
                            fill={
                              selectedCohortFilter === entry.name
                                ? "#38BDF8"
                                : "#334155"
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </>
            )}

            {chartTab === "FREIGHT" && (
              <div className="h-[330px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={freightChartData.slice(0, 8)}
                    margin={{ top: 8, right: 12, left: 0, bottom: 38 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis
                      dataKey="corridor"
                      angle={-25}
                      textAnchor="end"
                      interval={0}
                      tick={{ fontSize: 10, fill: "#94A3B8" }}
                    />
                    <YAxis tick={{ fontSize: 11, fill: "#94A3B8" }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#090F1B",
                        borderColor: "rgba(255,255,255,0.1)",
                        fontSize: "12px",
                        color: "#E2E8F0",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Bar dataKey="standardCost" name="Standard $/u" fill="#475569" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="expeditedCost" name="Expedited $/u" fill="#38BDF8" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            {chartTab === "EMISSIONS" && (
              <div className="h-[330px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={emissionsChartData}
                    layout="vertical"
                    margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" horizontal={false} />
                    <XAxis type="number" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                    <YAxis
                      type="category"
                      dataKey="mode"
                      width={130}
                      tick={{ fontSize: 10, fill: "#CBD5E1" }}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#090F1B",
                        borderColor: "rgba(255,255,255,0.1)",
                        fontSize: "12px",
                        color: "#E2E8F0",
                      }}
                    />
                    <Bar dataKey="co2e" name="g CO2e / tonne-km" fill="#38BDF8" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            {chartTab === "LEAKAGE" && (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">
                    Chronological 80/20 clean vs. leaked split
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowLeaked((v) => !v)}
                    className={cn(
                      "rounded-md border px-2.5 py-1 text-[11px] transition-colors",
                      showLeaked
                        ? "border-rose-400/35 bg-rose-500/10 text-rose-300"
                        : "border-white/[0.08] bg-astra-space text-slate-400 hover:text-slate-200"
                    )}
                  >
                    {showLeaked ? "Hide leaked" : "Compare leaked"}
                  </button>
                </div>
                <div className="h-[300px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={leakageChartData} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                      <XAxis dataKey="metric" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#94A3B8" }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#090F1B",
                          borderColor: "rgba(255,255,255,0.1)",
                          fontSize: "12px",
                          color: "#E2E8F0",
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar dataKey="clean" name="Clean split %" fill="#14B8A6" radius={[4, 4, 0, 0]} />
                      {showLeaked && (
                        <Bar dataKey="leaked" name="Leaked split %" fill="#EF4444" radius={[4, 4, 0, 0]} />
                      )}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>
        </TelemetryPanel>
      </div>

      {/* Dataset Catalog */}
      <TelemetryPanel>
        <PanelHeader
          title="Dataset catalogue"
          subtitle="Toggle datasets into the Intelligence Layer or inspect provenance, licence and quality"
          badge={<span className="font-mono text-xs text-slate-400">{filteredDatasets.length} sources</span>}
          actions={
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label
                  htmlFor="explorer-search"
                  className="mb-1 block text-[11px] font-medium text-slate-400"
                >
                  Filter datasets
                </label>
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" strokeWidth={1.5} />
                  <input
                    id="explorer-search"
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Name, provider, region"
                    className="w-56 rounded-xl border border-white/[0.09] bg-black/40 py-2 pl-9 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
                  />
                </div>
              </div>
              <div>
                <label
                  htmlFor="explorer-provenance"
                  className="mb-1 block text-[11px] font-medium text-slate-400"
                >
                  Provenance
                </label>
                <select
                  id="explorer-provenance"
                  value={provenanceFilter}
                  onChange={(e) => setProvenanceFilter(e.target.value)}
                  className="rounded-xl border border-white/[0.09] bg-black/40 px-3.5 py-2 text-xs text-slate-100 focus:border-sky-400 focus:outline-none"
                >
                  <option value="ALL">All provenance</option>
                  <option value="HISTORICAL_DATASET">Real historical</option>
                  <option value="BENCHMARK_REFERENCE">Benchmark ref</option>
                  <option value="SYNTHETIC_DEMO">Synthetic demo</option>
                  <option value="UNAVAILABLE">Unavailable</option>
                </select>
              </div>
            </div>
          }
        />

        {/* 7-Category Filter Strip */}
        <div className="flex flex-wrap items-center gap-1.5 border-b border-white/[0.08] px-5 py-3">
          <Filter className="mr-1 h-4 w-4 text-slate-500" strokeWidth={1.5} />
          {CATEGORIES.map((cat) => (
            <button
              key={cat.key}
              type="button"
              onClick={() => setSelectedCategory(cat.key)}
              className={cn(
                "rounded-md border px-2.5 py-1 text-xs transition-colors",
                selectedCategory === cat.key
                  ? "border-sky-400/35 bg-astra-surface text-slate-100"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              )}
            >
              {cat.label}
            </button>
          ))}
        </div>

        {/* Dataset Cards Grid */}
        {filteredDatasets.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
            <p className="text-sm text-slate-300">
              No datasets match the current category or search filter.
            </p>
            <button
              type="button"
              onClick={() => {
                setSelectedCategory("ALL");
                setProvenanceFilter("ALL");
                setSearchQuery("");
              }}
              className="rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
            >
              Reset dataset filters
            </button>
          </div>
        ) : (
        <div className="grid grid-cols-1 gap-4 p-5 md:grid-cols-2 xl:grid-cols-3">
          {filteredDatasets.map((ds) => {
            const isActiveInLayer = activeDatasetIds.includes(ds.dataset_id);
            const isAvailable = ds.availability === "ACTIVE";
            return (
              <div
                key={ds.dataset_id}
                className={cn(
                  "flex flex-col justify-between rounded-xl border p-4 transition-colors",
                  isAvailable
                    ? isActiveInLayer
                      ? "border-white/[0.14] bg-astra-surface"
                      : "border-white/[0.06] bg-astra-space"
                    : "border-rose-500/20 bg-rose-950/10 opacity-80"
                )}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <ProvenanceBadge provenance={ds.provenance} />
                    <span className="font-mono text-[11px] text-slate-400">
                      {ds.data_format}
                    </span>
                  </div>
                  <h3 className="mt-3 text-sm font-medium text-slate-100">
                    {ds.name}
                  </h3>
                  <div className="mt-0.5 text-xs text-slate-400">{ds.provider}</div>
                  <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-slate-300">
                    {ds.description}
                  </p>
                </div>

                <div className="mt-4 space-y-3 border-t border-white/[0.06] pt-3">
                  <div className="grid grid-cols-3 gap-2 text-xs">
                    <div>
                      <span className="text-[11px] text-slate-500">Quality</span>
                      <div className="font-mono text-slate-200 tabular-nums">
                        {ds.quality_score != null ? `${ds.quality_score}%` : "N/A"}
                      </div>
                    </div>
                    <div>
                      <span className="text-[11px] text-slate-500">Complete</span>
                      <div className="font-mono text-slate-200 tabular-nums">
                        {ds.completeness_pct != null ? `${ds.completeness_pct}%` : "0%"}
                      </div>
                    </div>
                    <div>
                      <span className="text-[11px] text-slate-500">Records</span>
                      <div className="font-mono text-slate-200 tabular-nums">
                        {ds.record_count.toLocaleString()}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => inspectDataset(ds)}
                      className="rounded-md border border-white/[0.08] bg-astra-space px-2.5 py-1 text-xs text-slate-300 transition-colors hover:bg-astra-panel hover:text-slate-100"
                    >
                      Metadata
                    </button>
                    {isAvailable ? (
                      <button
                        type="button"
                        onClick={() => toggleDatasetActive(ds.dataset_id)}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors",
                          isActiveInLayer
                            ? "border-teal-400/30 bg-teal-400/10 text-teal-300"
                            : "border-white/[0.08] bg-astra-space text-slate-400 hover:text-slate-200"
                        )}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                        {isActiveInLayer ? "Active" : "Activate"}
                      </button>
                    ) : (
                      <span className="font-mono text-[11px] text-rose-400">
                        Offline
                      </span>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        )}
      </TelemetryPanel>

      {/* Operational Orders Preview Table */}
      <TelemetryPanel>
        <PanelHeader
          title="Operational order records"
          subtitle="Non-PII order-item records normalized into the Intelligence Layer"
          badge={
            selectedCohortFilter ? (
              <StatusBadge tone="amber">Filter: {selectedCohortFilter}</StatusBadge>
            ) : (
              <span className="font-mono text-xs text-slate-400">
                {filteredOrders.length} rows
              </span>
            )
          }
        />
        <div className="overflow-x-auto">
          {filteredOrders.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-3 px-6 py-10 text-center">
              <p className="text-sm text-slate-300">
                No order records match the active cohort or search filter.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSelectedCohortFilter(null);
                  setSearchQuery("");
                }}
                className="rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
              >
                Clear order filters
              </button>
            </div>
          ) : (
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-white/[0.08] bg-astra-space text-[11px] text-slate-400">
                <th className="px-4 py-2.5 font-medium">Order ID</th>
                <th className="px-4 py-2.5 font-medium">Shipping mode</th>
                <th className="px-4 py-2.5 font-medium">Market</th>
                <th className="px-4 py-2.5 font-medium">Region</th>
                <th className="px-4 py-2.5 font-medium">Category</th>
                <th className="px-4 py-2.5 text-right font-medium">Item total</th>
                <th className="px-4 py-2.5 text-center font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {filteredOrders.map((row, i) => {
                const isLate = Number(row["Late_delivery_risk"]) === 1;
                return (
                  <tr key={`${row["Order Id"]}-${i}`} className="hover:bg-astra-surface/50">
                    <td className="px-4 py-2.5 font-mono text-slate-200">
                      {String(row["Order Id"] ?? "—")}
                    </td>
                    <td className="px-4 py-2.5 text-slate-200">
                      {String(row["Shipping Mode"] ?? "—")}
                    </td>
                    <td className="px-4 py-2.5 text-slate-300">
                      {String(row["Market"] ?? "—")}
                    </td>
                    <td className="px-4 py-2.5 text-slate-400">
                      {String(row["Order Region"] ?? "—")}
                    </td>
                    <td className="px-4 py-2.5 text-slate-300">
                      {String(row["Category Name"] ?? "—")}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-slate-200 tabular-nums">
                      {formatCurrency(Number(row["Order Item Total"] ?? 0))}
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <StatusBadge tone={isLate ? "crimson" : "teal"}>
                        {isLate ? "Late" : "On time"}
                      </StatusBadge>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          )}
        </div>
      </TelemetryPanel>
    </div>
  );
}
