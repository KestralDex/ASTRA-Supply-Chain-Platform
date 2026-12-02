"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Gauge,
  Loader2,
  PanelRightOpen,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  api,
  HealthResponse,
  RiskPredictPayload,
  RiskPredictResponse,
} from "@/lib/api";
import { formatPercent } from "@/lib/utils";
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Skeleton,
} from "@/components/ui/primitives";
import { useDetailDrawer } from "@/components/DrawerContext";

const SHIPPING_MODES = ["Standard Class", "Second Class", "First Class", "Same Day"];
const PAYMENT_TYPES = ["DEBIT", "TRANSFER", "CASH", "PAYMENT"];
const MARKETS = ["Europe", "Pacific Asia", "USCA", "LATAM", "Africa"];
const SEGMENTS = ["Consumer", "Corporate", "Home Office"];
const CATEGORIES = [
  "Cleats",
  "Men's Footwear",
  "Women's Apparel",
  "Water Sports",
  "Cardio Equipment",
  "Indoor/Outdoor Games",
  "Fishing",
  "Camping & Hiking",
];
const DEPARTMENTS = ["Apparel", "Footwear", "Fan Shop", "Fitness", "Golf", "Outdoors"];

const DEFAULT_ORDER: RiskPredictPayload = {
  "Shipping Mode": "First Class",
  Type: "DEBIT",
  Market: "Pacific Asia",
  "Customer Segment": "Consumer",
  "Category Name": "Cleats",
  "Department Name": "Apparel",
  "Order Item Quantity": 3,
  "Order Item Product Price": 185.0,
  "Order Item Discount Rate": 0.1,
};

function HeroRiskGauge({
  probability,
  tier,
}: {
  probability: number;
  tier: "LOW" | "MEDIUM" | "HIGH";
}) {
  const pct = Math.round(probability * 100);
  const radius = 84;
  const circumference = Math.PI * radius;
  const dashOffset = circumference * (1 - probability);

  const strokeColor =
    tier === "HIGH" ? "#D55E00" : tier === "MEDIUM" ? "#E69F00" : "#009E73";

  return (
    <div className="flex flex-col items-center justify-center py-6">
      <svg viewBox="0 0 220 128" className="w-72 overflow-visible">
        <path
          d="M 26 108 A 84 84 0 0 1 194 108"
          fill="none"
          stroke="rgba(255,255,255,0.1)"
          strokeWidth="16"
          strokeLinecap="round"
        />
        <path
          d="M 26 108 A 84 84 0 0 1 194 108"
          fill="none"
          stroke={strokeColor}
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          className="transition-all duration-500 ease-out"
        />
        <text
          x="110"
          y="92"
          textAnchor="middle"
          className="fill-white font-mono text-4xl font-bold"
        >
          {pct}%
        </text>
        <text
          x="110"
          y="114"
          textAnchor="middle"
          className="fill-slate-400 font-sans text-[11px] uppercase tracking-wider"
        >
          Late-Delivery Probability
        </text>
      </svg>
    </div>
  );
}

