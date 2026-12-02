"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, Cpu, Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import { formatPercent } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  MetricTile,
  PanelHeader,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";

export default function IntelligencePage() {
  const router = useRouter();
  const {
    eda,
    twin,
    catalog,
    activeDatasets,
    loading,
    error,
    refreshIntelligence,
    stageEntityForScenario,
  } = useIntelligenceLayer();

  const bottlenecks = twin?.metrics.bottleneck_nodes || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-white sm:text-4xl">
            Intelligence
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-300/90 leading-relaxed">
            Synthesizes internal operational data with external benchmarks and hazard alerts to surface traceable supply-chain risks.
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

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile
          label="Active intelligence feeds"
          value={activeDatasets.length}
          sublabel="Normalized into shared layer"
          tone="cyan"
          loading={loading}
        />
        <MetricTile
          label="Twin bottleneck nodes"
          value={bottlenecks.length}
          sublabel="High-centrality choke points"
          tone="amber"
          loading={loading}
        />
        <MetricTile
          label="Baseline late-delivery rate"
          value={eda ? formatPercent(eda.late_delivery_rate) : "—"}
          sublabel={eda ? `${eda.total_rows} historical rows` : "DataCo"}
          tone="slate"
          loading={loading}
        />
        <MetricTile
          label="Active hazard alerts"
          value={catalog?.weather_hazards.length ?? 0}
          sublabel="GeoJSON proximity fixtures"
          tone="crimson"
          loading={loading}
        />
      </div>

      <TelemetryPanel>
        <PanelHeader
          title="Detected network bottlenecks & hazard exposure"
          subtitle="Click any entity to stage directly into Scenario Lab for cascade simulation"
          badge={<StatusBadge tone="cyan">Deterministic analysis</StatusBadge>}
        />
        <div className="divide-y divide-white/[0.06]">
          {(twin?.nodes || [])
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
                      {node.city}, {node.country} · Capacity {node.capacity_per_day.toLocaleString()} units/day · Source: {node.data_source}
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
  );
}
