"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  ArrowLeft,
  CheckCircle2,
  GitBranch,
  Globe,
  History,
  Layers,
  Loader2,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import {
  api,
  CascadeSimulationResponse,
  TwinLane,
  TwinNode,
} from "@/lib/api";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import {
  deriveSimulationState,
  SCENARIO_PRESETS,
} from "@/lib/simulation-helpers";
import { formatCurrency, cn } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  MetricTile,
  NodeStateBadge,
  PanelHeader,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";
import { DigitalTwinCanvas } from "@/components/astra/DigitalTwinCanvas";
import { GeoNetworkMap } from "@/components/astra/GeoNetworkMap";
import { useDetailDrawer } from "@/components/DrawerContext";

type ViewMode = "TWIN" | "GEOSPATIAL";
type ResultTab = "PROPAGATION" | "RECOVERY" | "COMPARE";

export default function ScenarioLabPage() {
  const router = useRouter();
  const { openDrawer, closeDrawer } = useDetailDrawer();
  const {
    catalog,
    twin,
    loading: intelLoading,
    error: intelError,
    activeDatasets,
    stagedEntity,
    clearStagedEntity,
    scenarioHistory,
    recordSimulationRun,
  } = useIntelligenceLayer();

  const [presetId, setPresetId] = useState("PORT_CLOSURE");
  const [selectedNodeId, setSelectedNodeId] = useState("PORT-US-LAX");
  const [selectedLaneId, setSelectedLaneId] = useState("");
  const [delayHours, setDelayHours] = useState(96);
  const [radiusKm, setRadiusKm] = useState(45);
  const [category, setCategory] = useState("PORT_CONGESTION");
  const [severity, setSeverity] = useState<"LOW" | "MEDIUM" | "HIGH" | "CRITICAL">("CRITICAL");
  const [preferredProfile, setPreferredProfile] = useState("BALANCED");
  const [affectedCapacityPct, setAffectedCapacityPct] = useState(80);
  const [inventoryBufferPct, setInventoryBufferPct] = useState(0);
  const [maxDepth, setMaxDepth] = useState(5);

  const [viewMode, setViewMode] = useState<ViewMode>("TWIN");
  const [resultTab, setResultTab] = useState<ResultTab>("PROPAGATION");
  const [isAnimating, setIsAnimating] = useState(true);
  const [recoveryPreview, setRecoveryPreview] = useState(false);

  const [simResult, setSimResult] = useState<CascadeSimulationResponse | null>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);
  const [stagedBanner, setStagedBanner] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const executeSimulation = useCallback(
    (overrides?: {
      nodeId?: string;
      laneId?: string;
      hours?: number;
      radius?: number;
      cat?: string;
      sev?: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
      prof?: string;
      depth?: number;
      label?: string;
    }) => {
      const nid = overrides?.nodeId ?? selectedNodeId;
      const lid = overrides?.laneId ?? selectedLaneId;
      const hrs = overrides?.hours ?? delayHours;
      const rad = overrides?.radius ?? radiusKm;
      const cat = overrides?.cat ?? category;
      const sev = overrides?.sev ?? severity;
      const prof = overrides?.prof ?? preferredProfile;
      const dep = overrides?.depth ?? maxDepth;

      setSimLoading(true);
      setSimError(null);
      setStagedBanner(null);

      api
        .simulateCascade({
          disrupted_node_ids: nid ? [nid] : [],
          disrupted_lane_ids: lid ? [lid] : [],
          delay_hours: hrs,
          radius_km: rad,
          category: cat,
          severity: sev,
          preferred_profile: prof,
          max_depth: dep,
        })
        .then((res) => {
          setSimResult(res);
          const runId = res.cascade_result.simulation_id || `SIM-${Date.now()}`;
          recordSimulationRun({
            runId,
            label:
              overrides?.label ||
              `${nid || lid} · ${cat.replaceAll("_", " ")} (${hrs}h)`,
            createdAtUtc: new Date().toISOString(),
            params: {
              nodeIds: nid ? [nid] : [],
              laneIds: lid ? [lid] : [],
              delayHours: hrs,
              radiusKm: rad,
              category: cat,
              severity: sev,
              preferredProfile: prof,
              inventoryBufferPct,
              affectedCapacityPct,
            },
            result: res,
          });
        })
        .catch((err: Error) => setSimError(err.message))
        .finally(() => setSimLoading(false));
    },
    [
      selectedNodeId,
      selectedLaneId,
      delayHours,
      radiusKm,
      category,
      severity,
      preferredProfile,
      maxDepth,
      inventoryBufferPct,
      affectedCapacityPct,
      recordSimulationRun,
    ]
  );

  useEffect(() => {
    if (stagedEntity) {
      const nid = stagedEntity.id;
      const hrs = stagedEntity.suggestedDelayHours ?? 96;
      const rad = stagedEntity.suggestedRadiusKm ?? 60;
      const cat = stagedEntity.suggestedCategory ?? "PORT_CONGESTION";
      const sev = stagedEntity.suggestedSeverity ?? "HIGH";
      setSelectedNodeId(nid);
      setDelayHours(hrs);
      setRadiusKm(rad);
      setCategory(cat);
      setSeverity(sev);
      executeSimulation({
        nodeId: nid,
        hours: hrs,
        radius: rad,
        cat,
        sev,
        label: `Explorer handoff: ${stagedEntity.label}`,
      });
      clearStagedEntity();
    } else if (!simResult && !simLoading) {
      executeSimulation();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stagedEntity]);

  const derived = useMemo(
    () =>
      deriveSimulationState(
        twin,
        simResult,
        selectedNodeId,
        affectedCapacityPct,
        inventoryBufferPct,
        recoveryPreview
      ),
    [
      twin,
      simResult,
      selectedNodeId,
      affectedCapacityPct,
      inventoryBufferPct,
      recoveryPreview,
    ]
  );

  const applyPreset = (id: string) => {
    const preset = SCENARIO_PRESETS.find((p) => p.id === id);
    if (!preset) return;
    setPresetId(preset.id);
    setSelectedNodeId(preset.defaultNodeId);
    setSelectedLaneId("");
    setDelayHours(preset.defaultHours);
    setRadiusKm(preset.defaultRadiusKm);
    setCategory(preset.backendCategory);
    setSeverity(preset.defaultSeverity);
    setAffectedCapacityPct(preset.defaultCapacityLossPct);
  };

  const handleReset = () => {
    setRecoveryPreview(false);
    setIsAnimating(true);
    applyPreset("PORT_CLOSURE");
    executeSimulation({
      nodeId: "PORT-US-LAX",
      laneId: "",
      hours: 96,
      radius: 45,
      cat: "PORT_CONGESTION",
      sev: "CRITICAL",
      prof: "BALANCED",
      label: "Reset baseline · PORT-US-LAX (96h)",
    });
  };

  const handleStageGovernance = async (planId: string, profileLabel: string) => {
    try {
      const entry = await api.approveGovernance({
        reviewer_id: "scenario_lab_analyst",
        decision: "APPROVED",
        scenario_title:
          simResult?.cascade_result.disruption_title ||
          `Scenario ${selectedNodeId}`,
        plan_id: planId,
        strategy_profile: profileLabel,
        disrupted_nodes: selectedNodeId ? [selectedNodeId] : [],
        notes: `Staged from Scenario Lab (${preferredProfile}, ${delayHours}h). Advisory only (execution_performed=False).`,
      });
      setStagedBanner(
        `Staged ${planId} (${profileLabel}) to Governance ledger [${entry.review_id}] — execution_performed=false.`
      );
      closeDrawer();
    } catch (err) {
      setSimError(err instanceof Error ? err.message : "Failed to stage approval");
    }
  };

  const inspectNode = (node: TwinNode) => {
    const state = derived.nodeStates[node.node_id] ?? "HEALTHY";
    const impact = simResult?.cascade_result.impacted_nodes.find(
      (n) => n.node_id === node.node_id
    );
    openDrawer({
      title: node.name,
      subtitle: `${node.node_id} · ${node.city}, ${node.country}`,
      content: (
        <div className="space-y-4 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <NodeStateBadge state={state} />
            <StatusBadge tone="slate">{node.node_type.replaceAll("_", " ")}</StatusBadge>
            <StatusBadge tone="violet">{node.data_source}</StatusBadge>
          </div>
          <div className="grid grid-cols-2 gap-3 rounded-lg border border-white/[0.08] bg-astra-space p-3">
            <div>
              <div className="text-[11px] text-slate-400">Daily capacity</div>
              <div className="mt-0.5 font-mono text-slate-100 tabular-nums">
                {node.capacity_per_day.toLocaleString()} units/d
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Current dwell</div>
              <div className="mt-0.5 font-mono text-slate-100 tabular-nums">
                {node.current_dwell_days} days
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Inventory</div>
              <div className="mt-0.5 font-mono text-slate-200 tabular-nums">
                {node.current_inventory_units != null
                  ? `${node.current_inventory_units.toLocaleString()} units`
                  : "Unavailable"}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Daily demand</div>
              <div className="mt-0.5 font-mono text-slate-200 tabular-nums">
                {node.daily_demand_units != null
                  ? `${node.daily_demand_units.toLocaleString()} units/d`
                  : "Unavailable"}
              </div>
            </div>
          </div>

          {impact && (
            <div className="rounded-lg border border-amber-400/25 bg-amber-950/15 p-3">
              <div className="text-[11px] font-medium text-amber-300">
                Cascade tier {impact.level}
              </div>
              <div className="mt-1 text-slate-200">
                Accumulated delay:{" "}
                <span className="font-mono text-amber-300 tabular-nums">
                  +{impact.accumulated_delay_days.toFixed(1)} days
                </span>
              </div>
              <div className="mt-1 font-mono text-[11px] text-slate-400">
                {impact.propagation_path.join(" → ")}
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={() => {
              setSelectedNodeId(node.node_id);
              setSelectedLaneId("");
              executeSimulation({ nodeId: node.node_id, laneId: "" });
              closeDrawer();
            }}
            className="w-full rounded-lg bg-slate-100 py-2 text-xs font-medium text-slate-950 transition-colors hover:bg-white"
          >
            Set as disruption origin &amp; run
          </button>
        </div>
      ),
    });
  };

  const inspectLane = (lane: TwinLane) => {
    openDrawer({
      title: `Corridor ${lane.lane_id}`,
      subtitle: `${lane.origin_node_id} → ${lane.destination_node_id}`,
      content: (
        <div className="space-y-4 text-xs">
          <div className="flex items-center gap-2">
            <StatusBadge tone="cyan">{lane.mode}</StatusBadge>
            <StatusBadge tone={lane.is_active ? "teal" : "crimson"}>
              {lane.is_active ? "Active" : "Blocked"}
            </StatusBadge>
          </div>
          <div className="grid grid-cols-2 gap-3 rounded-lg border border-white/[0.08] bg-astra-space p-3">
            <div>
              <div className="text-[11px] text-slate-400">Transit time</div>
              <div className="mt-0.5 font-mono text-slate-100 tabular-nums">{lane.transit_time_days} days</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Unit cost</div>
              <div className="mt-0.5 font-mono text-slate-100 tabular-nums">${lane.cost_per_unit_usd}/u</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Distance</div>
              <div className="mt-0.5 font-mono text-slate-200 tabular-nums">{lane.distance_km.toLocaleString()} km</div>
            </div>
            <div>
              <div className="text-[11px] text-slate-400">Carbon</div>
              <div className="mt-0.5 font-mono text-slate-200 tabular-nums">{lane.carbon_kg_per_unit} kg CO2/u</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              setSelectedLaneId(lane.lane_id);
              executeSimulation({ laneId: lane.lane_id });
              closeDrawer();
            }}
            className="w-full rounded-lg bg-rose-500 py-2 text-xs font-medium text-white transition-colors hover:bg-rose-400"
          >
            Simulate lane blockage
          </button>
        </div>
      ),
    });
  };

  const exposure = simResult?.cascade_result.financial_exposure;
  const recPlan = simResult?.optimization_result.recommended_plan;
  const pareto = simResult?.optimization_result.pareto_frontier || [];

  const paretoChartData = useMemo(
    () =>
      pareto.map((p) => ({
        strategy: p.profile.label,
        totalCost: Math.round(p.total_cost_usd),
        mitigatedDays: Number(p.delay_mitigated_days.toFixed(1)),
        carbonKg: Math.round(p.total_carbon_kg),
      })),
    [pareto]
  );

  const comparedRuns = useMemo(() => {
    if (compareIds.length > 0) {
      return scenarioHistory.filter((r) => compareIds.includes(r.runId));
    }
    return scenarioHistory.slice(0, 3);
  }, [scenarioHistory, compareIds]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium tracking-[-0.03em] text-white sm:text-4xl">
            Scenario Lab
          </h1>
          <p className="mt-1.5 text-sm text-slate-300/90 leading-relaxed">
            Simulate multi-tier disruption propagation and optimize recovery across{" "}
            <span className="font-mono text-sky-300">{activeDatasets.length}</span> active intelligence feeds.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => router.push("/explorer")}
            className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2.5 text-xs font-medium text-white backdrop-blur-md transition-all duration-200 hover:border-white/30 hover:bg-white/[0.1]"
          >
            <ArrowLeft className="h-4 w-4 text-slate-300" strokeWidth={1.5} />
            <span>Data Explorer</span>
          </button>
          <button
            type="button"
            onClick={() => setIsAnimating((v) => !v)}
            className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2.5 text-xs font-medium text-white backdrop-blur-md transition-all duration-200 hover:border-white/30 hover:bg-white/[0.1]"
          >
            {isAnimating ? (
              <Pause className="h-4 w-4 text-slate-300" strokeWidth={1.5} />
            ) : (
              <Play className="h-4 w-4 text-slate-300" strokeWidth={1.5} />
            )}
            <span>{isAnimating ? "Pause flow" : "Resume flow"}</span>
          </button>
          <button
            type="button"
            onClick={() => setRecoveryPreview((v) => !v)}
            className={cn(
              "inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-xs font-medium transition-all duration-200",
              recoveryPreview
                ? "border-sky-400 bg-sky-400 font-semibold text-slate-950 shadow-sm"
                : "border-white/15 bg-white/[0.06] text-white backdrop-blur-md hover:border-white/30 hover:bg-white/[0.1]"
            )}
          >
            <GitBranch className="h-4 w-4" strokeWidth={1.5} />
            <span>{recoveryPreview ? "Viewing recovery" : "Preview recovery"}</span>
          </button>
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2.5 text-xs font-medium text-slate-200 backdrop-blur-md transition-all duration-200 hover:border-white/30 hover:bg-white/[0.1]"
          >
            <RotateCcw className="h-4 w-4 text-slate-300" strokeWidth={1.5} />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {(intelError || simError) && (
        <AerospaceErrorBanner
          message={simError || intelError || "Simulation error"}
          onRetry={() => executeSimulation()}
        />
      )}

      {stagedBanner && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-teal-400/25 bg-teal-950/20 px-4 py-3 text-xs text-teal-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-teal-400" strokeWidth={1.5} />
            <span>{stagedBanner}</span>
          </div>
          <StatusBadge tone="teal">Advisory only</StatusBadge>
        </div>
      )}

      {/* Cockpit Grid: Configuration Rail (4 cols) + Primary Digital Twin (8 cols) */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <TelemetryPanel className="lg:col-span-4">
          <PanelHeader
            title="Disruption parameters"
            subtitle="Configure shock profile and inventory assumptions"
            badge={<Sliders className="h-4 w-4 text-slate-400" strokeWidth={1.5} />}
          />
          <div className="space-y-4 p-4 text-xs">
            <div>
              <div className="mb-2 text-xs text-slate-400">Scenario type</div>
              <div className="grid grid-cols-2 gap-1.5">
                {SCENARIO_PRESETS.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => applyPreset(p.id)}
                    className={cn(
                      "rounded-lg border px-2.5 py-2 text-left text-xs transition-colors",
                      presetId === p.id
                        ? "border-sky-400/40 bg-astra-surface text-slate-100"
                        : "border-white/[0.06] bg-astra-space text-slate-400 hover:text-slate-200"
                    )}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-slate-400">
                  Target node
                </label>
                <select
                  value={selectedNodeId}
                  onChange={(e) => setSelectedNodeId(e.target.value)}
                  className="w-full rounded-lg border border-white/[0.08] bg-astra-space px-2.5 py-1.5 font-mono text-xs text-slate-200 focus:border-astra-cyan focus:outline-none"
                >
                  {(twin?.nodes || []).map((n) => (
                    <option key={n.node_id} value={n.node_id}>
                      {n.node_id} ({n.city})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">
                  Severity
                </label>
                <select
                  value={severity}
                  onChange={(e) =>
                    setSeverity(e.target.value as "LOW" | "MEDIUM" | "HIGH" | "CRITICAL")
                  }
                  className="w-full rounded-lg border border-white/[0.08] bg-astra-space px-2.5 py-1.5 font-mono text-xs text-slate-200 focus:border-astra-cyan focus:outline-none"
                >
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                  <option value="CRITICAL">Critical</option>
                </select>
              </div>
            </div>

            <div className="space-y-3 rounded-lg border border-white/[0.06] bg-astra-space p-3">
              <div>
                <div className="flex justify-between text-xs">
                  <span className="text-slate-400">Duration shock</span>
                  <span className="font-mono text-slate-200 tabular-nums">
                    {delayHours}h ({(delayHours / 24).toFixed(1)}d)
                  </span>
                </div>
                <input
                  type="range"
                  min={12}
                  max={360}
                  step={12}
                  value={delayHours}
                  onChange={(e) => setDelayHours(Number(e.target.value))}
                  className="mt-1.5 w-full accent-sky-400"
                />
              </div>

              <div>
                <div className="flex justify-between text-xs">
                  <span className="text-slate-400">Geographic impact radius</span>
                  <span className="font-mono text-slate-200 tabular-nums">{radiusKm} km</span>
                </div>
                <input
                  type="range"
                  min={10}
                  max={500}
                  step={10}
                  value={radiusKm}
                  onChange={(e) => setRadiusKm(Number(e.target.value))}
                  className="mt-1.5 w-full accent-sky-400"
                />
              </div>

              <div>
                <div className="flex justify-between text-xs">
                  <span className="text-slate-400">Affected capacity</span>
                  <span className="font-mono text-slate-200 tabular-nums">{affectedCapacityPct}%</span>
                </div>
                <input
                  type="range"
                  min={10}
                  max={100}
                  step={5}
                  value={affectedCapacityPct}
                  onChange={(e) => setAffectedCapacityPct(Number(e.target.value))}
                  className="mt-1.5 w-full accent-sky-400"
                />
              </div>

              <div>
                <div className="flex justify-between text-xs">
                  <span className="text-slate-400">Inventory safety buffer</span>
                  <span className="font-mono text-slate-200 tabular-nums">+{inventoryBufferPct}% DOI</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={10}
                  value={inventoryBufferPct}
                  onChange={(e) => setInventoryBufferPct(Number(e.target.value))}
                  className="mt-1.5 w-full accent-sky-400"
                />
              </div>
            </div>

            <div>
              <label className="mb-2 block text-xs text-slate-400">
                Recovery optimization strategy
              </label>
              <div className="grid grid-cols-2 gap-1.5">
                {[
                  { k: "BALANCED", l: "Balanced" },
                  { k: "SPEED_FIRST", l: "Speed first" },
                  { k: "COST_FIRST", l: "Cost first" },
                  { k: "CARBON_FIRST", l: "Carbon first" },
                ].map((prof) => (
                  <button
                    key={prof.k}
                    type="button"
                    onClick={() => setPreferredProfile(prof.k)}
                    className={cn(
                      "rounded-lg border px-2.5 py-1.5 text-xs transition-colors",
                      preferredProfile === prof.k
                        ? "border-sky-400/40 bg-astra-surface text-slate-100"
                        : "border-white/[0.06] bg-astra-space text-slate-400 hover:text-slate-200"
                    )}
                  >
                    {prof.l}
                  </button>
                ))}
              </div>
            </div>

            <button
              type="button"
              onClick={() => executeSimulation()}
              disabled={simLoading}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-white py-3 text-xs font-semibold text-slate-950 shadow-[0_0_30px_-10px_rgba(255,255,255,0.3)] transition-all duration-200 hover:bg-sky-50 active:scale-[0.98] disabled:opacity-60"
            >
              {simLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.5} />
              ) : (
                <Play className="h-4 w-4" strokeWidth={1.5} />
              )}
              <span>{simLoading ? "Running simulation..." : "Run simulation"}</span>
            </button>
          </div>
        </TelemetryPanel>

        <TelemetryPanel className="lg:col-span-8">
          <PanelHeader
            title="Digital twin network"
            subtitle="Click a node or lane to inspect telemetry or trigger localized disruption"
            badge={
              simResult ? (
                <StatusBadge tone={recoveryPreview ? "cyan" : "crimson"}>
                  {recoveryPreview ? "Recovery preview" : "Cascade active"}
                </StatusBadge>
              ) : null
            }
            actions={
              <div className="flex items-center gap-1 rounded-xl border border-white/[0.08] bg-black/40 p-1">
                <button
                  type="button"
                  onClick={() => setViewMode("TWIN")}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-medium transition-all duration-200",
                    viewMode === "TWIN"
                      ? "bg-sky-400 font-semibold text-slate-950 shadow-sm"
                      : "text-slate-400 hover:bg-white/[0.06] hover:text-white"
                  )}
                >
                  <Layers className="h-4 w-4" strokeWidth={1.5} />
                  Network graph
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode("GEOSPATIAL")}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-medium transition-all duration-200",
                    viewMode === "GEOSPATIAL"
                      ? "bg-sky-400 font-semibold text-slate-950 shadow-sm"
                      : "text-slate-400 hover:bg-white/[0.06] hover:text-white"
                  )}
                >
                  <Globe className="h-4 w-4" strokeWidth={1.5} />
                  Geospatial map
                </button>
              </div>
            }
          />
          <div className="p-4">
            {intelLoading ? (
              <div className="h-[480px] animate-pulse rounded-lg bg-slate-900/70" />
            ) : viewMode === "TWIN" ? (
              <DigitalTwinCanvas
                nodes={twin?.nodes || []}
                lanes={twin?.lanes || []}
                nodeStates={derived.nodeStates}
                selectedNodeId={selectedNodeId}
                selectedLaneId={selectedLaneId}
                impactedLaneIds={derived.impactedLaneIds}
                recoveryLaneIds={derived.recoveryLaneIds}
                isAnimating={isAnimating}
                onSelectNode={inspectNode}
                onSelectLane={inspectLane}
                heightClass="h-[480px]"
              />
            ) : (
              <GeoNetworkMap
                nodes={twin?.nodes || []}
                lanes={twin?.lanes || []}
                hazards={catalog?.weather_hazards || []}
                selectedNodeId={selectedNodeId}
                nodeStates={derived.nodeStates}
                geofenceCenterNodeId={selectedNodeId}
                geofenceRadiusKm={radiusKm}
                onSelectNode={inspectNode}
                heightClass="h-[460px]"
              />
            )}
          </div>
        </TelemetryPanel>
      </div>

      {/* Primary Simulation Results (4 metrics) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile
          label="Value at risk"
          value={
            exposure
              ? formatCurrency(exposure.deterministic_scenario_exposure_usd)
              : "—"
          }
          sublabel={
            exposure
              ? `Probability-weighted ${formatCurrency(exposure.probability_weighted_expected_loss_usd)}`
              : "Exposure"
          }
          tone="crimson"
          loading={simLoading}
        />
        <MetricTile
          label="Affected orders"
          value={simResult?.cascade_result.total_impacted_orders ?? "—"}
          sublabel={`${simResult?.cascade_result.total_impacted_shipments ?? 0} shipments in path`}
          tone="slate"
          loading={simLoading}
        />
        <MetricTile
          label="Added delivery delay"
          value={`+${derived.maxAddedDelayDays.toFixed(1)}d`}
          sublabel={`Initial shock ${delayHours}h`}
          tone="amber"
          loading={simLoading}
        />
        <MetricTile
          label="Minimum days of inventory"
          value={derived.minDoiDays != null ? `${derived.minDoiDays}d` : "N/A"}
          sublabel={`Safety buffer +${inventoryBufferPct}%`}
          tone="cyan"
          loading={simLoading}
        />
      </div>

      {/* Secondary Instrument Strip */}
      <div className="grid grid-cols-2 gap-4 rounded-2xl border border-white/[0.08] bg-[#040812]/70 px-6 py-4 backdrop-blur-xl sm:grid-cols-4">
        <div>
          <div className="text-xs text-slate-400">Affected suppliers</div>
          <div className="mt-0.5 font-mono text-sm text-slate-100 tabular-nums">
            {derived.affectedSuppliersCount} ({simResult?.cascade_result.total_impacted_nodes ?? 0} total nodes)
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Network capacity loss</div>
          <div className="mt-0.5 font-mono text-sm text-slate-100 tabular-nums">
            {derived.networkCapacityLossPct}%
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Estimated recovery time</div>
          <div className="mt-0.5 font-mono text-sm text-astra-cyan tabular-nums">
            {derived.estimatedRecoveryHours}h ({(derived.estimatedRecoveryHours / 24).toFixed(1)}d)
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Cascading depth</div>
          <div className="mt-0.5 font-mono text-sm text-slate-100 tabular-nums">
            Tier {simResult?.cascade_result.max_depth_reached ?? 0} / {maxDepth}
          </div>
        </div>
      </div>

      {/* Analysis & Recovery Optimization */}
      <TelemetryPanel>
        <PanelHeader
          title="Simulation intelligence & recovery optimization"
          subtitle="Analyze cascading paths, compare HiGHS MILP Pareto strategies, and stage human-approved plans"
          actions={
            <div className="flex flex-wrap gap-1 rounded-xl border border-white/[0.08] bg-black/40 p-1">
              {(
                [
                  { k: "PROPAGATION", l: "Cascade & before/after", icon: Activity },
                  { k: "RECOVERY", l: "Recovery Pareto", icon: ShieldCheck },
                  { k: "COMPARE", l: `History (${scenarioHistory.length})`, icon: History },
                ] as const
              ).map((t) => {
                const Icon = t.icon;
                return (
                  <button
                    key={t.k}
                    type="button"
                    onClick={() => setResultTab(t.k)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-medium transition-all duration-200",
                      resultTab === t.k
                        ? "bg-sky-400 font-semibold text-slate-950 shadow-sm"
                        : "text-slate-400 hover:bg-white/[0.06] hover:text-white"
                    )}
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.5} />
                    {t.l}
                  </button>
                );
              })}
            </div>
          }
        />

        {resultTab === "PROPAGATION" && (
          <div className="grid grid-cols-1 gap-5 p-5 lg:grid-cols-12">
            <div className="space-y-3 lg:col-span-5">
              <h3 className="text-xs font-medium text-slate-300">
                Before vs. after disruption
              </h3>
              <div className="overflow-hidden rounded-lg border border-white/[0.08]">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/[0.08] bg-astra-space text-[11px] text-slate-400">
                      <th className="px-3 py-2 font-medium">Metric</th>
                      <th className="px-3 py-2 text-right font-medium">Baseline</th>
                      <th className="px-3 py-2 text-right font-medium">Disrupted</th>
                      <th className="px-3 py-2 text-right font-medium">With recovery</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.05]">
                    <tr>
                      <td className="px-3 py-2.5 text-slate-300">Active nodes</td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-200 tabular-nums">
                        {twin?.metrics.total_nodes ?? 0}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-rose-300 tabular-nums">
                        {(twin?.metrics.total_nodes ?? 0) -
                          (simResult?.cascade_result.total_impacted_nodes ?? 0)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-sky-300 tabular-nums">
                        {twin?.metrics.total_nodes ?? 0}
                      </td>
                    </tr>
                    <tr>
                      <td className="px-3 py-2.5 text-slate-300">Added delay</td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-200 tabular-nums">0.0d</td>
                      <td className="px-3 py-2.5 text-right font-mono text-amber-300 tabular-nums">
                        +{derived.maxAddedDelayDays.toFixed(1)}d
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-sky-300 tabular-nums">
                        {recPlan ? `${recPlan.residual_delay_days.toFixed(1)}d` : "—"}
                      </td>
                    </tr>
                    <tr>
                      <td className="px-3 py-2.5 text-slate-300">Net exposure</td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-200 tabular-nums">$0</td>
                      <td className="px-3 py-2.5 text-right font-mono text-rose-300 tabular-nums">
                        {exposure
                          ? formatCurrency(exposure.deterministic_scenario_exposure_usd)
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-sky-300 tabular-nums">
                        {recPlan ? formatCurrency(recPlan.total_cost_usd) : "—"}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div className="space-y-3 lg:col-span-7">
              <h3 className="text-xs font-medium text-slate-300">
                Multi-tier propagation chain ({simResult?.cascade_result.impacted_nodes.length ?? 0} nodes)
              </h3>
              <div className="max-h-[250px] overflow-y-auto rounded-lg border border-white/[0.08]">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-astra-space text-[11px] text-slate-400">
                    <tr className="border-b border-white/[0.08]">
                      <th className="px-3 py-2 font-medium">Tier</th>
                      <th className="px-3 py-2 font-medium">Entity</th>
                      <th className="px-3 py-2 font-medium">Path</th>
                      <th className="px-3 py-2 text-right font-medium">Delay</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.05]">
                    {(simResult?.cascade_result.impacted_nodes || []).map((n) => (
                      <tr key={n.node_id} className="hover:bg-astra-surface/50">
                        <td className="px-3 py-2 font-mono text-amber-300">T{n.level}</td>
                        <td className="px-3 py-2">
                          <div className="font-medium text-slate-200">{n.node_name}</div>
                          <div className="font-mono text-[11px] text-slate-400">{n.node_id}</div>
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] text-slate-400">
                          {n.propagation_path.join(" → ")}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-rose-300 tabular-nums">
                          +{n.accumulated_delay_days.toFixed(1)}d
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {resultTab === "RECOVERY" && (
          <div className="grid grid-cols-1 gap-5 p-5 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <h3 className="mb-3 text-xs font-medium text-slate-300">
                Pareto recovery trade-offs
              </h3>
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={paretoChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="strategy" tick={{ fontSize: 11, fill: "#94A3B8" }} />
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
                    <Bar dataKey="totalCost" name="Total cost ($)" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="carbonKg" name="Carbon (kg)" fill="#475569" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="space-y-3 lg:col-span-7">
              <h3 className="text-xs font-medium text-slate-300">
                Alternative recovery strategies (HiGHS MILP)
              </h3>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {pareto.map((plan) => {
                  const isRec = plan.plan_id === recPlan?.plan_id;
                  return (
                    <div
                      key={plan.plan_id}
                      className={cn(
                        "rounded-xl border p-4 text-xs",
                        isRec
                          ? "border-teal-400/35 bg-astra-surface"
                          : "border-white/[0.08] bg-astra-space"
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-slate-100">
                          {plan.profile.label}
                        </span>
                        {isRec && <StatusBadge tone="teal">Recommended</StatusBadge>}
                      </div>
                      <p className="mt-1 text-xs text-slate-400">
                        {plan.profile.description}
                      </p>
                      <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                        <div>
                          <span className="text-[11px] text-slate-500">Cost</span>
                          <div className="font-mono text-slate-200 tabular-nums">
                            {formatCurrency(plan.total_cost_usd)}
                          </div>
                        </div>
                        <div>
                          <span className="text-[11px] text-slate-500">Mitigated</span>
                          <div className="font-mono text-teal-300 tabular-nums">
                            {plan.delay_mitigated_days.toFixed(1)}d
                          </div>
                        </div>
                        <div>
                          <span className="text-[11px] text-slate-500">Carbon</span>
                          <div className="font-mono text-slate-200 tabular-nums">
                            {Math.round(plan.total_carbon_kg)} kg
                          </div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          handleStageGovernance(plan.plan_id, plan.profile.label)
                        }
                        className="mt-3 w-full rounded-lg border border-white/[0.1] bg-astra-panel py-1.5 text-xs font-medium text-slate-200 transition-colors hover:bg-slate-800"
                      >
                        Stage for governance approval
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {resultTab === "COMPARE" && (
          <div className="space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
              <span>
                Select up to 3 scenario runs from this session to compare side-by-side.
              </span>
              <span className="font-mono text-xs text-slate-300">
                {scenarioHistory.length} runs recorded
              </span>
            </div>
            <div className="overflow-x-auto rounded-lg border border-white/[0.08]">
              {comparedRuns.length === 0 ? (
                <div className="flex flex-col items-center justify-center gap-3 px-6 py-10 text-center">
                  <p className="text-sm text-slate-300">
                    No simulation runs recorded in this session yet.
                  </p>
                  <button
                    type="button"
                    onClick={() => executeSimulation()}
                    className="rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
                  >
                    Run baseline simulation
                  </button>
                </div>
              ) : (
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/[0.08] bg-astra-space text-[11px] text-slate-400">
                    <th className="px-3 py-2 font-medium">Compare</th>
                    <th className="px-3 py-2 font-medium">Scenario</th>
                    <th className="px-3 py-2 font-medium">Shock</th>
                    <th className="px-3 py-2 text-right font-medium">Exposure</th>
                    <th className="px-3 py-2 text-right font-medium">Orders</th>
                    <th className="px-3 py-2 text-right font-medium">Recommended cost</th>
                    <th className="px-3 py-2 text-right font-medium">Delay mitigated</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.05]">
                  {comparedRuns.map((run) => {
                    const checked = compareIds.includes(run.runId);
                    return (
                      <tr key={run.runId} className="hover:bg-astra-surface/50">
                        <td className="px-3 py-2">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setCompareIds((prev) =>
                                prev.includes(run.runId)
                                  ? prev.filter((id) => id !== run.runId)
                                  : [...prev, run.runId].slice(-3)
                              )
                            }
                            aria-label={`Compare ${run.label}`}
                          />
                        </td>
                        <td className="px-3 py-2 font-medium text-slate-200">{run.label}</td>
                        <td className="px-3 py-2 font-mono text-slate-400">
                          {run.params.delayHours}h · {run.params.severity}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-rose-300 tabular-nums">
                          {formatCurrency(
                            run.result.cascade_result.financial_exposure
                              .deterministic_scenario_exposure_usd
                          )}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-200 tabular-nums">
                          {run.result.cascade_result.total_impacted_orders}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-200 tabular-nums">
                          {formatCurrency(
                            run.result.optimization_result.recommended_plan.total_cost_usd
                          )}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-teal-300 tabular-nums">
                          {run.result.optimization_result.recommended_plan.delay_mitigated_days.toFixed(1)}d
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              )}
            </div>
          </div>
        )}
      </TelemetryPanel>
    </div>
  );
}
