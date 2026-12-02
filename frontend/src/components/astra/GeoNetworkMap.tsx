"use client";

import React, { useMemo, useState } from "react";
import { TwinLane, TwinNode, WeatherHazardFeature } from "@/lib/api";
import { NodeHealthState } from "./AstraPrimitives";
import { cn } from "@/lib/utils";

interface GeoNetworkMapProps {
  nodes: TwinNode[];
  lanes: TwinLane[];
  hazards?: WeatherHazardFeature[];
  selectedNodeId?: string | null;
  selectedRegion?: string | null;
  nodeStates?: Record<string, NodeHealthState>;
  geofenceCenterNodeId?: string | null;
  geofenceRadiusKm?: number;
  onSelectNode?: (node: TwinNode) => void;
  onSelectHazard?: (hazard: WeatherHazardFeature) => void;
  heightClass?: string;
}

const WIDTH = 960;
const HEIGHT = 420;

function project(lat: number, lon: number): { x: number; y: number } {
  const x = ((lon + 180) / 360) * WIDTH;
  const y = ((90 - lat) / 180) * HEIGHT;
  return { x, y };
}

function stateFill(state?: NodeHealthState): string {
  switch (state) {
    case "CRITICAL":
    case "DISRUPTED":
      return "#EF4444";
    case "AT_RISK":
      return "#F59E0B";
    case "RECOVERING":
      return "#38BDF8";
    case "RECOVERED":
    case "HEALTHY":
    default:
      return "#14B8A6";
  }
}

