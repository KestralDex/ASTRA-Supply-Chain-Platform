"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { api, AuthUser } from "@/lib/api";
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  GitBranch,
  Globe,
  Layers,
  Lock,
  Radio,
  ShieldCheck,
  Zap,
} from "lucide-react";

interface TelemetryNode {
  id: string;
  name: string;
  short: string;
  tier: "Tier 0" | "Tier 1" | "Tier 2" | "Tier 3";
  x: number;
  y: number;
  inventoryUnits: number;
  dailyDemand: number;
  doiDays: number;
}

const GLOBAL_NODES: TelemetryNode[] = [
  { id: "PORT-US-LAX", name: "Port of Los Angeles", short: "LAX", tier: "Tier 1", x: 17.5, y: 39.5, inventoryUnits: 34500, dailyDemand: 4200, doiDays: 8.2 },
  { id: "DC-US-WEST", name: "Inland Empire DC", short: "ONT", tier: "Tier 2", x: 20.5, y: 41.0, inventoryUnits: 12400, dailyDemand: 2100, doiDays: 5.9 },
  { id: "DC-US-CENTRAL", name: "Chicago Rail Hub", short: "CHI", tier: "Tier 2", x: 26.0, y: 35.0, inventoryUnits: 16800, dailyDemand: 2900, doiDays: 5.8 },
  { id: "PORT-US-SAV", name: "Port of Savannah", short: "SAV", tier: "Tier 1", x: 28.5, y: 42.5, inventoryUnits: 19200, dailyDemand: 2400, doiDays: 8.0 },
  { id: "MKT-US-CA", name: "California Retail", short: "CA-MKT", tier: "Tier 3", x: 16.5, y: 43.0, inventoryUnits: 4200, dailyDemand: 1800, doiDays: 2.3 },
  { id: "PORT-EMEA-RTM", name: "Port of Rotterdam", short: "RTM", tier: "Tier 1", x: 49.5, y: 28.5, inventoryUnits: 31000, dailyDemand: 3800, doiDays: 8.2 },
  { id: "DC-EU-HAM", name: "Hamburg Central DC", short: "HAM", tier: "Tier 2", x: 52.5, y: 27.0, inventoryUnits: 14100, dailyDemand: 2200, doiDays: 6.4 },
  { id: "MKT-EU-DACH", name: "Central Europe", short: "DACH", tier: "Tier 3", x: 52.0, y: 32.5, inventoryUnits: 6800, dailyDemand: 2700, doiDays: 2.5 },
  { id: "PORT-EMEA-DXB", name: "Dubai Jebel Ali", short: "DXB", tier: "Tier 1", x: 63.0, y: 45.0, inventoryUnits: 18500, dailyDemand: 1900, doiDays: 9.7 },
  { id: "PORT-APAC-SIN", name: "Port of Singapore", short: "SIN", tier: "Tier 1", x: 76.5, y: 58.0, inventoryUnits: 22000, dailyDemand: 2600, doiDays: 8.5 },
  { id: "SUP-APAC-01", name: "Shenzhen Fab", short: "SZX", tier: "Tier 0", x: 80.0, y: 46.5, inventoryUnits: 14500, dailyDemand: 1200, doiDays: 12.1 },
  { id: "PORT-APAC-SHA", name: "Port of Shanghai", short: "SHA", tier: "Tier 1", x: 83.0, y: 41.0, inventoryUnits: 28000, dailyDemand: 3400, doiDays: 8.2 },
];

