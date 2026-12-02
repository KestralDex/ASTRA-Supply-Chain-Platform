"use client";

import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";

export type NodeHealthState =
  | "HEALTHY"
  | "AT_RISK"
  | "DISRUPTED"
  | "CRITICAL"
  | "RECOVERING"
  | "RECOVERED";

export function TelemetryPanel({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section
      className={cn(
        "overflow-hidden rounded-2xl border border-white/[0.09] bg-[#040812]/85 shadow-[0_30px_90px_-20px_rgba(0,0,0,0.8)] backdrop-blur-xl",
        className
      )}
    >
      {children}
    </section>
  );
}

export function PanelHeader({
  title,
  subtitle,
  badge,
  actions,
  className,
}: {
  title: string;
  subtitle?: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-4 border-b border-white/[0.07] bg-[#070C18]/90 px-6 py-4",
        className
      )}
    >
      <div className="min-w-0">
        <div className="flex items-center gap-2.5">
          <h2 className="truncate text-sm font-medium tracking-tight text-white">
            {title}
          </h2>
          {badge}
        </div>
        {subtitle && (
          <p className="mt-0.5 truncate text-xs text-slate-400">{subtitle}</p>
        )}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function MetricTile({
  label,
  value,
  sublabel,
  tone = "slate",
  loading = false,
}: {
  label: string;
  value: React.ReactNode;
  sublabel?: React.ReactNode;
  tone?: "cyan" | "teal" | "amber" | "crimson" | "violet" | "slate";
  loading?: boolean;
}) {
  const toneText: Record<string, string> = {
    cyan: "text-sky-300",
    teal: "text-emerald-300",
    amber: "text-amber-300",
    crimson: "text-rose-400",
    violet: "text-violet-300",
    slate: "text-white",
  };
  return (
    <div className="rounded-2xl border border-white/[0.08] bg-[#040812]/70 p-5 backdrop-blur-xl">
      <div className="text-xs text-slate-400">{label}</div>
      {loading ? (
        <div className="mt-2 h-7 w-24 animate-pulse rounded bg-white/[0.06]" />
      ) : (
        <div
          className={cn(
            "mt-1.5 font-mono text-2xl font-semibold tracking-tight tabular-nums",
            toneText[tone]
          )}
        >
          {value}
        </div>
      )}
      {sublabel && (
        <div className="mt-1 truncate text-xs text-slate-400/90">{sublabel}</div>
      )}
    </div>
  );
}

export function StatusBadge({
  tone = "slate",
  children,
  className,
}: {
  tone?: "cyan" | "teal" | "amber" | "crimson" | "violet" | "slate";
  children: React.ReactNode;
  className?: string;
}) {
  const dotColors: Record<string, string> = {
    cyan: "bg-sky-400",
    teal: "bg-emerald-400",
    amber: "bg-amber-400",
    crimson: "bg-rose-400",
    violet: "bg-violet-400",
    slate: "bg-slate-400",
  };
  const styles: Record<string, string> = {
    cyan: "border-sky-400/25 bg-sky-400/10 text-sky-300",
    teal: "border-emerald-500/25 bg-emerald-500/10 text-emerald-300",
    amber: "border-amber-400/25 bg-amber-400/10 text-amber-300",
    crimson: "border-rose-500/25 bg-rose-500/10 text-rose-300",
    violet: "border-violet-400/25 bg-violet-400/10 text-violet-300",
    slate: "border-white/[0.08] bg-white/[0.04] text-slate-300",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium",
        styles[tone],
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", dotColors[tone])} />
      {children}
    </span>
  );
}

export function ProvenanceBadge({
  provenance,
}: {
  provenance:
    | "HISTORICAL_DATASET"
    | "BENCHMARK_REFERENCE"
    | "SYNTHETIC_DEMO"
    | "UNAVAILABLE";
}) {
  switch (provenance) {
    case "HISTORICAL_DATASET":
      return <StatusBadge tone="teal">Real historical</StatusBadge>;
    case "BENCHMARK_REFERENCE":
      return <StatusBadge tone="cyan">Benchmark ref</StatusBadge>;
    case "SYNTHETIC_DEMO":
      return <StatusBadge tone="violet">Synthetic demo</StatusBadge>;
    case "UNAVAILABLE":
      return <StatusBadge tone="crimson">Unavailable</StatusBadge>;
  }
}

export function NodeStateBadge({ state }: { state: NodeHealthState }) {
  switch (state) {
    case "HEALTHY":
      return <StatusBadge tone="teal">Healthy</StatusBadge>;
    case "AT_RISK":
      return <StatusBadge tone="amber">At risk</StatusBadge>;
    case "DISRUPTED":
      return <StatusBadge tone="crimson">Disrupted</StatusBadge>;
    case "CRITICAL":
      return <StatusBadge tone="crimson">Critical</StatusBadge>;
    case "RECOVERING":
      return <StatusBadge tone="cyan">Recovering</StatusBadge>;
    case "RECOVERED":
      return <StatusBadge tone="teal">Recovered</StatusBadge>;
  }
}

export function AerospaceErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-500/25 bg-rose-950/25 px-5 py-3.5 text-xs text-rose-200 backdrop-blur-xl">
      <div className="flex items-center gap-2.5">
        <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" strokeWidth={1.5} />
        <span>
          <span className="font-medium text-rose-100">Telemetry notice: </span>
          {message}
        </span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-400/25 bg-rose-500/10 px-3 py-1.5 font-mono text-[11px] font-medium text-rose-200 transition-colors hover:bg-rose-500/20"
        >
          <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.5} />
          Retry
        </button>
      )}
    </div>
  );
}
