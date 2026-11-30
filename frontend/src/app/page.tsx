"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  GitBranch,
  Lock,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";

export default function HomeOverviewPage() {
  return (
    <div className="space-y-16 pb-10">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-3xl border border-astra-line bg-[#0F172A] px-8 py-14 text-white sm:px-14 sm:py-20">
        <div
          className="pointer-events-none absolute inset-0 opacity-30"
          style={{
            backgroundImage:
              "radial-gradient(circle at 18% 20%, #2563EB 0%, transparent 45%), radial-gradient(circle at 82% 78%, #0072B2 0%, transparent 42%)",
          }}
        />
        <div className="relative z-10 max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3.5 py-1 text-xs font-medium text-slate-200">
            <span className="h-2 w-2 rounded-full bg-emerald-400" />
            Supply Chain Transformation &amp; Resilience Platform
          </div>

          <h1 className="text-4xl font-semibold tracking-tight text-white sm:text-5xl leading-[1.12]">
            Predict delivery risk and simulate supply chain shocks before they impact customers.
          </h1>

          <p className="text-base text-slate-300 sm:text-lg leading-relaxed max-w-2xl">
            ASTRA unifies pre-dispatch machine learning, a multimodal Digital Twin, and mathematical recovery optimization into one human-governed workspace.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              href="/command-center"
              className="inline-flex items-center gap-2 rounded-full bg-astra-accent px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-astra-accentHover"
            >
              Open Command Center
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/simulator"
              className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-white/15"
            >
              Explore Scenario Lab
            </Link>
          </div>
        </div>
      </section>

      {/* What ASTRA Does — 3 Core Pillars */}
      <section className="space-y-6">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-semibold tracking-tight text-astra-ink">
            What ASTRA Does
          </h2>
          <p className="mt-1.5 text-sm text-astra-muted">
            Built around three connected operational capabilities, with strict human oversight on every decision.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
          <div className="rounded-2xl border border-astra-line bg-white p-7 shadow-sm transition-shadow hover:shadow-md">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-astra-accentBg text-astra-accent">
              <Activity className="h-5 w-5" />
            </div>
            <h3 className="mt-5 text-lg font-semibold text-astra-ink">
              1. Order-Time Risk Scoring
            </h3>
            <p className="mt-2 text-sm text-astra-muted leading-relaxed">
              Evaluates late-delivery probability at order creation using 9 verified pre-dispatch features—preventing data leakage while surfacing the top risk drivers.
            </p>
            <Link
              href="/command-center"
              className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-astra-accent hover:underline"
            >
              Score an order <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="rounded-2xl border border-astra-line bg-white p-7 shadow-sm transition-shadow hover:shadow-md">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-50 text-[#D55E00]">
              <GitBranch className="h-5 w-5" />
            </div>
            <h3 className="mt-5 text-lg font-semibold text-astra-ink">
              2. Digital Twin &amp; Cascade Lab
            </h3>
            <p className="mt-2 text-sm text-astra-muted leading-relaxed">
              Models a 12-node, 14-lane multimodal network with Haversine geofencing to trace downstream delays, Days-of-Inventory stockouts, and deduplicated financial exposure.
            </p>
            <Link
              href="/simulator"
              className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-astra-accent hover:underline"
            >
              Run a simulation <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="rounded-2xl border border-astra-line bg-white p-7 shadow-sm transition-shadow hover:shadow-md">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-astra-emerald">
              <TrendingUp className="h-5 w-5" />
            </div>
            <h3 className="mt-5 text-lg font-semibold text-astra-ink">
              3. Prescriptive Recovery &amp; Audit
            </h3>
            <p className="mt-2 text-sm text-astra-muted leading-relaxed">
              Solves multi-objective recovery plans balancing cost, speed, and carbon emissions—and stages every recommendation for explicit human approval.
            </p>
            <Link
              href="/governance"
              className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-astra-accent hover:underline"
            >
              View governance ledger <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </section>

      {/* Workspace Directory + Trust Banner */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-astra-line bg-white p-7 lg:col-span-7">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-astra-muted">
            <BarChart3 className="h-4 w-4 text-astra-accent" />
            Platform Workspaces
          </div>
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Link
              href="/command-center"
              className="rounded-xl border border-astra-line p-4 hover:border-astra-accent hover:bg-astra-subtle/40 transition-colors"
            >
              <div className="text-sm font-semibold text-astra-ink">Command Center</div>
              <div className="mt-1 text-xs text-astra-muted">
                Live single-order risk scorer and driver breakdown.
              </div>
            </Link>
            <Link
              href="/explorer"
              className="rounded-xl border border-astra-line p-4 hover:border-astra-accent hover:bg-astra-subtle/40 transition-colors"
            >
              <div className="text-sm font-semibold text-astra-ink">Data Explorer</div>
              <div className="mt-1 text-xs text-astra-muted">
                Cohort delivery rates and target-leakage audit.
              </div>
            </Link>
            <Link
              href="/simulator"
              className="rounded-xl border border-astra-line p-4 hover:border-astra-accent hover:bg-astra-subtle/40 transition-colors"
            >
              <div className="text-sm font-semibold text-astra-ink">Scenario Lab</div>
              <div className="mt-1 text-xs text-astra-muted">
                Interactive network graph and MILP recovery planner.
              </div>
            </Link>
            <Link
              href="/governance"
              className="rounded-xl border border-astra-line p-4 hover:border-astra-accent hover:bg-astra-subtle/40 transition-colors"
            >
              <div className="text-sm font-semibold text-astra-ink">Governance</div>
              <div className="mt-1 text-xs text-astra-muted">
                Model card, compliance controls, and approval ledger.
              </div>
            </Link>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-2xl border border-astra-line bg-astra-subtle/70 p-7 lg:col-span-5">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full bg-white px-3 py-1 text-xs font-medium text-astra-ink border border-astra-line">
              <Lock className="h-3.5 w-3.5 text-astra-emerald" />
              Advisory-Only Architecture
            </div>
            <h3 className="text-xl font-semibold text-astra-ink">
              Zero autonomous execution
            </h3>
            <p className="text-sm text-astra-muted leading-relaxed">
              ASTRA never modifies ERP orders, purchases capacity, or dispatches shipments automatically. Every simulated recovery plan is logged with <code className="font-mono text-xs text-astra-ink">execution_performed: False</code> until a human operator signs off.
            </p>
          </div>
          <div className="pt-6 flex items-center gap-3">
            <Link
              href="/signup"
              className="inline-flex items-center gap-1.5 rounded-full bg-astra-ink px-5 py-2.5 text-xs font-semibold text-white hover:bg-astra-accent transition-colors"
            >
              <ShieldCheck className="h-4 w-4" />
              Create Operator Account
            </Link>
            <Link
              href="/login"
              className="text-xs font-semibold text-astra-text hover:text-astra-ink"
            >
              Sign in →
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