const CORRIDORS = [
  { id: "c1", source: "SUP-APAC-01", target: "PORT-APAC-SHA" },
  { id: "c2", source: "PORT-APAC-SHA", target: "PORT-US-LAX" },
  { id: "c3", source: "PORT-APAC-SHA", target: "PORT-APAC-SIN" },
  { id: "c4", source: "PORT-APAC-SIN", target: "PORT-EMEA-DXB" },
  { id: "c5", source: "PORT-EMEA-DXB", target: "PORT-EMEA-RTM" },
  { id: "c6", source: "PORT-US-LAX", target: "DC-US-WEST" },
  { id: "c7", source: "DC-US-WEST", target: "MKT-US-CA" },
  { id: "c8", source: "PORT-US-LAX", target: "DC-US-CENTRAL" },
  { id: "c9", source: "PORT-EMEA-RTM", target: "DC-EU-HAM" },
  { id: "c10", source: "DC-EU-HAM", target: "MKT-EU-DACH" },
  { id: "c11", source: "PORT-EMEA-RTM", target: "PORT-US-SAV" },
  { id: "c12", source: "PORT-US-SAV", target: "DC-US-CENTRAL" },
];

interface Scenario {
  id: string;
  label: string;
  epicenterId: string;
  delayHours: number;
  exposureMillions: string;
  affectedOrders: number;
  minDoi: string;
  profile: string;
  recommendation: string;
  impactedIds: string[];
}

const SCENARIOS: Scenario[] = [
  {
    id: "lax",
    label: "LA Port Gridlock (+96h)",
    epicenterId: "PORT-US-LAX",
    delayHours: 96,
    exposureMillions: "$25.5M",
    affectedOrders: 120,
    minDoi: "2.3d",
    profile: "BALANCED",
    recommendation: "Shift 48 FEU via Savannah gateway + intermodal rail to Inland Empire.",
    impactedIds: ["PORT-US-LAX", "DC-US-WEST", "DC-US-CENTRAL", "MKT-US-CA"],
  },
  {
    id: "sha",
    label: "Shanghai Typhoon (+120h)",
    epicenterId: "PORT-APAC-SHA",
    delayHours: 120,
    exposureMillions: "$41.8M",
    affectedOrders: 310,
    minDoi: "1.8d",
    profile: "SPEED-FIRST",
    recommendation: "Charter priority air bridge from Shenzhen to West Coast DC.",
    impactedIds: ["SUP-APAC-01", "PORT-APAC-SHA", "PORT-US-LAX", "PORT-APAC-SIN"],
  },
  {
    id: "suez",
    label: "Red Sea Detour (+168h)",
    epicenterId: "PORT-EMEA-DXB",
    delayHours: 168,
    exposureMillions: "$34.2M",
    affectedOrders: 185,
    minDoi: "2.0d",
    profile: "GREEN",
    recommendation: "Cape of Good Hope maritime reroute with Rotterdam rail handoff.",
    impactedIds: ["PORT-APAC-SIN", "PORT-EMEA-DXB", "PORT-EMEA-RTM", "DC-EU-HAM", "MKT-EU-DACH"],
  },
  {
    id: "nominal",
    label: "Nominal Telemetry",
    epicenterId: "",
    delayHours: 0,
    exposureMillions: "$0.0M",
    affectedOrders: 0,
    minDoi: "8.2d",
    profile: "COST-FIRST",
    recommendation: "All 12 multimodal corridors operating within SLA tolerance.",
    impactedIds: [],
  },
];

