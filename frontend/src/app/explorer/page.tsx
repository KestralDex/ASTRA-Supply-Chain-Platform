"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, Search, ShieldCheck } from "lucide-react";
import { api, EdaSummaryResponse } from "@/lib/api";
import { formatCurrency, formatPercent } from "@/lib/utils";
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Skeleton,
} from "@/components/ui/primitives";

// Okabe-Ito colorblind-safe palette
const OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7"];

type DistKey = "shipping_mode" | "market" | "payment_type" | "customer_segment";

export default function DataExplorerPage() {
  const [data, setData] = useState<EdaSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeDim, setActiveDim] = useState<DistKey>("shipping_mode");
  const [showLeaked, setShowLeaked] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const loadEda = () => {
    setLoading(true);
    setError(null);
    api
      .edaSummary(100)
      .then((res) => setData(res))
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadEda();
  }, []);

  const chartData = useMemo(() => {
    if (!data) return [];
    return (data.distributions[activeDim] || []).map((row) => ({
      name: row.category,
      lateRatePct: Number((row.positive_rate * 100).toFixed(1)),
      sampleCount: row.sample_count,
    }));
  }, [data, activeDim]);

  const leakageChartData = useMemo(() => {
    if (!data) return [];
    const { clean_split, leaked_split } = data.leakage_comparison;
    return [
      { metric: "Accuracy", clean: clean_split.accuracy * 100, leaked: leaked_split.accuracy * 100 },
      { metric: "Precision", clean: clean_split.precision * 100, leaked: leaked_split.precision * 100 },
      { metric: "Recall", clean: clean_split.recall * 100, leaked: leaked_split.recall * 100 },
      { metric: "F1 Score", clean: clean_split.f1 * 100, leaked: leaked_split.f1 * 100 },
      { metric: "ROC-AUC", clean: clean_split.roc_auc * 100, leaked: leaked_split.roc_auc * 100 },
    ];
  }, [data]);

  const filteredOrders = useMemo(() => {
    if (!data) return [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return data.sample_orders.slice(0, 25);
    return data.sample_orders
      .filter((row) =>
        Object.values(row).some((val) => String(val).toLowerCase().includes(q))
      )
      .slice(0, 25);
  }, [data, searchQuery]);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight text-astra-ink">
          Order Data Explorer
        </h1>
        <p className="mt-1.5 text-sm text-astra-muted">
          Inspect historical delivery rates across cohorts and compare clean vs. leaked feature splits.
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadEda} />}

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Dataset Records</div>
            {loading ? (
              <Skeleton className="mt-2 h-7 w-24" />
            ) : (
              <div className="mt-1 font-mono text-xl font-semibold text-astra-ink tabular-nums">
                {data?.total_rows ?? 0}
              </div>
            )}
            <div className="mt-1 text-[11px] text-astra-muted">{data?.dataset_name}</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Observed Late Rate</div>
            {loading ? (
              <Skeleton className="mt-2 h-7 w-24" />
            ) : (
              <div className="mt-1 font-mono text-xl font-semibold text-[#D55E00] tabular-nums">
                {data ? formatPercent(data.late_delivery_rate) : "—"}
              </div>
            )}
            <div className="mt-1 text-[11px] text-astra-muted">
              {data?.late_delivery_count ?? 0} late orders
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Avg Order Item Total</div>
            {loading ? (
              <Skeleton className="mt-2 h-7 w-24" />
            ) : (
              <div className="mt-1 font-mono text-xl font-semibold text-[#0072B2] tabular-nums">
                {data ? formatCurrency(data.avg_order_value_usd) : "—"}
              </div>
            )}
            <div className="mt-1 text-[11px] text-astra-muted">Per item record</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-astra-muted">Split Strategy</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#009E73]">
              80 / 20 TIME
            </div>
            <div className="mt-1 text-[11px] text-astra-muted">
              Chronological validation
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Cohort Risk Distribution */}
        <Card className="lg:col-span-6">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <CardTitle>Late-Delivery Rate by Cohort (%)</CardTitle>
            <div className="flex flex-wrap gap-1">
              {(
                [
                  ["shipping_mode", "Shipping"],
                  ["market", "Market"],
                  ["payment_type", "Payment"],
                  ["customer_segment", "Segment"],
                ] as Array<[DistKey, string]>
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setActiveDim(key)}
                  className={`rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
                    activeDim === key
                      ? "bg-astra-accentBg text-astra-accent border border-blue-200"
                      : "bg-astra-subtle text-astra-muted hover:text-astra-ink"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </CardHeader>
          <CardContent className="h-80">
            {loading ? (
              <Skeleton className="h-full w-full" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#64748B" }} />
                  <YAxis
                    domain={[0, 100]}
                    tickFormatter={(v) => `${v}%`}
                    tick={{ fontSize: 11, fill: "#64748B" }}
                  />
                  <Tooltip
                    formatter={(val: number, _name, props) => [
                      `${val}% (n=${props?.payload?.sampleCount ?? 0})`,
                      "Late Rate",
                    ]}
                    contentStyle={{
                      borderRadius: "8px",
                      borderColor: "#E2E8F0",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="lateRatePct" radius={[6, 6, 0, 0]}>
                    {chartData.map((_, idx) => (
                      <Cell key={idx} fill={OKABE_ITO[idx % OKABE_ITO.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* Target Leakage Interactive Toggle */}
        <Card className="lg:col-span-6">
          <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Target Leakage Demonstration</CardTitle>
              <p className="text-xs text-astra-muted mt-0.5">
                Toggle to inspect how post-order features artificially inflate metrics.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowLeaked((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                showLeaked
                  ? "border-red-300 bg-astra-redBg text-astra-red"
                  : "border-emerald-300 bg-astra-emeraldBg text-astra-emerald"
              }`}
            >
              {showLeaked ? (
                <>
                  <AlertTriangle className="h-3.5 w-3.5" /> Leaked Features ON
                </>
              ) : (
                <>
                  <ShieldCheck className="h-3.5 w-3.5" /> Clean Chronological Mode
                </>
              )}
            </button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="h-60">
              {loading ? (
                <Skeleton className="h-full w-full" />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={leakageChartData}
                    margin={{ top: 8, right: 16, left: 0, bottom: 8 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                    <XAxis dataKey="metric" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis
                      domain={[0, 100]}
                      tickFormatter={(v) => `${v}%`}
                      tick={{ fontSize: 11, fill: "#64748B" }}
                    />
                    <Tooltip
                      formatter={(val: number) => `${val.toFixed(1)}%`}
                      contentStyle={{
                        borderRadius: "8px",
                        borderColor: "#E2E8F0",
                        fontSize: "12px",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar
                      dataKey="clean"
                      name="Clean Order-Time (9 cols)"
                      fill="#0072B2"
                      radius={[4, 4, 0, 0]}
                    />
                    {showLeaked && (
                      <Bar
                        dataKey="leaked"
                        name="Leaked (+ Actual Shipping Days)"
                        fill="#D55E00"
                        radius={[4, 4, 0, 0]}
                      />
                    )}
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
            {data && (
              <div
                className={`rounded-lg border px-3 py-2 text-xs ${
                  showLeaked
                    ? "border-red-200 bg-astra-redBg text-astra-red"
                    : "border-slate-200 bg-astra-subtle text-astra-text"
                }`}
              >
                {showLeaked
                  ? data.leakage_comparison.leaked_split.notes
                  : data.leakage_comparison.explanation}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Searchable Sample Orders */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Sample Order Records (PII-Stripped)</CardTitle>
            <p className="text-xs text-astra-muted mt-0.5">
              Showing up to 25 anonymized records from {data?.dataset_name || "DataCo"}.
            </p>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-astra-muted" />
            <input
              type="text"
              placeholder="Filter by market, mode, category..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full rounded-lg border border-astra-line bg-white pl-9 pr-3 py-1.5 text-xs text-astra-ink focus:border-astra-accent focus:outline-none"
            />
          </div>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-astra-line bg-astra-subtle text-astra-muted uppercase font-mono text-[10px]">
              <tr>
                <th className="px-4 py-2.5">Order ID</th>
                <th className="px-4 py-2.5">Shipping Mode</th>
                <th className="px-4 py-2.5">Market</th>
                <th className="px-4 py-2.5">Segment</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5">Qty</th>
                <th className="px-4 py-2.5">Total (USD)</th>
                <th className="px-4 py-2.5">Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={8} className="p-4">
                    <Skeleton className="h-6 w-full" />
                  </td>
                </tr>
              ) : (
                filteredOrders.map((row, i) => (
                  <tr key={i} className="hover:bg-slate-50/80">
                    <td className="px-4 py-2.5 font-mono text-astra-ink">
                      #{row["Order Id"]}
                    </td>
                    <td className="px-4 py-2.5">{row["Shipping Mode"]}</td>
                    <td className="px-4 py-2.5">{row["Market"]}</td>
                    <td className="px-4 py-2.5">{row["Customer Segment"]}</td>
                    <td className="px-4 py-2.5">{row["Category Name"]}</td>
                    <td className="px-4 py-2.5 font-mono">{row["Order Item Quantity"]}</td>
                    <td className="px-4 py-2.5 font-mono">
                      ${Number(row["Order Item Total"] || 0).toFixed(2)}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge
                        variant={Number(row["Late_delivery_risk"]) === 1 ? "red" : "emerald"}
                      >
                        {Number(row["Late_delivery_risk"]) === 1 ? "Late (1)" : "On-Time (0)"}
                      </Badge>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
