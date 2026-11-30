"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  Edge,
  MarkerType,
  Node,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  AlertOctagon,
  CheckCircle2,
  Loader2,
  Play,
  ShieldCheck,
  Sliders,
} from "lucide-react";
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
  api,
  CascadeSimulationResponse,
  NetworkTwinResponse,
} from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Skeleton,
} from "@/components/ui/primitives";
import { useDetailDrawer } from "@/components/DrawerContext";

const TIER_X: Record<string, number> = {
  SUPPLIER: 40,
  MANUFACTURING_PLANT: 270,
  PORT: 500,
  AIRPORT: 500,
  DISTRIBUTION_CENTER: 740,
  CUSTOMER_MARKET: 980,
};

export default function ScenarioLabPage() {
  const { openDrawer, closeDrawer } = useDetailDrawer();
  const [twin, setTwin] = useState<NetworkTwinResponse | null>(null);
  const [twinLoading, setTwinLoading] = useState(true);
  const [twinError, setTwinError] = useState<string | null>(null);

  const [selectedNodeId, setSelectedNodeId] = useState("PORT-US-LAX");
  const [selectedLaneId, setSelectedLaneId] = useState("");
  const [delayHours, setDelayHours] = useState(96);
  const [radiusKm, setRadiusKm] = useState(45);
  const [category, setCategory] = useState("PORT_CONGESTION");
  const [preferredProfile, setPreferredProfile] = useState("BALANCED");

  const [simResult, setSimResult] = useState<CascadeSimulationResponse | null>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);
  const [stagedBanner, setStagedBanner] = useState<string | null>(null);

  const runSimulation = useCallback(
    (params?: {
      nodeId?: string;
      laneId?: string;
      hours?: number;
      radius?: number;
      cat?: string;
      prof?: string;
    }) => {
      setSimLoading(true);
      setSimError(null);
      setStagedBanner(null);
      const nid = params?.nodeId ?? selectedNodeId;
      const lid = params?.laneId ?? selectedLaneId;
      api
        .simulateCascade({
          disrupted_node_ids: nid ? [nid] : [],
          disrupted_lane_ids: lid ? [lid] : [],
          delay_hours: params?.hours ?? delayHours,
          radius_km: params?.radius ?? radiusKm,
          category: params?.cat ?? category,
          severity: "CRITICAL",
          preferred_profile: params?.prof ?? preferredProfile,
          max_depth: 5,
        })
        .then((res) => setSimResult(res))
        .catch((err: Error) => setSimError(err.message))
        .finally(() => setSimLoading(false));
    },
    [selectedNodeId, selectedLaneId, delayHours, radiusKm, category, preferredProfile]
  );

  useEffect(() => {
    setTwinLoading(true);
    api
      .networkTwin()
      .then((res) => {
        setTwin(res);
        setTwinError(null);
      })
      .catch((err: Error) => setTwinError(err.message))
      .finally(() => setTwinLoading(false));
    runSimulation();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const { rfNodes, rfEdges } = useMemo(() => {
    if (!twin) return { rfNodes: [] as Node[], rfEdges: [] as Edge[] };

    const tierCounts: Record<string, number> = {};
    const impactedMap = new Map<string, number>();
    simResult?.cascade_result.impacted_nodes.forEach((n) => {
      impactedMap.set(n.node_id, n.level);
    });
    const geofencedSet = new Set(simResult?.geofenced_node_ids || []);

    const nodes: Node[] = twin.nodes.map((n) => {
      const idx = tierCounts[n.node_type] ?? 0;
      tierCounts[n.node_type] = idx + 1;
      const x = TIER_X[n.node_type] ?? 400;
      const y = 30 + idx * 108;

      const isOrigin = n.node_id === selectedNodeId || geofencedSet.has(n.node_id);
      const impactLevel = impactedMap.get(n.node_id);
      const isDownstream = !isOrigin && impactLevel !== undefined;

      let border = "1px solid #CBD5E1";
      let bg = "#FFFFFF";
      let badgeText = n.node_type.replace("_", " ");
      if (isOrigin) {
        border = "2px solid #D55E00";
        bg = "#FEF2F2";
        badgeText = "DISRUPTED ORIGIN";
      } else if (isDownstream) {
        border = "2px solid #E69F00";
        bg = "#FFFBEB";
        badgeText = `TIER ${impactLevel} IMPACT`;
      }

      return {
        id: n.node_id,
        position: { x, y },
        data: {
          label: (
            <div className="text-left">
              <div className="font-mono text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                {badgeText}
              </div>
              <div className="text-xs font-semibold text-slate-900 leading-tight">
                {n.node_id}
              </div>
              <div className="text-[10px] text-slate-500 truncate max-w-[155px]">
                {n.city}, {n.country}
              </div>
            </div>
          ),
        },
        style: {
          background: bg,
          border,
          borderRadius: "12px",
          padding: "10px 12px",
          width: 185,
          boxShadow: "0 2px 6px rgba(15,23,42,0.06)",
        },
      };
    });

    const edges: Edge[] = twin.lanes.map((lane) => {
      const isDisruptedLane = lane.lane_id === selectedLaneId;
      const touchesImpacted =
        impactedMap.has(lane.origin_node_id) &&
        impactedMap.has(lane.destination_node_id);

      return {
        id: lane.lane_id,
        source: lane.origin_node_id,
        target: lane.destination_node_id,
        animated: isDisruptedLane || touchesImpacted,
        label: `${lane.mode} (${lane.transit_time_days}d)`,
        labelStyle: { fontSize: 9, fill: "#64748B", fontFamily: "monospace" },
        style: {
          stroke: isDisruptedLane
            ? "#D55E00"
            : touchesImpacted
            ? "#E69F00"
            : "#94A3B8",
          strokeWidth: isDisruptedLane || touchesImpacted ? 2 : 1.2,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isDisruptedLane
            ? "#D55E00"
            : touchesImpacted
            ? "#E69F00"
            : "#94A3B8",
        },
      };
    });

    return { rfNodes: nodes, rfEdges: edges };
  }, [twin, simResult, selectedNodeId, selectedLaneId]);

  const openApprovalDrawer = () => {
    if (!simResult) return;
    const rec = simResult.optimization_result.recommended_plan;
    let localReviewer = "ops.director@astra.io";
    let localNotes = "Staged from Scenario Lab for human dispatch verification.";

    openDrawer({
      title: "Stage Recovery Plan for Approval",
      subtitle: `${rec.profile.label} · execution_performed: False`,
      content: (
        <div className="space-y-5 text-xs">
          <div className="rounded-xl border border-blue-200 bg-astra-accentBg p-4 text-astra-ink space-y-1">
            <div className="font-semibold">{simResult.cascade_result.disruption_title}</div>
            <div className="text-astra-text">
              Recovery Cost: <span className="font-mono">{formatCurrency(rec.total_cost_usd)}</span>{" "}
              · Delay Mitigated:{" "}
              <span className="font-mono">{rec.delay_mitigated_days.toFixed(1)}d</span>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block font-medium text-astra-text">Reviewer Email / ID</label>
            <input
              type="text"
              defaultValue={localReviewer}
              onChange={(e) => {
                localReviewer = e.target.value;
              }}
              className="w-full rounded-xl border border-astra-line px-3.5 py-2.5 text-xs"
            />
          </div>

          <div>
            <label className="mb-1.5 block font-medium text-astra-text">Sign-off Notes</label>
            <textarea
              rows={3}
              defaultValue={localNotes}
              onChange={(e) => {
                localNotes = e.target.value;
              }}
              className="w-full rounded-xl border border-astra-line px-3.5 py-2.5 text-xs"
            />
          </div>

          <button
            type="button"
            onClick={async () => {
              const entry = await api.approveGovernance({
                reviewer_id: localReviewer.trim() || "ops.director@astra.io",
                decision: "APPROVED",
                scenario_title: simResult.cascade_result.disruption_title,
                plan_id: rec.plan_id,
                strategy_profile: rec.profile.name,
                disrupted_nodes: simResult.geofenced_node_ids,
                notes: localNotes,
              });
              setStagedBanner(
                `Staged review ${entry.review_id} to Governance Ledger (execution_performed=False).`
              );
              closeDrawer();
            }}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-astra-emerald px-4 py-3 text-xs font-semibold text-white hover:opacity-90"
          >
            <ShieldCheck className="h-4 w-4" />
            Confirm &amp; Log to Governance Ledger
          </button>
        </div>
      ),
    });
  };

  const exposure = simResult?.cascade_result.financial_exposure;
  const pareto = simResult?.optimization_result.pareto_frontier || [];
  const recPlan = simResult?.optimization_result.recommended_plan;

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-astra-ink">
            Supply Chain Scenario Lab
          </h1>
          <p className="mt-1.5 text-sm text-astra-muted">
            Click any node in the Digital Twin or adjust shock parameters to simulate cascade delays and recovery plans.
          </p>
        </div>
        <button
          type="button"
          disabled={!simResult}
          onClick={openApprovalDrawer}
          className="inline-flex items-center gap-2 rounded-full bg-astra-emerald px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
        >
          <ShieldCheck className="h-4 w-4" />
          Stage Plan for Approval
        </button>
      </div>

      {stagedBanner && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-astra-emeraldBg px-4 py-3 text-xs font-medium text-astra-emerald">
          <CheckCircle2 className="h-4 w-4" />
          <span>{stagedBanner}</span>
        </div>
      )}

      {twinError && <ErrorBanner message={twinError} />}
      {simError && <ErrorBanner message={simError} />}

      {/* Enlarged Full-Width Digital Twin Graph */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <CardTitle>Network Digital Twin (12 Nodes · 14 Multimodal Lanes)</CardTitle>
          <div className="flex items-center gap-4 text-xs text-astra-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#D55E00]" /> Origin Shock
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#E69F00]" /> Downstream Impact
            </span>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          <div className="h-[500px] w-full">
            {twinLoading ? (
              <div className="p-6">
                <Skeleton className="h-[450px] w-full" />
              </div>
            ) : (
              <ReactFlow
                nodes={rfNodes}
                edges={rfEdges}
                fitView
                onNodeClick={(_, node) => {
                  setSelectedNodeId(node.id);
                  runSimulation({ nodeId: node.id });
                }}
              >
                <Background color="#E2E8F0" gap={20} />
                <Controls />
              </ReactFlow>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Spacious Controls + Exposure Summary */}
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-astra-accent" /> Disruption Parameters
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-astra-text">
                Disrupted Node
              </label>
              <select
                value={selectedNodeId}
                onChange={(e) => {
                  setSelectedNodeId(e.target.value);
                  runSimulation({ nodeId: e.target.value });
                }}
                className="w-full rounded-xl border border-astra-line bg-white px-3.5 py-2 text-xs text-astra-ink"
              >
                {(twin?.nodes || []).map((n) => (
                  <option key={n.node_id} value={n.node_id}>
                    {n.node_id} — {n.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-astra-text">
                Optional Disrupted Lane
              </label>
              <select
                value={selectedLaneId}
                onChange={(e) => {
                  setSelectedLaneId(e.target.value);
                  runSimulation({ laneId: e.target.value });
                }}
                className="w-full rounded-xl border border-astra-line bg-white px-3.5 py-2 text-xs text-astra-ink"
              >
                <option value="">None (Node-level shock only)</option>
                {(twin?.lanes || []).map((l) => (
                  <option key={l.lane_id} value={l.lane_id}>
                    {l.lane_id}: {l.origin_node_id} → {l.destination_node_id}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="mb-1 flex justify-between text-xs font-medium">
                <span>Delay Duration</span>
                <span className="font-mono text-astra-accent">
                  {delayHours}h ({(delayHours / 24).toFixed(1)}d)
                </span>
              </div>
              <input
                type="range"
                min={12}
                max={240}
                step={12}
                value={delayHours}
                onChange={(e) => setDelayHours(Number(e.target.value))}
                onMouseUp={() => runSimulation()}
                onTouchEnd={() => runSimulation()}
                className="w-full accent-astra-accent"
              />
            </div>

            <div>
              <div className="mb-1 flex justify-between text-xs font-medium">
                <span>Geofence Radius</span>
                <span className="font-mono text-astra-accent">{radiusKm} km</span>
              </div>
              <input
                type="range"
                min={10}
                max={1000}
                step={15}
                value={radiusKm}
                onChange={(e) => setRadiusKm(Number(e.target.value))}
                onMouseUp={() => runSimulation()}
                onTouchEnd={() => runSimulation()}
                className="w-full accent-astra-accent"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium">Category</label>
                <select
                  value={category}
                  onChange={(e) => {
                    setCategory(e.target.value);
                    runSimulation({ cat: e.target.value });
                  }}
                  className="w-full rounded-xl border border-astra-line bg-white px-2.5 py-2 text-xs"
                >
                  <option value="PORT_CONGESTION">Port Congestion</option>
                  <option value="LABOR_STRIKE">Labor Strike</option>
                  <option value="WEATHER">Weather</option>
                  <option value="CANAL_BOTTLENECK">Canal Bottleneck</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Strategy</label>
                <select
                  value={preferredProfile}
                  onChange={(e) => {
                    setPreferredProfile(e.target.value);
                    runSimulation({ prof: e.target.value });
                  }}
                  className="w-full rounded-xl border border-astra-line bg-white px-2.5 py-2 text-xs"
                >
                  <option value="BALANCED">Balanced</option>
                  <option value="MIN_COST">Min Cost</option>
                  <option value="MIN_DELAY">Min Delay</option>
                  <option value="LOW_CARBON">Low Carbon</option>
                </select>
              </div>
            </div>

            <button
              type="button"
              disabled={simLoading}
              onClick={() => runSimulation()}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-astra-ink px-4 py-2.5 text-xs font-semibold text-white hover:bg-astra-accent disabled:opacity-60"
            >
              {simLoading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              Run Simulation
            </button>
          </CardContent>
        </Card>

        <div className="space-y-6 lg:col-span-8">
          {exposure && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <Card>
                <CardContent className="p-5">
                  <div className="text-xs text-astra-muted">Financial Exposure</div>
                  <div className="mt-1 font-mono text-2xl font-semibold text-[#D55E00]">
                    {formatCurrency(exposure.deterministic_scenario_exposure_usd)}
                  </div>
                  <div className="mt-1 text-[11px] text-astra-muted">
                    {exposure.unique_orders_count} unique orders impacted
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-5">
                  <div className="text-xs text-astra-muted">Impacted Facilities</div>
                  <div className="mt-1 font-mono text-2xl font-semibold text-astra-ink">
                    {simResult.cascade_result.total_impacted_nodes} nodes
                  </div>
                  <div className="mt-1 text-[11px] text-astra-muted">
                    {simResult.cascade_result.total_impacted_shipments} shipments in transit
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-5">
                  <div className="text-xs text-astra-muted">Delay Mitigated</div>
                  <div className="mt-1 font-mono text-2xl font-semibold text-[#009E73]">
                    {recPlan ? `${recPlan.delay_mitigated_days.toFixed(1)} days` : "—"}
                  </div>
                  <div className="mt-1 text-[11px] text-astra-muted">
                    {recPlan?.profile.label || "Balanced"}
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Recovery Strategy Trade-Offs (Pareto Frontier)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={pareto.map((p) => ({
                      name: p.profile.label,
                      totalCost: Math.round(p.total_cost_usd),
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip />
                    <Bar
                      dataKey="totalCost"
                      name="Total Recovery Cost ($)"
                      fill="#0072B2"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {(simResult?.cascade_result.stockout_facilities || []).length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-semibold text-astra-ink">
                    Projected Stockout Alerts
                  </div>
                  {simResult?.cascade_result.stockout_facilities.map((fac) => (
                    <div
                      key={fac.node_id}
                      className="flex items-center justify-between rounded-xl border border-amber-200 bg-astra-amberBg px-4 py-2.5 text-xs"
                    >
                      <span className="flex items-center gap-2 font-medium text-astra-ink">
                        <AlertOctagon className="h-4 w-4 text-[#D55E00]" />
                        {fac.node_id} ({fac.node_name})
                      </span>
                      <span className="font-mono text-[#D55E00]">
                        DOI {fac.doi_days?.toFixed(1) ?? "—"}d ·{" "}
                        {formatCurrency(fac.estimated_shortage_cost_usd)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
