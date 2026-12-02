"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, Globe, Lock } from "lucide-react";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import {
  AerospaceErrorBanner,
  MetricTile,
  PanelHeader,
  ProvenanceBadge,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";

export default function MarketDiscoveryPage() {
  const { catalog, loading, error, refreshIntelligence } = useIntelligenceLayer();

  const externalSources = (catalog?.datasets || []).filter(
    (d) =>
      d.category === "MARITIME_TRANSPORT" ||
      d.category === "TRADE_ECONOMICS" ||
      d.category === "WEATHER_CLIMATE" ||
      d.category === "NATURAL_DISASTERS"
  );

  const connectedCount = externalSources.filter(
    (d) => d.availability === "ACTIVE"
  ).length;
  const offlineCount = externalSources.filter(
    (d) => d.availability === "UNAVAILABLE"
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-white sm:text-4xl">
            Market Discovery
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-300/90 leading-relaxed">
            Explore external market benchmarks, hazard feeds, and authorized business directories with strict source provenance.
          </p>
        </div>

        <Link
          href="/intelligence"
          className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
        >
          <span>Continue to Intelligence</span>
          <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
        </Link>
      </div>

      {error && <AerospaceErrorBanner message={error} onRetry={refreshIntelligence} />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <MetricTile
          label="External feeds active"
          value={connectedCount}
          sublabel="Benchmarks & hazard fixtures"
          tone="cyan"
          loading={loading}
        />
        <MetricTile
          label="Connectors offline"
          value={offlineCount}
          sublabel="Requires authorized API keys"
          tone="amber"
          loading={loading}
        />
        <MetricTile
          label="Freight corridors indexed"
          value={catalog?.freight_benchmarks.length ?? 0}
          sublabel="SCFI / Drewry / TAC / BNSF"
          tone="slate"
          loading={loading}
        />
      </div>

      <TelemetryPanel>
        <PanelHeader
          title="External market & hazard sources"
          subtitle="Provenance-verified feeds available to the Intelligence Engine"
          badge={<StatusBadge tone="cyan">Phase 3 connector target</StatusBadge>}
        />
        <div className="divide-y divide-white/[0.06]">
          {externalSources.map((src) => (
            <div
              key={src.dataset_id}
              className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Globe className="h-4 w-4 text-slate-400" strokeWidth={1.5} />
                  <span className="text-sm font-medium text-white">{src.name}</span>
                  <ProvenanceBadge provenance={src.provenance} />
                </div>
                <p className="text-xs text-slate-400">
                  {src.provider} · {src.geographic_coverage} · {src.license}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs text-slate-300 tabular-nums">
                  {src.record_count} records
                </span>
                <StatusBadge tone={src.availability === "ACTIVE" ? "teal" : "crimson"}>
                  {src.availability === "ACTIVE" ? "Connected" : "Offline"}
                </StatusBadge>
              </div>
            </div>
          ))}
        </div>
      </TelemetryPanel>

      <TelemetryPanel>
        <PanelHeader
          title="ASTRA Connect · Business & service discovery"
          subtitle="Phase 3 will add natural-language supplier/warehouse search, provider profiles, and enquiry drafts"
          badge={<Lock className="h-4 w-4 text-slate-400" strokeWidth={1.5} />}
        />
        <div className="px-6 py-8 text-xs leading-relaxed text-slate-400">
          No external business directory APIs are connected yet. ASTRA never fabricates supplier listings, stock levels, or quotations. Once Phase 3 connectors are configured, discovered businesses will appear here with explicit source provenance and verification status.
        </div>
      </TelemetryPanel>
    </div>
  );
}
