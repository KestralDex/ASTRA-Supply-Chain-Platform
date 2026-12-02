"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Scale } from "lucide-react";
import { api, GovernanceLedgerEntry } from "@/lib/api";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import { formatCurrency } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  MetricTile,
  PanelHeader,
  StatusBadge,
  TelemetryPanel,
} from "@/components/astra/AstraPrimitives";

export default function DecisionCenterPage() {
  const { latestSimulation, scenarioHistory } = useIntelligenceLayer();
  const [ledger, setLedger] = useState<GovernanceLedgerEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadLedger = () => {
    setLoading(true);
    setError(null);
    api
      .governanceLedger()
      .then((res) => setLedger(res.entries))
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadLedger();
  }, []);

  const recPlan = latestSimulation?.result.optimization_result.recommended_plan;

  const handleApprove = async () => {
    if (!recPlan || !latestSimulation) return;
    try {
      const entry = await api.approveGovernance({
        reviewer_id: "merchant_decision_owner",
        decision: "APPROVED",
        scenario_title: latestSimulation.label,
        plan_id: recPlan.plan_id,
        strategy_profile: recPlan.profile.label,
        disrupted_nodes: latestSimulation.params.nodeIds,
        notes: "Approved in Decision Center (advisory only; execution_performed=False).",
      });
      setNotice(
        `Decision recorded [${entry.review_id}] — execution_performed=false (no automated orders placed).`
      );
      loadLedger();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record decision");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-white sm:text-4xl">
            Decision Center
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-300/90 leading-relaxed">
            Translate Scenario Lab outputs into human-governed decisions with traceable evidence and zero unauthorized execution.
          </p>
        </div>

        <Link
          href="/simulator"
          className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2.5 text-xs font-medium text-white transition-colors hover:bg-white/[0.1]"
        >
          <span>Open Scenario Lab</span>
          <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
        </Link>
      </div>

      {error && <AerospaceErrorBanner message={error} onRetry={loadLedger} />}

      {notice && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-emerald-500/25 bg-emerald-950/25 px-5 py-3 text-xs text-emerald-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-400" strokeWidth={1.5} />
            <span>{notice}</span>
          </div>
          <StatusBadge tone="teal">Advisory only</StatusBadge>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <MetricTile
          label="Recorded decisions"
          value={ledger.length}
          sublabel="Persistent audit ledger"
          tone="cyan"
          loading={loading}
        />
        <MetricTile
          label="Session scenarios"
          value={scenarioHistory.length}
          sublabel="Available for evaluation"
          tone="slate"
        />
        <MetricTile
          label="Autonomous execution"
          value="Disabled"
          sublabel="Human approval required"
          tone="teal"
        />
      </div>

      <TelemetryPanel>
        <PanelHeader
          title="Recommended recovery decision"
          subtitle="Derived from the latest Scenario Lab simulation"
          badge={<Scale className="h-4 w-4 text-slate-400" strokeWidth={1.5} />}
        />
        {recPlan && latestSimulation ? (
          <div className="flex flex-col gap-4 p-6 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1.5 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium text-white">
                  {recPlan.profile.label}
                </span>
                <StatusBadge tone="cyan">{recPlan.plan_id}</StatusBadge>
              </div>
              <p className="text-slate-400">{recPlan.profile.description}</p>
              <div className="pt-1 font-mono text-slate-300 tabular-nums">
                Cost: {formatCurrency(recPlan.total_cost_usd)} · Mitigated:{" "}
                {recPlan.delay_mitigated_days.toFixed(1)}d · Carbon:{" "}
                {Math.round(recPlan.total_carbon_kg)} kg
              </div>
            </div>
            <button
              type="button"
              onClick={handleApprove}
              className="rounded-xl bg-white px-5 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
            >
              Approve advisory plan
            </button>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center gap-3 px-6 py-10 text-center">
            <p className="text-sm text-slate-300">
              Run a simulation in Scenario Lab to generate a recommended recovery decision.
            </p>
            <Link
              href="/simulator"
              className="rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-50"
            >
              Go to Scenario Lab
            </Link>
          </div>
        )}
      </TelemetryPanel>

      <TelemetryPanel>
        <PanelHeader
          title="Decision & approval history"
          subtitle="All staged approvals enforce execution_performed=false"
          badge={<span className="font-mono text-xs text-slate-400">{ledger.length} entries</span>}
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-white/[0.08] bg-black/30 text-[11px] text-slate-400">
                <th className="px-4 py-2.5 font-medium">Review ID</th>
                <th className="px-4 py-2.5 font-medium">Scenario</th>
                <th className="px-4 py-2.5 font-medium">Strategy</th>
                <th className="px-4 py-2.5 font-medium">Decision</th>
                <th className="px-4 py-2.5 text-right font-medium">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {ledger.slice(0, 15).map((entry) => (
                <tr key={entry.review_id} className="hover:bg-white/[0.03]">
                  <td className="px-4 py-2.5 font-mono text-sky-300">{entry.review_id}</td>
                  <td className="px-4 py-2.5 text-slate-200">{entry.scenario_title}</td>
                  <td className="px-4 py-2.5 text-slate-300">{entry.strategy_profile || "—"}</td>
                  <td className="px-4 py-2.5">
                    <StatusBadge
                      tone={
                        entry.decision === "APPROVED"
                          ? "teal"
                          : entry.decision === "REJECTED"
                            ? "crimson"
                            : "amber"
                      }
                    >
                      {entry.decision}
                    </StatusBadge>
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-slate-400">
                    {new Date(entry.timestamp_utc).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </TelemetryPanel>
    </div>
  );
}