export function GeoNetworkMap({
  nodes,
  lanes,
  hazards = [],
  selectedNodeId,
  selectedRegion,
  nodeStates = {},
  geofenceCenterNodeId,
  geofenceRadiusKm,
  onSelectNode,
  onSelectHazard,
  heightClass = "h-[340px]",
}: GeoNetworkMapProps) {
  const [hoveredNode, setHoveredNode] = useState<TwinNode | null>(null);
  const [hoveredHazard, setHoveredHazard] = useState<WeatherHazardFeature | null>(null);
  const [showHazards, setShowHazards] = useState(true);
  const [showLanes, setShowLanes] = useState(true);

  const nodeMap = useMemo(() => {
    const map = new Map<string, { node: TwinNode; pt: { x: number; y: number } }>();
    nodes.forEach((n) => {
      map.set(n.node_id, {
        node: n,
        pt: project(n.coordinates.lat, n.coordinates.lon),
      });
    });
    return map;
  }, [nodes]);

  const geofenceCircle = useMemo(() => {
    if (!geofenceCenterNodeId || !geofenceRadiusKm) return null;
    const entry = nodeMap.get(geofenceCenterNodeId);
    if (!entry) return null;
    // Approximate equirectangular pixel radius (111 km per degree)
    const degRadius = geofenceRadiusKm / 111;
    const pxRadius = Math.max(12, Math.min(140, (degRadius / 360) * WIDTH));
    return { ...entry.pt, r: pxRadius };
  }, [geofenceCenterNodeId, geofenceRadiusKm, nodeMap]);

  return (
    <div className="relative flex flex-col">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex flex-wrap items-center gap-3 font-mono text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-astra-teal" />
            Healthy / Recovered
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-amber-400" />
            At Risk
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-rose-500" />
            Disrupted / Critical
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-astra-cyan" />
            Recovering
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowLanes((v) => !v)}
            className={cn(
              "rounded-md border px-2 py-0.5 font-mono text-[10px] transition-colors",
              showLanes
                ? "border-sky-400/40 bg-sky-400/10 text-sky-300"
                : "border-slate-700 bg-slate-900 text-slate-400"
            )}
          >
            LANES ({lanes.length})
          </button>
          <button
            type="button"
            onClick={() => setShowHazards((v) => !v)}
            className={cn(
              "rounded-md border px-2 py-0.5 font-mono text-[10px] transition-colors",
              showHazards
                ? "border-amber-400/40 bg-amber-400/10 text-amber-300"
                : "border-slate-700 bg-slate-900 text-slate-400"
            )}
          >
            HAZARDS ({hazards.length})
          </button>
        </div>
      </div>

      <div
        className={cn(
          "relative w-full overflow-hidden rounded-xl border border-white/[0.08] bg-[#03060E]",
          heightClass
        )}
      >
        <div
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "linear-gradient(to right, #1e293b 1px, transparent 1px), linear-gradient(to bottom, #1e293b 1px, transparent 1px)",
            backgroundSize: "52px 52px",
          }}
        />
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          className="relative h-full w-full select-none"
          role="img"
          aria-label="Global Supply Chain Geospatial Intelligence Map"
        >
          <defs>
            <linearGradient id="astraArcHealthy" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#0284c7" stopOpacity="0.35" />
              <stop offset="50%" stopColor="#38bdf8" stopOpacity="0.9" />
              <stop offset="100%" stopColor="#0284c7" stopOpacity="0.35" />
            </linearGradient>
            <linearGradient id="astraArcDisrupted" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#f43f5e" stopOpacity="0.85" />
              <stop offset="100%" stopColor="#f59e0b" stopOpacity="0.95" />
            </linearGradient>
          </defs>

          {/* Latitude / Longitude Graticule */}
          {[-60, -30, 0, 30, 60].map((lat) => {
            const y = project(lat, 0).y;
            return (
              <line
                key={`lat-${lat}`}
                x1={0}
                y1={y}
                x2={WIDTH}
                y2={y}
                stroke={lat === 0 ? "rgba(56,189,248,0.16)" : "rgba(148,163,184,0.08)"}
                strokeDasharray={lat === 0 ? undefined : "3 5"}
              />
            );
          })}
          {[-120, -60, 0, 60, 120].map((lon) => {
            const x = project(0, lon).x;
            return (
              <line
                key={`lon-${lon}`}
                x1={x}
                y1={0}
                x2={x}
                y2={HEIGHT}
                stroke={lon === 0 ? "rgba(56,189,248,0.16)" : "rgba(148,163,184,0.08)"}
                strokeDasharray={lon === 0 ? undefined : "3 5"}
              />
            );
          })}

          {/* Simplified Continental Silhouettes for spatial orientation */}
          <g fill="#0A1222" stroke="#1B2A47" strokeWidth={1.1}>
            {/* North America */}
            <path d="M95,70 L215,65 L255,115 L235,165 L195,195 L165,175 L125,140 Z" />
            {/* South America */}
            <path d="M225,215 L275,235 L295,290 L260,365 L230,340 L215,265 Z" />
            {/* Europe */}
            <path d="M445,70 L535,62 L555,108 L510,128 L455,115 Z" />
            {/* Africa */}
            <path d="M455,145 L540,145 L575,205 L540,305 L495,295 L460,210 Z" />
            {/* Asia */}
            <path d="M545,65 L770,65 L825,135 L775,195 L665,205 L580,170 L545,120 Z" />
            {/* Australia */}
            <path d="M745,265 L830,265 L845,325 L775,335 L740,300 Z" />
          </g>

          {/* Transport Lanes */}
          {showLanes &&
            lanes.map((lane) => {
              const orig = nodeMap.get(lane.origin_node_id);
              const dest = nodeMap.get(lane.destination_node_id);
              if (!orig || !dest) return null;
              const mx = (orig.pt.x + dest.pt.x) / 2;
              const my = (orig.pt.y + dest.pt.y) / 2 - Math.abs(orig.pt.x - dest.pt.x) * 0.08;
              const origState = nodeStates[orig.node.node_id];
              const destState = nodeStates[dest.node.node_id];
              const isImpacted =
                origState === "DISRUPTED" ||
                origState === "CRITICAL" ||
                destState === "AT_RISK" ||
                destState === "DISRUPTED";
              const isRecovering =
                origState === "RECOVERING" || destState === "RECOVERING";
              const stroke = isImpacted
                ? "url(#astraArcDisrupted)"
                : isRecovering
                  ? "#38BDF8"
                  : "url(#astraArcHealthy)";

              return (
                <path
                  key={lane.lane_id}
                  d={`M ${orig.pt.x} ${orig.pt.y} Q ${mx} ${my} ${dest.pt.x} ${dest.pt.y}`}
                  fill="none"
                  stroke={stroke}
                  strokeWidth={isImpacted ? 1.8 : 1.15}
                  className={isImpacted || isRecovering ? "animate-astra-flow" : undefined}
                />
              );
            })}

          {/* Haversine Geofence Overlay */}
          {geofenceCircle && (
            <circle
              cx={geofenceCircle.x}
              cy={geofenceCircle.y}
              r={geofenceCircle.r}
              fill="rgba(239, 68, 68, 0.10)"
              stroke="rgba(239, 68, 68, 0.65)"
              strokeWidth={1.2}
              strokeDasharray="4 4"
            />
          )}

          {/* Weather & Seismic Hazard Features */}
          {showHazards &&
            hazards.map((hz) => {
              if (hz.geometry.type === "Polygon") {
                const ring = (hz.geometry.coordinates as number[][][])[0] || [];
                const pts = ring
                  .map(([lon, lat]) => {
                    const p = project(lat, lon);
                    return `${p.x},${p.y}`;
                  })
                  .join(" ");
                return (
                  <polygon
                    key={hz.id}
                    points={pts}
                    fill="rgba(245, 158, 11, 0.22)"
                    stroke="#F59E0B"
                    strokeWidth={1.4}
                    className="cursor-pointer transition-opacity hover:opacity-90"
                    onMouseEnter={() => setHoveredHazard(hz)}
                    onMouseLeave={() => setHoveredHazard(null)}
                    onClick={() => onSelectHazard?.(hz)}
                  />
                );
              }
              const [lon, lat] = hz.geometry.coordinates as number[];
              const pt = project(lat, lon);
              return (
                <g
                  key={hz.id}
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredHazard(hz)}
                  onMouseLeave={() => setHoveredHazard(null)}
                  onClick={() => onSelectHazard?.(hz)}
                >
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={16}
                    fill="rgba(239, 68, 68, 0.16)"
                    stroke="#EF4444"
                    strokeDasharray="3 3"
                  />
                  <circle cx={pt.x} cy={pt.y} r={4} fill="#EF4444" />
                </g>
              );
            })}

          {/* Supply Chain Nodes */}
          {nodes.map((node) => {
            const entry = nodeMap.get(node.node_id);
            if (!entry) return null;
            const { pt } = entry;
            const state = nodeStates[node.node_id];
            const fill = stateFill(state);
            const isSelected = selectedNodeId === node.node_id;
            const isRegionMatch =
              !selectedRegion ||
              node.region.toLowerCase().includes(selectedRegion.toLowerCase()) ||
              node.country.toLowerCase().includes(selectedRegion.toLowerCase());

            return (
              <g
                key={node.node_id}
                className="cursor-pointer"
                opacity={isRegionMatch ? 1 : 0.35}
                onMouseEnter={() => setHoveredNode(node)}
                onMouseLeave={() => setHoveredNode(null)}
                onClick={() => onSelectNode?.(node)}
              >
                {isSelected && (
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={11}
                    fill="none"
                    stroke="#38BDF8"
                    strokeWidth={1.5}
                  />
                )}
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={isSelected ? 5.5 : 4.2}
                  fill={fill}
                  stroke="#05080D"
                  strokeWidth={1.2}
                />
                <text
                  x={pt.x + 7}
                  y={pt.y + 3}
                  fontSize="8.5"
                  fontFamily="monospace"
                  fill={isSelected ? "#38BDF8" : "#94A3B8"}
                >
                  {node.node_id.split("-").slice(-1)[0]}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Hover Telemetry Tooltip */}
        {(hoveredNode || hoveredHazard) && (
          <div className="pointer-events-none absolute bottom-3 left-3 max-w-xs rounded-lg border border-sky-400/30 bg-astra-panel/95 px-3 py-2 text-xs shadow-xl backdrop-blur-md">
            {hoveredNode ? (
              <>
                <div className="font-mono text-[10px] text-astra-cyan">
                  {hoveredNode.node_id} · {hoveredNode.node_type.replaceAll("_", " ")}
                </div>
                <div className="font-semibold text-slate-100">{hoveredNode.name}</div>
                <div className="mt-0.5 text-[11px] text-slate-400">
                  {hoveredNode.city}, {hoveredNode.country} · Cap{" "}
                  {hoveredNode.capacity_per_day.toLocaleString()}/d
                </div>
              </>
            ) : hoveredHazard ? (
              <>
                <div className="font-mono text-[10px] text-amber-400">
                  {hoveredHazard.id} · {hoveredHazard.properties.severity}
                </div>
                <div className="font-semibold text-slate-100">
                  {hoveredHazard.properties.event}
                </div>
                <div className="mt-0.5 text-[11px] text-slate-400">
                  {hoveredHazard.properties.headline} (+
                  {hoveredHazard.properties.delay_hours}h)
                </div>
              </>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