export default function LandingPage() {
  const [scenario, setScenario] = useState<Scenario>(SCENARIOS[0]);
  const [hoveredNode, setHoveredNode] = useState<TelemetryNode | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    let active = true;
    api
      .session()
      .then((res) => {
        if (active) setAuthUser(res.authenticated ? res.user : null);
      })
      .catch(() => {
        if (active) setAuthUser(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const epicenter = useMemo(
    () => GLOBAL_NODES.find((n) => n.id === scenario.epicenterId) ?? null,
    [scenario]
  );

  return (
    <div
      className="relative min-h-screen w-full bg-[#02050A] text-slate-100 selection:bg-sky-500/30 selection:text-sky-200 overflow-x-hidden"
      style={{
        fontFamily:
          'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
      }}
    >
      {/* Scoped CSS Keyframes */}
      <style jsx>{`
        @keyframes fadeUp {
          from {
            opacity: 0;
            transform: translateY(12px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }
        @keyframes dashFlow {
          to {
            stroke-dashoffset: -28;
          }
        }
        @keyframes ripplePulse {
          0% {
            r: 8;
            opacity: 0.85;
          }
          100% {
            r: 44;
            opacity: 0;
          }
        }
        .animate-fade-up {
          animation: fadeUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) both;
        }
        .animate-fade-up-delay {
          animation: fadeUp 0.75s cubic-bezier(0.16, 1, 0.3, 1) 0.1s both;
        }
        .animate-dash-flow {
          stroke-dasharray: 5 5;
          animation: dashFlow 1.6s linear infinite;
        }
        .animate-ripple-1 {
          animation: ripplePulse 2.4s cubic-bezier(0.16, 1, 0.3, 1) infinite;
        }
        .animate-ripple-2 {
          animation: ripplePulse 2.4s cubic-bezier(0.16, 1, 0.3, 1) 0.9s infinite;
        }
      `}</style>

      {/* Atmospheric Grained Light-Beam Background (Full-Bleed Top Hero) */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[860px] overflow-hidden">
        <div
          className="absolute inset-0 bg-cover bg-center bg-no-repeat opacity-75"
          style={{ backgroundImage: "url('/images/astra-hero-bg.jpg')" }}
        />
        {/* Smooth gradient fade into solid #02050A canvas */}
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(180deg, rgba(2,5,10,0.45) 0%, rgba(2,5,10,0.35) 45%, rgba(2,5,10,0.92) 85%, #02050A 100%)",
          }}
        />
      </div>

      {/* 1. Full-Width Sticky Header matching Reference Image ("A S T R A | CELESTIAL NAVIGATION...") */}
      <header className="sticky top-0 z-40 w-full border-b border-white/[0.08] bg-[#02050A]/70 backdrop-blur-xl">
        <div className="mx-auto flex w-full max-w-[1600px] items-center justify-between px-6 py-4 sm:px-10 lg:px-16">
          <Link href="/" className="flex items-center gap-4 group">
            <span className="text-lg sm:text-xl font-medium tracking-[0.38em] text-white transition-opacity group-hover:opacity-85">
              ASTRA
            </span>
            <span className="hidden sm:block h-6 w-px bg-white/20" />
            <div className="hidden sm:flex flex-col text-[10px] font-mono uppercase tracking-[0.16em] text-slate-300/80 leading-tight">
              <span>Celestial Navigation</span>
              <span>For Global Supply Chains</span>
            </div>
          </Link>

          {/* Auth-Gated Entry (Sign In / Sign Up or Enter Cockpit when signed in) */}
          <div className="flex items-center gap-3">
            {authUser ? (
              <>
                <div className="hidden md:flex items-center gap-2 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1.5 text-[11px] font-medium text-emerald-300">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  <span>{authUser.full_name}</span>
                </div>
                <Link
                  href="/command-center"
                  className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-xs font-semibold text-slate-950 transition-all hover:bg-sky-100 active:scale-[0.98]"
                >
                  <span>Open Cockpit</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            ) : (
              <>
                <Link
                  href="/login"
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.04] px-4 py-2 text-xs font-medium text-slate-200 transition-colors hover:bg-white/[0.1] hover:text-white"
                >
                  <Lock className="h-3.5 w-3.5 text-sky-400" />
                  <span>Sign In</span>
                </Link>
                <Link
                  href="/signup"
                  className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-xs font-semibold text-slate-950 transition-all hover:bg-sky-100 active:scale-[0.98]"
                >
                  <span>Sign Up</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Main Content Container: Full-Width Architectural Spacing */}
      <main className="relative z-10 mx-auto w-full max-w-[1600px] px-6 sm:px-10 lg:px-16 pb-20 space-y-24">
        {/* 2. Hero Section over Grained Light-Beam Backdrop */}
        <section className="animate-fade-up pt-14 sm:pt-20 lg:pt-24">
          <div className="grid grid-cols-1 gap-12 lg:grid-cols-12 lg:items-end">
            <div className="lg:col-span-8 space-y-7">
              <h1 className="text-4xl font-medium tracking-[-0.03em] text-white sm:text-6xl lg:text-[68px] leading-[1.05]">
                Predict delivery shocks and simulate cascades before they strike.
              </h1>

              <p className="max-w-2xl text-base font-normal text-slate-300/90 leading-relaxed sm:text-xl">
                ASTRA unifies pre-dispatch machine learning, an interactive multimodal Digital Twin,
                and HiGHS MILP recovery optimization in one human-governed workspace—secured
                for authenticated operators and analysts.
              </p>

              {/* Commanding Primary CTA (Tip #20) */}
              <div className="flex flex-wrap items-center gap-4 pt-2">
                {authUser ? (
                  <>
                    <Link
                      href="/command-center"
                      className="group inline-flex items-center gap-3 rounded-xl bg-white px-9 py-4.5 text-base font-semibold text-slate-950 shadow-[0_0_40px_-10px_rgba(255,255,255,0.35)] transition-all duration-200 hover:bg-sky-50 hover:scale-[1.02] active:scale-[0.98]"
                    >
                      <span>Launch Command Center</span>
                      <ArrowRight className="h-5 w-5 transition-transform duration-200 group-hover:translate-x-1" />
                    </Link>

                    <Link
                      href="/simulator"
                      className="inline-flex items-center gap-2.5 rounded-xl border border-white/15 bg-white/[0.06] px-8 py-4.5 text-base font-medium text-white backdrop-blur-md transition-all duration-200 hover:border-white/30 hover:bg-white/[0.1] active:scale-[0.98]"
                    >
                      <GitBranch className="h-5 w-5 text-sky-400" />
                      <span>Open Scenario Lab</span>
                    </Link>
                  </>
                ) : (
                  <>
                    <Link
                      href="/login?next=/command-center"
                      className="group inline-flex items-center gap-3 rounded-xl bg-white px-9 py-4.5 text-base font-semibold text-slate-950 shadow-[0_0_40px_-10px_rgba(255,255,255,0.35)] transition-all duration-200 hover:bg-sky-50 hover:scale-[1.02] active:scale-[0.98]"
                    >
                      <Lock className="h-4 w-4 text-slate-700" />
                      <span>Sign in to Workspace</span>
                      <ArrowRight className="h-5 w-5 transition-transform duration-200 group-hover:translate-x-1" />
                    </Link>

                    <Link
                      href="/signup"
                      className="inline-flex items-center gap-2.5 rounded-xl border border-white/15 bg-white/[0.06] px-8 py-4.5 text-base font-medium text-white backdrop-blur-md transition-all duration-200 hover:border-white/30 hover:bg-white/[0.1] active:scale-[0.98]"
                    >
                      <span>Create Operator Account</span>
                    </Link>
                  </>
                )}
              </div>
            </div>

            {/* Right-Aligned Live System Telemetry Summary (Tip #17) */}
            <div className="lg:col-span-4 flex flex-col gap-3 rounded-2xl border border-white/[0.08] bg-[#040812]/70 p-6 backdrop-blur-xl">
              <div className="flex items-center justify-between border-b border-white/[0.07] pb-3 text-xs font-mono text-slate-400">
                <span>SYSTEM TELEMETRY</span>
                <span className="text-emerald-400">READY</span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-slate-400">DataCo Orders</span>
                <span className="font-mono text-lg font-semibold text-white tabular-nums">180,519</span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-slate-400">M3 Holdout ROC-AUC</span>
                <span className="font-mono text-lg font-semibold text-sky-300 tabular-nums">0.741</span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-slate-400">HiGHS Solver Speed</span>
                <span className="font-mono text-lg font-semibold text-emerald-300 tabular-nums">&lt; 3.5 ms</span>
              </div>
            </div>
          </div>
        </section>

        {/* 3. Full-Width Interactive Celestial Digital Twin Stage */}
        <section className="animate-fade-up-delay rounded-2xl border border-white/[0.09] bg-[#040812]/85 shadow-[0_30px_90px_-20px_rgba(0,0,0,0.8)] backdrop-blur-xl overflow-hidden">
          {/* Top Bar */}
          <div className="flex flex-col gap-4 border-b border-white/[0.07] bg-[#070C18]/90 px-6 py-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-center gap-3 font-mono text-xs text-sky-400">
              <Radio className="h-4 w-4 animate-pulse" />
              <span>DIGITAL TWIN TELEMETRY &middot; 12-NODE MULTIMODAL GRAPH</span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-white/[0.08] bg-black/40 p-1">
              {SCENARIOS.map((s) => {
                const active = scenario.id === s.id;
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setScenario(s)}
                    className={`rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ${
                      active
                        ? "bg-sky-400 text-slate-950 font-semibold shadow-sm"
                        : "text-slate-400 hover:text-white hover:bg-white/[0.06]"
                    }`}
                  >
                    {s.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Map + Readout */}
          <div className="grid grid-cols-1 lg:grid-cols-12">
            {/* Map Canvas */}
            <div className="relative h-[430px] sm:h-[490px] lg:col-span-9 bg-[#03060E] overflow-hidden border-b lg:border-b-0 lg:border-r border-white/[0.07]">
              <div
                className="pointer-events-none absolute inset-0 opacity-20"
                style={{
                  backgroundImage:
                    "linear-gradient(to right, #1e293b 1px, transparent 1px), linear-gradient(to bottom, #1e293b 1px, transparent 1px)",
                  backgroundSize: "52px 52px",
                }}
              />

              <svg
                viewBox="0 0 1000 500"
                preserveAspectRatio="none"
                className="absolute inset-0 h-full w-full"
              >
                <defs>
                  <linearGradient id="arcHealthy" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#0284c7" stopOpacity="0.4" />
                    <stop offset="50%" stopColor="#38bdf8" stopOpacity="0.95" />
                    <stop offset="100%" stopColor="#0284c7" stopOpacity="0.4" />
                  </linearGradient>
                  <linearGradient id="arcDisrupted" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#f43f5e" stopOpacity="0.85" />
                    <stop offset="100%" stopColor="#f59e0b" stopOpacity="0.95" />
                  </linearGradient>
                </defs>

                {/* Minimalist Continental Landmasses */}
                <g fill="#0A1222" stroke="#1B2A47" strokeWidth="1.2">
                  <path d="M 85,110 L 185,95 L 280,120 L 315,175 L 270,225 L 225,245 L 175,235 L 140,190 L 95,155 Z" />
                  <path d="M 245,270 L 315,280 L 355,335 L 330,420 L 285,455 L 265,390 L 245,320 Z" />
                  <path d="M 455,105 L 555,95 L 585,140 L 545,175 L 470,175 L 450,145 Z" />
                  <path d="M 465,195 L 560,195 L 605,255 L 570,380 L 515,400 L 480,310 L 450,245 Z" />
                  <path d="M 575,110 L 790,105 L 885,160 L 855,235 L 795,270 L 725,285 L 645,255 L 585,215 Z" />
                  <path d="M 785,335 L 885,330 L 910,395 L 850,425 L 790,390 Z" />
                </g>

                {/* Geodesic Trajectory Arcs */}
                {CORRIDORS.map((c) => {
                  const s = GLOBAL_NODES.find((n) => n.id === c.source);
                  const t = GLOBAL_NODES.find((n) => n.id === c.target);
                  if (!s || !t) return null;

                  const x1 = s.x * 10;
                  const y1 = s.y * 5;
                  const x2 = t.x * 10;
                  const y2 = t.y * 5;
                  const cx = (x1 + x2) / 2;
                  const cy = Math.min(y1, y2) - Math.abs(x2 - x1) * 0.16;

                  const isImpacted =
                    scenario.impactedIds.includes(s.id) &&
                    scenario.impactedIds.includes(t.id);

                  return (
                    <path
                      key={c.id}
                      d={`M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`}
                      fill="none"
                      stroke={isImpacted ? "url(#arcDisrupted)" : "url(#arcHealthy)"}
                      strokeWidth={isImpacted ? 2.5 : 1.5}
                      className={isImpacted ? "animate-dash-flow" : ""}
                    />
                  );
                })}

                {/* Radar Ripple Rings */}
                {epicenter && (
                  <g>
                    <circle
                      cx={epicenter.x * 10}
                      cy={epicenter.y * 5}
                      r="10"
                      fill="none"
                      stroke="#f43f5e"
                      strokeWidth="1.6"
                      className="animate-ripple-1"
                    />
                    <circle
                      cx={epicenter.x * 10}
                      cy={epicenter.y * 5}
                      r="10"
                      fill="none"
                      stroke="#f59e0b"
                      strokeWidth="1.2"
                      className="animate-ripple-2"
                    />
                  </g>
                )}
              </svg>

              {/* Interactive Nodes */}
              {GLOBAL_NODES.map((node) => {
                const isEpicenter = node.id === scenario.epicenterId;
                const isImpacted = scenario.impactedIds.includes(node.id);
                return (
                  <button
                    key={node.id}
                    type="button"
                    onMouseEnter={() => setHoveredNode(node)}
                    onMouseLeave={() => setHoveredNode(null)}
                    style={{ left: `${node.x}%`, top: `${node.y}%` }}
                    className="group absolute -translate-x-1/2 -translate-y-1/2 focus:outline-none"
                    aria-label={node.name}
                  >
                    <span
                      className={`flex h-3.5 w-3.5 items-center justify-center rounded-full transition-transform duration-200 group-hover:scale-125 ${
                        isEpicenter
                          ? "bg-rose-500 shadow-[0_0_16px_#f43f5e]"
                          : isImpacted
                          ? "bg-amber-400 shadow-[0_0_12px_#f59e0b]"
                          : "bg-sky-400 shadow-[0_0_10px_#38bdf8]"
                      }`}
                    >
                      <span className="h-1 w-1 rounded-full bg-slate-950" />
                    </span>
                    <span className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 whitespace-nowrap font-mono text-[10px] text-slate-300 group-hover:text-white">
                      {node.short}
                    </span>
                  </button>
                );
              })}

              {/* Hover Inspection Tooltip */}
              {hoveredNode && (
                <div
                  style={{
                    left: `${Math.min(Math.max(hoveredNode.x, 16), 82)}%`,
                    top: `${Math.max(hoveredNode.y - 16, 12)}%`,
                  }}
                  className="pointer-events-none absolute z-20 -translate-x-1/2 rounded-xl border border-white/15 bg-slate-950/95 p-3 text-xs shadow-2xl backdrop-blur-md min-w-[200px]"
                >
                  <div className="font-semibold text-white">{hoveredNode.name}</div>
                  <div className="font-mono text-[10px] text-sky-400">
                    {hoveredNode.id} &middot; {hoveredNode.tier}
                  </div>
                  <div className="mt-2 space-y-1 border-t border-white/10 pt-1.5 font-mono text-[11px]">
                    <div className="flex justify-between text-slate-300">
                      <span className="text-slate-400">Stock:</span>
                      <span className="tabular-nums">{hoveredNode.inventoryUnits.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between text-slate-300">
                      <span className="text-slate-400">DOI Buffer:</span>
                      <span className="tabular-nums text-emerald-400 font-semibold">
                        {hoveredNode.doiDays}d
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Right Telemetry Readout Panel */}
            <div className="lg:col-span-3 flex flex-col justify-between bg-[#060B16] p-6">
              <div className="space-y-5">
                <div>
                  <div className="font-mono text-[11px] uppercase tracking-wider text-slate-400">
                    Ripple Analysis
                  </div>
                  <div className="mt-1 text-lg font-semibold text-white">
                    {scenario.label}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3.5">
                    <div className="text-[11px] text-slate-400">Value at Risk</div>
                    <div className="mt-1 text-right font-mono text-xl font-semibold text-amber-300 tabular-nums">
                      {scenario.exposureMillions}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3.5">
                    <div className="text-[11px] text-slate-400">Added Delay</div>
                    <div className="mt-1 text-right font-mono text-xl font-semibold text-rose-400 tabular-nums">
                      +{scenario.delayHours}h
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3.5">
                    <div className="text-[11px] text-slate-400">Orders</div>
                    <div className="mt-1 text-right font-mono text-xl font-semibold text-white tabular-nums">
                      {scenario.affectedOrders}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3.5">
                    <div className="text-[11px] text-slate-400">Min DOI</div>
                    <div className="mt-1 text-right font-mono text-xl font-semibold text-sky-300 tabular-nums">
                      {scenario.minDoi}
                    </div>
                  </div>
                </div>

                <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-4 space-y-2">
                  <div className="flex items-center justify-between font-mono text-[11px]">
                    <span className="text-slate-400">HiGHS MILP PLAN</span>
                    <span className="rounded bg-sky-500/15 px-2 py-0.5 text-sky-300 font-semibold">
                      {scenario.profile}
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    {scenario.recommendation}
                  </p>
                </div>
              </div>

              <div className="mt-6 flex items-center justify-between border-t border-white/[0.07] pt-4 text-xs">
                <span className="font-mono text-emerald-400 flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  execution_performed: false
                </span>
                <Link
                  href="/simulator"
                  className="font-semibold text-sky-400 hover:text-sky-300 transition-colors"
                >
                  Open Lab &rarr;
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* 4. Four Core Capabilities (Full-Width 4-Column Grid) */}
        <section className="space-y-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-medium tracking-tight text-white sm:text-3xl">
              Four connected intelligence engines
            </h2>
            <p className="mt-2 text-base text-slate-400 leading-relaxed">
              Every prediction and recovery plan is auditable, leakage-free, and gated
              behind authenticated operator access.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-4">
            <Link
              href="/command-center"
              className="group rounded-2xl border border-white/[0.08] bg-[#060B16] p-7 transition-all duration-200 hover:border-white/20 hover:bg-[#0A1224] hover:-translate-y-0.5"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-500/10 text-sky-400 border border-sky-500/20">
                <Activity className="h-5 w-5" />
              </div>
              <h3 className="mt-5 text-base font-semibold text-white">
                Order-time risk ML
              </h3>
              <p className="mt-2 text-sm text-slate-400 leading-relaxed">
                Scores late-delivery probability using 9 verified pre-dispatch features with zero future data leakage.
              </p>
              <span className="mt-5 inline-flex items-center gap-1 text-xs font-semibold text-sky-400">
                Open Command Center <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
              </span>
            </Link>

            <Link
              href="/simulator"
              className="group rounded-2xl border border-white/[0.08] bg-[#060B16] p-7 transition-all duration-200 hover:border-white/20 hover:bg-[#0A1224] hover:-translate-y-0.5"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                <Globe className="h-5 w-5" />
              </div>
              <h3 className="mt-5 text-base font-semibold text-white">
                Multimodal Digital Twin
              </h3>
              <p className="mt-2 text-sm text-slate-400 leading-relaxed">
                Models global ports, DCs, and freight corridors with Haversine distance geometry and GLEC carbon factors.
              </p>
              <span className="mt-5 inline-flex items-center gap-1 text-xs font-semibold text-emerald-400">
                Inspect Digital Twin <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
              </span>
            </Link>

            <Link
              href="/simulator"
              className="group rounded-2xl border border-white/[0.08] bg-[#060B16] p-7 transition-all duration-200 hover:border-white/20 hover:bg-[#0A1224] hover:-translate-y-0.5"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-500/10 text-amber-400 border border-amber-500/20">
                <Layers className="h-5 w-5" />
              </div>
              <h3 className="mt-5 text-base font-semibold text-white">
                Cascading shockwave sim
              </h3>
              <p className="mt-2 text-sm text-slate-400 leading-relaxed">
                Propagates port or lane disruptions across 4 echelons to calculate exact Days-of-Inventory stockouts.
              </p>
              <span className="mt-5 inline-flex items-center gap-1 text-xs font-semibold text-amber-400">
                Run Cascade Lab <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
              </span>
            </Link>

            <Link
              href="/governance"
              className="group rounded-2xl border border-white/[0.08] bg-[#060B16] p-7 transition-all duration-200 hover:border-white/20 hover:bg-[#0A1224] hover:-translate-y-0.5"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/[0.06] text-slate-200 border border-white/10">
                <Zap className="h-5 w-5" />
              </div>
              <h3 className="mt-5 text-base font-semibold text-white">
                HiGHS MILP &amp; governance
              </h3>
              <p className="mt-2 text-sm text-slate-400 leading-relaxed">
                Solves Cost, Speed, Balanced, and Green Pareto plans in milliseconds—staged for human sign-off.
              </p>
              <span className="mt-5 inline-flex items-center gap-1 text-xs font-semibold text-slate-200">
                View Governance Ledger <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
              </span>
            </Link>
          </div>
        </section>

        {/* 5. Audited Benchmark & Human Governance */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-2xl border border-white/[0.08] bg-[#060B16] p-8 lg:col-span-7">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-semibold text-white">
                  Verified pre-dispatch model integrity
                </h3>
                <p className="mt-1 text-sm text-slate-400">
                  Chronological 80/20 holdout evaluation across 180,519 DataCo records.
                </p>
              </div>
              <Link
                href="/explorer"
                className="text-xs font-semibold text-sky-400 hover:text-sky-300 whitespace-nowrap"
              >
                Full Audit &rarr;
              </Link>
            </div>

            <div className="mt-6 overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="border-b border-white/[0.08] text-slate-400">
                    <th className="pb-3 font-medium">Evaluation Split</th>
                    <th className="pb-3 text-right font-medium">ROC-AUC</th>
                    <th className="pb-3 text-right font-medium">F1 Score</th>
                    <th className="pb-3 text-right font-medium">Production Validity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  <tr>
                    <td className="py-3.5 font-semibold text-emerald-400 flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Clean Order-Time (9 Features)
                    </td>
                    <td className="py-3.5 text-right font-bold text-white tabular-nums">0.741</td>
                    <td className="py-3.5 text-right text-slate-300 tabular-nums">0.660</td>
                    <td className="py-3.5 text-right font-semibold text-emerald-400">100% Valid</td>
                  </tr>
                  <tr>
                    <td className="py-3.5 text-rose-400">
                      Leaked (+ Actual Shipping Days)
                    </td>
                    <td className="py-3.5 text-right font-bold text-rose-400 tabular-nums">0.999</td>
                    <td className="py-3.5 text-right text-slate-500 tabular-nums">0.985</td>
                    <td className="py-3.5 text-right text-rose-400">Blocked (Future Leak)</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex flex-col justify-between rounded-2xl border border-white/[0.08] bg-[#060B16] p-8 lg:col-span-5">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
                <Lock className="h-3.5 w-3.5" />
                Advisory-Only Architecture
              </div>
              <h3 className="text-lg font-semibold text-white">
                Zero autonomous execution
              </h3>
              <p className="text-sm text-slate-400 leading-relaxed">
                ASTRA never commits freight spend or alters ERP records automatically. Every
                simulation outputs{" "}
                <code className="rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-xs text-sky-300 border border-white/10">
                  execution_performed: False
                </code>{" "}
                until a human operator signs off in the Governance ledger.
              </p>
            </div>

            <div className="pt-6 flex flex-wrap items-center gap-3">
              <Link
                href="/governance"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
              >
                <ShieldCheck className="h-4 w-4" />
                <span>Open Governance Ledger</span>
              </Link>
              <Link
                href="/explorer"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-300 hover:text-white"
              >
                <BarChart3 className="h-3.5 w-3.5" />
                <span>Explore Dataset</span>
              </Link>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