export default function CommandCenterPage() {
  const { openDrawer } = useDetailDrawer();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [form, setForm] = useState<RiskPredictPayload>(DEFAULT_ORDER);
  const [prediction, setPrediction] = useState<RiskPredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  const loadHealth = () => {
    setHealthLoading(true);
    setHealthError(null);
    api
      .health()
      .then((data) => setHealth(data))
      .catch((err: Error) => setHealthError(err.message))
      .finally(() => setHealthLoading(false));
  };

  const runPrediction = (payload: RiskPredictPayload) => {
    setPredicting(true);
    setPredictError(null);
    api
      .predictRisk(payload)
      .then((res) => setPrediction(res))
      .catch((err: Error) => setPredictError(err.message))
      .finally(() => setPredicting(false));
  };

  useEffect(() => {
    loadHealth();
    runPrediction(DEFAULT_ORDER);
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    runPrediction(form);
  };

  const openExplanationDrawer = () => {
    if (!prediction) return;
    openDrawer({
      title: "Risk Driver Breakdown",
      subtitle: `Model ${prediction.model_version} · Class ${prediction.predicted_class}`,
      content: (
        <div className="space-y-4">
          <div className="rounded-xl border border-white/[0.08] bg-white/[0.05]/[0.04] p-4 text-xs text-slate-300">
            {prediction.threshold_note}
          </div>
          <div className="space-y-3">
            {prediction.feature_explanations.map((item) => (
              <div
                key={item.feature}
                className="rounded-xl border border-white/[0.08] bg-white/[0.05] p-3.5"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-white">{item.feature}</span>
                  <span className="font-mono text-astra-accent">
                    {(item.importance * 100).toFixed(1)}% weight
                  </span>
                </div>
                <div className="mt-1 font-mono text-xs text-slate-300">
                  Value: {String(item.value)}
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
                  <div
                    className="h-full rounded-full bg-[#0072B2]"
                    style={{
                      width: `${Math.min(100, Math.round(item.importance * 220))}%`,
                    }}
                  />
                </div>
                <p className="mt-2 text-xs text-slate-400">{item.note}</p>
              </div>
            ))}
          </div>
        </div>
      ),
    });
  };

  const metrics = health?.model_metadata?.metrics_test_set;

  return (
    <div className="space-y-8">
      {/* Spacious Page Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-white">
            Delivery Risk Command Center
          </h1>
          <p className="mt-1.5 text-sm text-slate-400">
            Score shipment delay probability before dispatch using verified order-time attributes.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              const highRisk: RiskPredictPayload = {
                ...DEFAULT_ORDER,
                "Shipping Mode": "First Class",
                Market: "Pacific Asia",
                "Order Item Quantity": 5,
              };
              setForm(highRisk);
              runPrediction(highRisk);
            }}
            className="rounded-full border border-white/[0.08] bg-white/[0.05] px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/[0.05]/[0.04]"
          >
            High-Risk Express Preset
          </button>
          <button
            type="button"
            onClick={() => {
              const lowRisk: RiskPredictPayload = {
                ...DEFAULT_ORDER,
                "Shipping Mode": "Standard Class",
                Type: "PAYMENT",
                Market: "USCA",
                "Order Item Quantity": 1,
                "Order Item Discount Rate": 0.05,
              };
              setForm(lowRisk);
              runPrediction(lowRisk);
            }}
            className="rounded-full border border-white/[0.08] bg-white/[0.05] px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/[0.05]/[0.04]"
          >
            Standard Buffer Preset
          </button>
        </div>
      </div>

      {healthError && <ErrorBanner message={healthError} onRetry={loadHealth} />}

      {/* Main Hero Split: Enlarged Live Risk Gauge + Spacious Order Form */}
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        {/* Live Gauge Card */}
        <Card className="lg:col-span-5 flex flex-col justify-between">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Shipment Risk Assessment</CardTitle>
            {prediction && (
              <Badge
                variant={
                  prediction.risk_tier === "HIGH"
                    ? "red"
                    : prediction.risk_tier === "MEDIUM"
                    ? "amber"
                    : "emerald"
                }
              >
                {prediction.risk_tier === "HIGH" ? (
                  <ShieldAlert className="h-3 w-3" />
                ) : prediction.risk_tier === "MEDIUM" ? (
                  <AlertTriangle className="h-3 w-3" />
                ) : (
                  <CheckCircle2 className="h-3 w-3" />
                )}
                {prediction.risk_tier} RISK
              </Badge>
            )}
          </CardHeader>
          <CardContent className="flex-1 flex flex-col justify-between space-y-6">
            {predictError && <ErrorBanner message={predictError} />}

            {predicting && !prediction ? (
              <div className="space-y-4 py-10">
                <Skeleton className="mx-auto h-36 w-64" />
                <Skeleton className="h-4 w-full" />
              </div>
            ) : prediction ? (
              <>
                <HeroRiskGauge
                  probability={prediction.late_delivery_probability}
                  tier={prediction.risk_tier}
                />

                <div className="space-y-3">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Primary Risk Drivers
                  </div>
                  {prediction.feature_explanations.slice(0, 3).map((item) => (
                    <div
                      key={item.feature}
                      className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-white/[0.05]/[0.04]/60 px-4 py-3 text-xs"
                    >
                      <div>
                        <span className="font-medium text-white">{item.feature}</span>
                        <span className="ml-2 font-mono text-astra-accent">
                          {String(item.value)}
                        </span>
                      </div>
                      <span className="font-mono text-slate-400">
                        {(item.importance * 100).toFixed(1)}%
                      </span>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  onClick={openExplanationDrawer}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.05] px-4 py-2.5 text-xs font-semibold text-white hover:bg-white/[0.05]/[0.04]"
                >
                  <PanelRightOpen className="h-4 w-4 text-astra-accent" />
                  Inspect Full Feature Breakdown
                </button>
              </>
            ) : null}
          </CardContent>
        </Card>

        {/* Order Input Form */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Order Parameters</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-5 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Shipping Mode
                </label>
                <select
                  value={form["Shipping Mode"]}
                  onChange={(e) => setForm({ ...form, "Shipping Mode": e.target.value })}
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 text-sm text-white focus:border-astra-accent focus:outline-none"
                >
                  {SHIPPING_MODES.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Payment Type
                </label>
                <select
                  value={form.Type}
                  onChange={(e) => setForm({ ...form, Type: e.target.value })}
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 text-sm text-white focus:border-astra-accent focus:outline-none"
                >
                  {PAYMENT_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Market
                </label>
                <select
                  value={form.Market}
                  onChange={(e) => setForm({ ...form, Market: e.target.value })}
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 text-sm text-white focus:border-astra-accent focus:outline-none"
                >
                  {MARKETS.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Customer Segment
                </label>
                <select
                  value={form["Customer Segment"]}
                  onChange={(e) =>
                    setForm({ ...form, "Customer Segment": e.target.value })
                  }
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 text-sm text-white focus:border-astra-accent focus:outline-none"
                >
                  {SEGMENTS.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Product Category
                </label>
                <select
                  value={form["Category Name"]}
                  onChange={(e) =>
                    setForm({ ...form, "Category Name": e.target.value })
                  }
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 text-sm text-white focus:border-astra-accent focus:outline-none"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Department
                </label>
                <select
                  value={form["Department Name"]}
                  onChange={(e) =>
                    setForm({ ...form, "Department Name": e.target.value })
                  }
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 text-sm text-white focus:border-astra-accent focus:outline-none"
                >
                  {DEPARTMENTS.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Quantity
                </label>
                <input
                  type="number"
                  min={1}
                  max={1000}
                  value={form["Order Item Quantity"]}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      "Order Item Quantity": Math.max(1, Number(e.target.value) || 1),
                    })
                  }
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 font-mono text-sm text-white focus:border-astra-accent focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Unit Price (USD)
                </label>
                <input
                  type="number"
                  min={1}
                  step="0.01"
                  value={form["Order Item Product Price"]}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      "Order Item Product Price": Math.max(
                        0.01,
                        Number(e.target.value) || 1
                      ),
                    })
                  }
                  className="w-full rounded-xl border border-white/[0.08] bg-white/[0.05] px-3.5 py-2.5 font-mono text-sm text-white focus:border-astra-accent focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <div className="mb-1.5 flex items-center justify-between text-xs font-medium text-slate-300">
                  <span>Discount Rate</span>
                  <span className="font-mono text-astra-accent">
                    {(form["Order Item Discount Rate"] * 100).toFixed(0)}%
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={0.5}
                  step={0.01}
                  value={form["Order Item Discount Rate"]}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      "Order Item Discount Rate": Number(e.target.value),
                    })
                  }
                  className="w-full accent-astra-accent"
                />
              </div>

              <div className="sm:col-span-2 pt-2">
                <button
                  type="submit"
                  disabled={predicting}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-astra-ink px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-astra-accent disabled:opacity-60"
                >
                  {predicting && <Loader2 className="h-4 w-4 animate-spin" />}
                  Calculate Delivery Risk
                </button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Supporting Model & Dataset Strip */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
        <Card>
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Active Model</div>
              {healthLoading ? (
                <Skeleton className="mt-2 h-6 w-28" />
              ) : (
                <div className="mt-1 font-mono text-base font-semibold text-white">
                  {health?.model_metadata?.model_version || "v1.0-milestone3"}
                </div>
              )}
            </div>
            <Sparkles className="h-5 w-5 text-astra-accent" />
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Holdout ROC-AUC</div>
              {healthLoading ? (
                <Skeleton className="mt-2 h-6 w-20" />
              ) : (
                <div className="mt-1 font-mono text-base font-semibold text-white">
                  {metrics ? metrics.roc_auc.toFixed(3) : "0.741"} ·{" "}
                  <span className="text-xs font-normal text-slate-400">
                    {metrics ? formatPercent(metrics.precision) : "83.3%"} prec.
                  </span>
                </div>
              )}
            </div>
            <Gauge className="h-5 w-5 text-[#0072B2]" />
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Reference Dataset</div>
              {healthLoading ? (
                <Skeleton className="mt-2 h-6 w-24" />
              ) : (
                <div className="mt-1 font-mono text-base font-semibold text-white">
                  {health?.dataset_rows ?? 0} orders
                </div>
              )}
            </div>
            <Database className="h-5 w-5 text-[#009E73]" />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
