"use client";

import React, { useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  ChevronDown,
  Compass,
  Database,
  Layers,
  Maximize2,
  Minimize2,
  Navigation,
  Plus,
  Minus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { HealthResponse } from "@/lib/api";

interface BklitExecutiveCockpitProps {
  health?: HealthResponse | null;
  onRefresh?: () => void;
}

export function BklitExecutiveCockpit({
  health,
  onRefresh,
}: BklitExecutiveCockpitProps) {
  const [selectedRoute, setSelectedRoute] = useState<string>("US-WEST");
  const [activeStrategy, setActiveStrategy] = useState<string>("BALANCED");
  const [mapZoom, setMapZoom] = useState<number>(1);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);

  // Route breakdown data (matching Image 2)
  const routes = [
    {
      id: "US-WEST",
      name: "US-WEST",
      amount: "$12.4 M",
      pct: 49,
      color: "#2563eb",
      track: "bg-blue-600",
      status: "3 Disrupted Lanes",
    },
    {
      id: "EU-CENTRAL",
      name: "EU-CENTRAL",
      amount: "$8.2 M",
      pct: 32,
      color: "#10b981",
      track: "bg-emerald-500",
      status: "1 Disrupted Lane",
    },
    {
      id: "ASIA-PAC",
      name: "ASIA PAC",
      amount: "$4.9 M",
      pct: 19,
      color: "#f59e0b",
      track: "bg-amber-500",
      status: "Normal Operations",
    },
  ];

  // S-Curve points for 72h MILP trend (matching Image 2)
  const sCurveStrategies = [
    {
      id: "VELOCITY",
      label: "Max Speed",
      color: "#10b981",
      badgeColor: "bg-emerald-50 text-emerald-700 border-emerald-200",
      delayDays: "1.2d",
      costUSD: "$14,200",
      path: "M 30,170 C 80,165 110,60 160,50 C 210,40 260,35 340,35",
    },
    {
      id: "BALANCED",
      label: "Balanced (MILP)",
      color: "#f59e0b",
      badgeColor: "bg-amber-50 text-amber-700 border-amber-200",
      delayDays: "2.8d",
      costUSD: "$8,966",
      path: "M 30,170 C 100,168 140,110 200,95 C 260,80 300,45 340,42",
    },
    {
      id: "DISRUPTION",
      label: "Unmitigated Shock",
      color: "#f43f5e",
      badgeColor: "bg-rose-50 text-rose-700 border-rose-200",
      delayDays: "9.5d",
      costUSD: "$25,500",
      path: "M 30,170 C 120,170 180,155 240,150 C 290,145 320,140 340,138",
    },
  ];

  return (
    <div className="space-y-6">
      {/* ----------------------------------------------------------------- */}
      {/* 1. TOP HEADER & TELEMETRY PILL BAR (Exact Image 2 Style)          */}
      {/* ----------------------------------------------------------------- */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Welcome back!
            </h1>
            <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
              v2.4-PROD
            </span>
          </div>
          <p className="mt-0.5 text-xs font-medium text-slate-400">
            ASTRA Supply Chain Resilience OS · Operational Decision Intelligence
          </p>
        </div>

        {/* Telemetry Pills */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200/80 bg-white px-3.5 py-1.5 shadow-sm">
            <span className="text-xs text-slate-400">Active deliveries</span>
            <span className="font-mono text-xs font-bold text-slate-900">120 req</span>
            <span className="rounded-full bg-blue-50 px-1.5 py-0.2 text-[10px] font-semibold text-blue-600">
              active
            </span>
          </div>

          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200/80 bg-white px-3.5 py-1.5 shadow-sm">
            <span className="text-xs text-slate-400">Disrupted lanes</span>
            <span className="font-mono text-xs font-bold text-rose-600">5 req</span>
            <span className="rounded-full bg-rose-50 px-1.5 py-0.2 text-[10px] font-semibold text-rose-600">
              critical
            </span>
          </div>

          <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200/80 bg-emerald-50/80 px-3.5 py-1.5 shadow-sm">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500"></span>
            </span>
            <span className="font-mono text-xs font-bold tracking-tight text-emerald-700">
              112 ON TIME
            </span>
          </div>

          {onRefresh && (
            <button
              onClick={onRefresh}
              title="Refresh Telemetry"
              className="flex h-8 w-8 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-500 shadow-sm transition hover:bg-slate-50 hover:text-slate-900"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* ----------------------------------------------------------------- */}
      {/* 2. BENTO GRID 2x2 (Exact Reference Cockpit matching Image 2)      */}
      {/* ----------------------------------------------------------------- */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* =============================================================== */}
        {/* CARD 1: Summary by Route (Radial Arch Gauge + Breakdown Bars)   */}
        {/* =============================================================== */}
        <div className="rounded-[24px] border border-slate-200/80 bg-white p-6 shadow-[0_4px_24px_rgba(15,23,42,0.04)] transition hover:shadow-[0_8px_32px_rgba(15,23,42,0.07)]">
          <div className="flex items-center justify-between pb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900">Summary by Route</h2>
              <p className="text-xs text-slate-400">
                Active Fleet Value at Risk · Delivery Exposure
              </p>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1 font-mono text-[11px] font-semibold text-white shadow-sm">
              <span className="h-1.5 w-1.5 rounded-full bg-rose-400"></span>
              120 req / active
            </div>
          </div>

          <div className="grid grid-cols-1 items-center gap-4 sm:grid-cols-12 pt-2">
            {/* Left: Pure SVG Upright Half-Donut Arch Gauge */}
            <div className="relative flex flex-col items-center justify-center sm:col-span-6">
              <svg viewBox="0 0 200 125" className="w-56 overflow-visible">
                <defs>
                  {/* Multi-tier resilience gradient matching Image 2 */}
                  <linearGradient id="bklitArchGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#10b981" />
                    <stop offset="45%" stopColor="#f59e0b" />
                    <stop offset="100%" stopColor="#f43f5e" />
                  </linearGradient>
                </defs>

                {/* Background track arc (180 deg sweep over the top) */}
                <path
                  d="M 24 110 A 76 76 0 0 1 176 110"
                  fill="none"
                  stroke="#f1f5f9"
                  strokeWidth="15"
                  strokeLinecap="round"
                />

                {/* Active Colored Arc (85% fill) */}
                <path
                  d="M 24 110 A 76 76 0 0 1 176 110"
                  fill="none"
                  stroke="url(#bklitArchGrad)"
                  strokeWidth="15"
                  strokeLinecap="round"
                  strokeDasharray="238.76"
                  strokeDashoffset="35.8"
                  className="transition-all duration-700 ease-out"
                />

                {/* Center text inside the arch */}
                <text
                  x="100"
                  y="88"
                  textAnchor="middle"
                  className="fill-slate-900 font-sans text-2xl font-extrabold tracking-tight"
                >
                  $25.5 M
                </text>
                <text
                  x="100"
                  y="105"
                  textAnchor="middle"
                  className="fill-slate-400 font-mono text-[9px] font-bold uppercase tracking-widest"
                >
                  VALUE AT RISK
                </text>
              </svg>

              <div className="mt-1 flex items-center gap-3 text-[11px] text-slate-400">
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-emerald-500"></span> Low
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-amber-500"></span> Medium
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-rose-500"></span> High
                </span>
              </div>
            </div>

            {/* Right: Horizontal Route Breakdown Bars */}
            <div className="space-y-4 sm:col-span-6">
              {routes.map((r) => (
                <div
                  key={r.id}
                  onClick={() => setSelectedRoute(r.id)}
                  className={`cursor-pointer rounded-xl p-2.5 transition ${
                    selectedRoute === r.id
                      ? "bg-slate-50 ring-1 ring-slate-200"
                      : "hover:bg-slate-50/60"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-2 font-semibold text-slate-800">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: r.color }}
                      ></span>
                      {r.name}
                    </span>
                    <span className="font-mono font-bold text-slate-900">
                      {r.amount}{" "}
                      <span className="font-normal text-slate-400">({r.pct}%)</span>
                    </span>
                  </div>
                  {/* Progress bar track */}
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${r.track}`}
                      style={{ width: `${r.pct * 1.5}%` }}
                    ></div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* =============================================================== */}
        {/* CARD 2: Map Preview (Multi-Modal Trajectories & Tooltip)         */}
        {/* =============================================================== */}
        <div className="relative overflow-hidden rounded-[24px] border border-slate-200/80 bg-white p-6 shadow-[0_4px_24px_rgba(15,23,42,0.04)] transition hover:shadow-[0_8px_32px_rgba(15,23,42,0.07)]">
          <div className="flex items-center justify-between pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">Map Preview</h2>
              <p className="text-xs text-slate-400">
                Geodesic Trajectory Arcs · Gateway Status
              </p>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1 font-mono text-[11px] font-semibold text-white shadow-sm">
              <span className="h-1.5 w-1.5 rounded-full bg-blue-400"></span>
              14 Multimodal Lanes
            </div>
          </div>

          {/* Interactive Trajectory SVG Canvas */}
          <div className="relative mt-2 h-56 w-full overflow-hidden rounded-2xl bg-gradient-to-b from-slate-50 to-blue-50/20 border border-slate-100">
            {/* World Landmass / Heat Aura SVG */}
            <svg
              viewBox="0 0 500 240"
              className="h-full w-full object-cover"
              style={{ transform: `scale(${mapZoom})`, transition: "transform 0.3s ease" }}
            >
              {/* Territory Heat Aura (matching Image 2 & 3) */}
              <defs>
                <radialGradient id="heatGlow" cx="42%" cy="48%" r="35%">
                  <stop offset="0%" stopColor="#f43f5e" stopOpacity="0.45" />
                  <stop offset="50%" stopColor="#f59e0b" stopOpacity="0.30" />
                  <stop offset="80%" stopColor="#10b981" stopOpacity="0.15" />
                  <stop offset="100%" stopColor="#10b981" stopOpacity="0.0" />
                </radialGradient>
              </defs>

              {/* Ambient Glow */}
              <circle cx="210" cy="115" r="95" fill="url(#heatGlow)" />

              {/* Coastline / Regional Silhouette */}
              <path
                d="M 60,60 Q 110,40 180,50 T 280,70 T 360,50 T 440,75 L 430,160 Q 350,190 260,180 T 140,165 T 70,140 Z"
                fill="#f8fafc"
                stroke="#e2e8f0"
                strokeWidth="1.2"
              />

              {/* Trajectory Arcs (Curved Bezier Lines) */}
              {/* Lane 1: Los Angeles to Chicago */}
              <path
                d="M 110,120 Q 160,85 210,105"
                fill="none"
                stroke="#f43f5e"
                strokeWidth="2.5"
                strokeDasharray="4 2"
                className="animate-pulse"
              />
              {/* Lane 2: LAX to Rotterdam */}
              <path
                d="M 110,120 Q 230,25 350,75"
                fill="none"
                stroke="#f59e0b"
                strokeWidth="2"
              />
              {/* Lane 3: Singapore to Rotterdam */}
              <path
                d="M 370,145 Q 360,110 350,75"
                fill="none"
                stroke="#2563eb"
                strokeWidth="1.8"
              />
              {/* Lane 4: Savannah to DC */}
              <path
                d="M 190,135 Q 200,120 210,105"
                fill="none"
                stroke="#10b981"
                strokeWidth="2"
              />

              {/* Port & DC Nodes */}
              {/* Node 1: PORT-US-LAX (Disrupted) */}
              <g
                className="cursor-pointer"
                onMouseEnter={() => setHoveredNode("PORT-US-LAX")}
                onMouseLeave={() => setHoveredNode(null)}
              >
                <circle cx="110" cy="120" r="7" fill="#f43f5e" />
                <circle cx="110" cy="120" r="13" fill="#f43f5e" opacity="0.25" className="animate-ping" />
                <text x="110" y="140" textAnchor="middle" className="fill-slate-800 font-mono text-[9px] font-bold">
                  LAX Port
                </text>
              </g>

              {/* Node 2: DC-US-CHI */}
              <g
                className="cursor-pointer"
                onMouseEnter={() => setHoveredNode("DC-US-CHI")}
                onMouseLeave={() => setHoveredNode(null)}
              >
                <circle cx="210" cy="105" r="5" fill="#2563eb" />
                <text x="210" y="94" textAnchor="middle" className="fill-slate-700 font-mono text-[9px]">
                  Chicago DC
                </text>
              </g>

              {/* Node 3: PORT-NL-RTM */}
              <g
                className="cursor-pointer"
                onMouseEnter={() => setHoveredNode("PORT-NL-RTM")}
                onMouseLeave={() => setHoveredNode(null)}
              >
                <circle cx="350" cy="75" r="5" fill="#10b981" />
                <text x="350" y="65" textAnchor="middle" className="fill-slate-700 font-mono text-[9px]">
                  Rotterdam
                </text>
              </g>

              {/* Node 4: PORT-SG-SIN */}
              <g
                className="cursor-pointer"
                onMouseEnter={() => setHoveredNode("PORT-SG-SIN")}
                onMouseLeave={() => setHoveredNode(null)}
              >
                <circle cx="370" cy="145" r="5" fill="#2563eb" />
                <text x="370" y="162" textAnchor="middle" className="fill-slate-700 font-mono text-[9px]">
                  Singapore
                </text>
              </g>
            </svg>

            {/* Dark Floating Tooltip Chip (Exact match to Image 2 & 3) */}
            <div className="absolute left-4 top-4 rounded-xl bg-slate-900/95 px-3 py-2 text-white shadow-lg backdrop-blur-md">
              <div className="text-[10px] font-semibold text-rose-400">
                ● CRITICAL DISRUPTION
              </div>
              <div className="font-mono text-xs font-bold">PORT-US-LAX (Los Angeles)</div>
              <div className="text-[10px] text-slate-300">
                Delay: <b className="text-white">+4.0d</b> · Value at Risk: <b className="text-white">$12.4M</b>
              </div>
            </div>

            {/* Floating Zoom Controls */}
            <div className="absolute right-3 top-3 flex flex-col gap-1 rounded-lg border border-slate-200/80 bg-white/90 p-1 shadow-sm backdrop-blur-sm">
              <button
                onClick={() => setMapZoom((z) => Math.min(1.8, z + 0.2))}
                className="flex h-6 w-6 items-center justify-center rounded text-slate-700 hover:bg-slate-100"
              >
                <Plus className="h-3 w-3" />
              </button>
              <button
                onClick={() => setMapZoom((z) => Math.max(0.8, z - 0.2))}
                className="flex h-6 w-6 items-center justify-center rounded text-slate-700 hover:bg-slate-100"
              >
                <Minus className="h-3 w-3" />
              </button>
            </div>

            {/* Bottom-right Risk Threshold Legend */}
            <div className="absolute bottom-3 right-3 flex items-center gap-2.5 rounded-lg border border-slate-200/80 bg-white/95 px-2.5 py-1 text-[10px] font-medium text-slate-700 shadow-sm backdrop-blur-sm">
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-rose-500"></span> &gt;$50M
              </span>
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-amber-500"></span> &gt;$20M
              </span>
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-emerald-500"></span> &lt;$10M
              </span>
            </div>
          </div>
        </div>

        {/* =============================================================== */}
        {/* CARD 3: Cascading Disruption Flow / Deficit (Fluid Wave)        */}
        {/* =============================================================== */}
        <div className="rounded-[24px] border border-slate-200/80 bg-white p-6 shadow-[0_4px_24px_rgba(15,23,42,0.04)] transition hover:shadow-[0_8px_32px_rgba(15,23,42,0.07)]">
          <div className="flex items-center justify-between pb-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">Deficit &amp; Cascading Flow</h2>
              <p className="text-xs text-slate-400">
                Multi-Echelon Shock Wave: Origin ➔ Port ➔ DC ➔ Retail Market
              </p>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1 font-mono text-[11px] font-semibold text-white shadow-sm">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-400"></span>
              4 Cascade Tiers
            </div>
          </div>

          {/* Top Mini Stats Row (Matching Image 2) */}
          <div className="flex items-center gap-6 border-b border-slate-100 py-3 text-xs">
            <div>
              <span className="text-slate-400">Expected Recovery</span>
              <div className="font-mono text-sm font-bold text-slate-900">27.5 K</div>
            </div>
            <div>
              <span className="text-slate-400">Propagation</span>
              <div className="font-mono text-sm font-bold text-amber-600">67%</div>
            </div>
            <div>
              <span className="text-slate-400">DOI Zero</span>
              <div className="font-mono text-sm font-bold text-rose-600">24%</div>
            </div>
          </div>

          {/* Organic Fluid Streamgraph SVG */}
          <div className="relative mt-3 h-44 w-full">
            <svg viewBox="0 0 400 130" className="h-full w-full overflow-visible">
              <defs>
                <linearGradient id="streamGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#10b981" stopOpacity="0.6" />
                  <stop offset="35%" stopColor="#f59e0b" stopOpacity="0.75" />
                  <stop offset="70%" stopColor="#f43f5e" stopOpacity="0.8" />
                  <stop offset="100%" stopColor="#f43f5e" stopOpacity="0.3" />
                </linearGradient>
              </defs>

              {/* Symmetrical River Stream Wave */}
              <path
                d="M 20,65 C 70,62 100,20 160,20 C 220,20 260,35 320,45 C 360,52 380,60 390,65 C 380,70 360,78 320,85 C 260,95 220,110 160,110 C 100,110 70,68 20,65 Z"
                fill="url(#streamGrad)"
              />

              {/* Center Flow Line */}
              <path
                d="M 20,65 L 390,65"
                stroke="#0f172a"
                strokeWidth="1.2"
                strokeDasharray="3 3"
                opacity="0.3"
              />

              {/* Vertical Milestone Gridlines */}
              {/* 0% Origin */}
              <line x1="40" y1="15" x2="40" y2="115" stroke="#cbd5e1" strokeDasharray="2 2" strokeWidth="1" />
              <text x="40" y="125" textAnchor="middle" className="fill-slate-600 font-mono text-[9px] font-bold">
                0%
              </text>

              {/* 25% Port Gateway */}
              <line x1="140" y1="15" x2="140" y2="115" stroke="#cbd5e1" strokeDasharray="2 2" strokeWidth="1" />
              <text x="140" y="125" textAnchor="middle" className="fill-slate-600 font-mono text-[9px] font-bold">
                25%
              </text>

              {/* 50% Regional DC */}
              <line x1="240" y1="15" x2="240" y2="115" stroke="#cbd5e1" strokeDasharray="2 2" strokeWidth="1" />
              <text x="240" y="125" textAnchor="middle" className="fill-slate-600 font-mono text-[9px] font-bold">
                50%
              </text>

              {/* 75% Retail Customer */}
              <line x1="340" y1="15" x2="340" y2="115" stroke="#cbd5e1" strokeDasharray="2 2" strokeWidth="1" />
              <text x="340" y="125" textAnchor="middle" className="fill-slate-600 font-mono text-[9px] font-bold">
                75%
              </text>
            </svg>
          </div>
        </div>

        {/* =============================================================== */}
        {/* CARD 4: Inter-Temporal Trend & MILP Recovery (S-Curves)         */}
        {/* =============================================================== */}
        <div className="rounded-[24px] border border-slate-200/80 bg-white p-6 shadow-[0_4px_24px_rgba(15,23,42,0.04)] transition hover:shadow-[0_8px_32px_rgba(15,23,42,0.07)]">
          <div className="flex items-center justify-between pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">Inter-Temporal Trend</h2>
              <p className="text-xs text-slate-400">
                HiGHS MILP Pareto Frontier · Days to Residual Zero-Delay
              </p>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1 font-mono text-[11px] font-semibold text-white shadow-sm">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
              4 Pareto Strategies
            </div>
          </div>

          {/* Strategy Pills (Matching Image 2 interactive filters) */}
          <div className="flex flex-wrap items-center gap-2 pb-2 pt-1">
            {sCurveStrategies.map((s) => (
              <button
                key={s.id}
                onClick={() => setActiveStrategy(s.id)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
                  activeStrategy === s.id
                    ? `${s.badgeColor} ring-1 ring-inset`
                    : "bg-slate-50 text-slate-600 hover:bg-slate-100"
                }`}
              >
                <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: s.color }}></span>
                {s.label}
              </button>
            ))}
          </div>

          {/* S-Curve Multi-Trajectory SVG */}
          <div className="relative mt-2 h-44 w-full">
            <svg viewBox="0 0 380 200" className="h-full w-full overflow-visible">
              {/* Gridlines */}
              <line x1="30" y1="170" x2="360" y2="170" stroke="#f1f5f9" strokeWidth="1" />
              <line x1="30" y1="110" x2="360" y2="110" stroke="#f1f5f9" strokeWidth="1" />
              <line x1="30" y1="50" x2="360" y2="50" stroke="#f1f5f9" strokeWidth="1" />

              {/* Time axis labels */}
              <text x="30" y="190" className="fill-slate-400 font-mono text-[9px]">0h</text>
              <text x="110" y="190" className="fill-slate-400 font-mono text-[9px]">24h</text>
              <text x="190" y="190" className="fill-slate-400 font-mono text-[9px]">48h</text>
              <text x="270" y="190" className="fill-slate-400 font-mono text-[9px]">72h</text>
              <text x="350" y="190" className="fill-slate-400 font-mono text-[9px]">96h</text>

              {/* S-Curves */}
              {sCurveStrategies.map((s) => (
                <path
                  key={s.id}
                  d={s.path}
                  fill="none"
                  stroke={s.color}
                  strokeWidth={activeStrategy === s.id ? "3.5" : "1.8"}
                  strokeOpacity={activeStrategy === s.id ? "1" : "0.5"}
                  className="transition-all duration-300"
                />
              ))}

              {/* Crosshair line at 72 hours */}
              <line
                x1="270"
                y1="30"
                x2="270"
                y2="170"
                stroke="#0f172a"
                strokeWidth="1.5"
                strokeDasharray="3 3"
              />

              {/* Floating Dark Pill Badge [ 72 hrs / Zero-Delay ] (Exact Image 2 match) */}
              <g transform="translate(240, 68)">
                <rect
                  x="0"
                  y="0"
                  width="85"
                  height="22"
                  rx="11"
                  fill="#0f172a"
                  className="shadow-md"
                />
                <circle cx="10" cy="11" r="3" fill="#10b981" />
                <text
                  x="48"
                  y="14"
                  textAnchor="middle"
                  className="fill-white font-mono text-[9px] font-bold"
                >
                  72h · Solved
                </text>
              </g>
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
}
