"use client";

import React, { useMemo } from "react";
import {
  Background,
  Controls,
  Edge,
  MarkerType,
  Node,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { TwinLane, TwinNode } from "@/lib/api";
import { NodeHealthState } from "./AstraPrimitives";

const TIER_X: Record<string, number> = {
  SUPPLIER: 30,
  MANUFACTURING_PLANT: 255,
  WAREHOUSE: 255,
  PORT: 485,
  AIRPORT: 485,
  DISTRIBUTION_CENTER: 730,
  CUSTOMER_MARKET: 970,
};

const STATE_STYLES: Record<
  NodeHealthState,
  { border: string; bg: string; tag: string; tagColor: string }
> = {
  HEALTHY: {
    border: "1px solid rgba(20, 184, 166, 0.45)",
    bg: "#090F1B",
    tag: "HEALTHY",
    tagColor: "#14B8A6",
  },
  AT_RISK: {
    border: "1.5px solid rgba(245, 158, 11, 0.8)",
    bg: "rgba(120, 53, 15, 0.22)",
    tag: "AT RISK",
    tagColor: "#F59E0B",
  },
  DISRUPTED: {
    border: "2px solid #EF4444",
    bg: "rgba(127, 29, 29, 0.28)",
    tag: "DISRUPTED",
    tagColor: "#F87171",
  },
  CRITICAL: {
    border: "2px solid #F43F5E",
    bg: "rgba(136, 19, 55, 0.32)",
    tag: "CRITICAL",
    tagColor: "#FB7185",
  },
  RECOVERING: {
    border: "1.5px solid #38BDF8",
    bg: "rgba(12, 74, 110, 0.28)",
    tag: "RECOVERING",
    tagColor: "#38BDF8",
  },
  RECOVERED: {
    border: "1.5px solid #14B8A6",
    bg: "rgba(17, 94, 89, 0.22)",
    tag: "RECOVERED",
    tagColor: "#2DD4BF",
  },
};

interface DigitalTwinCanvasProps {
  nodes: TwinNode[];
  lanes: TwinLane[];
  nodeStates: Record<string, NodeHealthState>;
  selectedNodeId?: string | null;
  selectedLaneId?: string | null;
  impactedLaneIds?: Set<string>;
  recoveryLaneIds?: Set<string>;
  isAnimating?: boolean;
  onSelectNode?: (node: TwinNode) => void;
  onSelectLane?: (lane: TwinLane) => void;
  heightClass?: string;
}

export function DigitalTwinCanvas({
  nodes,
  lanes,
  nodeStates,
  selectedNodeId,
  selectedLaneId,
  impactedLaneIds,
  recoveryLaneIds,
  isAnimating = true,
  onSelectNode,
  onSelectLane,
  heightClass = "h-[480px]",
}: DigitalTwinCanvasProps) {
  const { rfNodes, rfEdges } = useMemo(() => {
    const tierCounts: Record<string, number> = {};

    const flowNodes: Node[] = nodes.map((n) => {
      const idx = tierCounts[n.node_type] ?? 0;
      tierCounts[n.node_type] = idx + 1;
      const x = TIER_X[n.node_type] ?? 485;
      const y = 24 + idx * 102;

      const state: NodeHealthState = nodeStates[n.node_id] ?? "HEALTHY";
      const st = STATE_STYLES[state];
      const isSelected = selectedNodeId === n.node_id;

      const doi =
        n.current_inventory_units != null &&
        n.daily_demand_units != null &&
        n.daily_demand_units > 0
          ? (n.current_inventory_units / n.daily_demand_units).toFixed(1)
          : null;

      return {
        id: n.node_id,
        position: { x, y },
        data: {
          label: (
            <div className="text-left">
              <div className="flex items-center justify-between gap-2">
                <span
                  className="font-mono text-[9px] font-semibold uppercase tracking-wider"
                  style={{ color: st.tagColor }}
                >
                  {st.tag}
                </span>
                <span className="font-mono text-[9px] text-slate-400">
                  {n.node_id.split("-").slice(-1)[0]}
                </span>
              </div>
              <div className="mt-0.5 truncate text-[11px] font-semibold text-slate-100">
                {n.name}
              </div>
              <div className="mt-0.5 flex items-center justify-between text-[9.5px] text-slate-400">
                <span className="truncate">
                  {n.city}, {n.country}
                </span>
                {doi && (
                  <span className="ml-1 shrink-0 font-mono text-sky-300">
                    {doi}d DOI
                  </span>
                )}
              </div>
            </div>
          ),
        },
        style: {
          width: 196,
          padding: "8px 10px",
          borderRadius: 10,
          background: st.bg,
          border: isSelected ? "1.5px solid #38BDF8" : st.border,
          cursor: "pointer",
        },
      };
    });

    const flowEdges: Edge[] = lanes.map((l) => {
      const isDisruptedLane = l.lane_id === selectedLaneId;
      const isImpacted = isDisruptedLane || Boolean(impactedLaneIds?.has(l.lane_id));
      const isRecovery = Boolean(recoveryLaneIds?.has(l.lane_id));

      let stroke = "rgba(100, 116, 139, 0.45)";
      let strokeWidth = 1.4;
      if (isDisruptedLane) {
        stroke = "#EF4444";
        strokeWidth = 2.6;
      } else if (isRecovery) {
        stroke = "#38BDF8";
        strokeWidth = 2.4;
      } else if (isImpacted) {
        stroke = "#F59E0B";
        strokeWidth = 2.0;
      }

      return {
        id: l.lane_id,
        source: l.origin_node_id,
        target: l.destination_node_id,
        label: `${l.mode} · ${l.transit_time_days}d`,
        animated: isAnimating && (isImpacted || isRecovery),
        labelStyle: {
          fontSize: 9,
          fill: isRecovery ? "#7DD3FC" : isImpacted ? "#FCD34D" : "#94A3B8",
          fontFamily: "monospace",
        },
        labelBgStyle: {
          fill: "#05080D",
          fillOpacity: 0.85,
        },
        style: { stroke, strokeWidth },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
        },
      };
    });

    return { rfNodes: flowNodes, rfEdges: flowEdges };
  }, [
    nodes,
    lanes,
    nodeStates,
    selectedNodeId,
    selectedLaneId,
    impactedLaneIds,
    recoveryLaneIds,
    isAnimating,
  ]);

  return (
    <div
      className={`w-full overflow-hidden rounded-lg border border-slate-800 bg-[#040812] ${heightClass}`}
    >
      <ReactFlow
        nodes={rfNodes}
        edges={rfEdges}
        fitView
        fitViewOptions={{ padding: 0.14 }}
        proOptions={{ hideAttribution: true }}
        onNodeClick={(_, rfNode) => {
          const found = nodes.find((n) => n.node_id === rfNode.id);
          if (found) onSelectNode?.(found);
        }}
        onEdgeClick={(_, rfEdge) => {
          const found = lanes.find((l) => l.lane_id === rfEdge.id);
          if (found) onSelectLane?.(found);
        }}
      >
        <Background color="rgba(56, 189, 248, 0.12)" gap={24} size={1} />
        <Controls
          showInteractive={false}
          className="!border-slate-700 !bg-astra-panel !text-slate-200 [&>button]:!border-slate-700 [&>button]:!bg-astra-panel [&>button]:!text-slate-200 hover:[&>button]:!bg-slate-800"
        />
      </ReactFlow>
    </div>
  );
}
