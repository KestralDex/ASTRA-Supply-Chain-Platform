"use client";

import React, { useEffect, useState } from "react";
import { Lock, RefreshCw, ShieldCheck } from "lucide-react";
import {
  api,
  GovernanceComplianceResponse,
  GovernanceLedgerEntry,
} from "@/lib/api";
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Skeleton,
} from "@/components/ui/primitives";

export default function GovernancePage() {
  const [compliance, setCompliance] = useState<GovernanceComplianceResponse | null>(
    null
  );
  const [ledger, setLedger] = useState<GovernanceLedgerEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = () => {
    setLoading(true);
    setError(null);
    Promise.all([api.governanceCompliance(), api.governanceLedger()])
      .then(([compRes, ledgerRes]) => {
        setCompliance(compRes);
        setLedger(ledgerRes.entries);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAll();
  }, []);

  const kpi = compliance?.kpi_summary;
  const mc = compliance?.model_card;

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-astra-ink">
            Governance &amp; Compliance
          </h1>
          <p className="mt-1.5 text-sm text-astra-muted">
            Model documentation, regulatory disclosures, and the human approval audit ledger.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          className="inline-flex items-center gap-1.5 rounded-full border border-astra-line bg-white px-4 py-2 text-xs font-medium text-astra-text hover:bg-astra-subtle"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh Ledger
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadAll} />}

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Tracked Controls</div>
            <div className="mt-1 font-mono text-2xl font-semibold text-astra-accent">
              {kpi?.tracked_controls ?? 20}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Implemented</div>
            <div className="mt-1 font-mono text-2xl font-semibold text-astra-emerald">
              {kpi?.implemented ?? 12}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Inherent By Design</div>
            <div className="mt-1 font-mono text-2xl font-semibold text-astra-ink">
              {kpi?.inherent_by_design ?? 2}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Non-Applicable</div>
            <div className="mt-1 font-mono text-2xl font-semibold text-astra-amber">
              {kpi?.non_applicable ?? 6}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Release Status</div>
            <div className="mt-1 font-mono text-2xl font-semibold text-astra-emerald">
              {kpi?.release_status ?? "PASS"}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Live Staged Approval Ledger */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Lock className="h-4 w-4 text-astra-emerald" />
              Staged Human Approval Ledger (execution_performed: False)
            </CardTitle>
            <p className="mt-0.5 text-xs text-astra-muted">
              Every operator review is recorded locally in logs/human_reviews.jsonl with zero autonomous execution.
            </p>
          </div>
          <Badge variant="emerald">{ledger.length} entries</Badge>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-astra-line bg-astra-subtle font-mono text-[10px] uppercase text-astra-muted">
              <tr>
                <th className="px-4 py-2.5">Review ID</th>
                <th className="px-4 py-2.5">Timestamp (UTC)</th>
                <th className="px-4 py-2.5">Reviewer</th>
                <th className="px-4 py-2.5">Decision</th>
                <th className="px-4 py-2.5">Scenario / Plan</th>
                <th className="px-4 py-2.5">Execution Performed</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-4">
                    <Skeleton className="h-6 w-full" />
                  </td>
                </tr>
              ) : ledger.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-astra-muted">
                    No staged approvals yet. Stage a plan from Scenario Lab to populate this ledger.
                  </td>
                </tr>
              ) : (
                ledger.map((row) => (
                  <tr key={row.review_id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-2.5 font-mono text-astra-ink">{row.review_id}</td>
                    <td className="px-4 py-2.5 font-mono text-astra-muted">
                      {new Date(row.timestamp_utc).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 font-medium">{row.reviewer_id}</td>
                    <td className="px-4 py-2.5">
                      <Badge
                        variant={
                          row.decision === "APPROVED"
                            ? "emerald"
                            : row.decision === "REJECTED"
                            ? "red"
                            : "amber"
                        }
                      >
                        {row.decision}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-astra-ink">{row.scenario_title}</div>
                      {row.notes && <div className="text-[11px] text-astra-muted">{row.notes}</div>}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant="blue">False</Badge>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {/* Model Card + EU AI Act + NIST AI RMF */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Model Card (risk_random_forest_v1.json)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {loading || !mc ? (
              <Skeleton className="h-48 w-full" />
            ) : (
              <>
                <div className="grid grid-cols-2 gap-2 rounded-lg bg-astra-subtle p-3">
                  <div>
                    <div className="text-astra-muted">Model</div>
                    <div className="font-mono font-semibold text-astra-ink">{mc.model_name}</div>
                  </div>
                  <div>
                    <div className="text-astra-muted">Version</div>
                    <div className="font-mono font-semibold text-astra-ink">{mc.model_version}</div>
                  </div>
                  <div>
                    <div className="text-astra-muted">Target</div>
                    <div className="font-mono text-astra-ink">{mc.target}</div>
                  </div>
                  <div>
                    <div className="text-astra-muted">Moment</div>
                    <div className="text-astra-ink">{mc.prediction_moment}</div>
                  </div>
                </div>
                <div>
                  <div className="mb-1.5 font-semibold text-astra-ink">Known Limitations</div>
                  <ul className="list-disc space-y-1 pl-4 text-astra-muted">
                    {(mc.known_limitations || []).map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-astra-accent" />
              EU AI Act Annex III &amp; NIST AI RMF Mappings
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div>
              <h4 className="mb-2 font-mono text-[11px] uppercase tracking-wider text-astra-muted">
                EU AI Act High-Risk Disclosures
              </h4>
              <div className="space-y-2">
                {(compliance?.eu_ai_act_annex_iii || []).map((item) => (
                  <div
                    key={item.article}
                    className="rounded-lg border border-astra-line p-2.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-astra-ink">{item.article}</span>
                      <Badge variant="emerald">{item.status}</Badge>
                    </div>
                    <p className="mt-1 text-astra-muted">{item.evidence}</p>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-2 font-mono text-[11px] uppercase tracking-wider text-astra-muted">
                NIST AI RMF Core Functions
              </h4>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {(compliance?.nist_ai_rmf_mappings || []).map((m) => (
                  <div
                    key={m.function}
                    className="rounded-lg border border-astra-line bg-astra-subtle p-2.5"
                  >
                    <div className="font-mono font-semibold text-astra-accent">
                      {m.function} ({m.control})
                    </div>
                    <p className="mt-1 text-astra-text">{m.implementation}</p>
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
