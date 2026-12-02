"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, Loader2, Lock, ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const user = await api.login({ email, password });
      if (user.token && typeof window !== "undefined") {
        window.sessionStorage.setItem("astra_token", user.token);
        window.localStorage.removeItem("astra_token");
      }
      const nextParam =
        typeof window !== "undefined"
          ? new URLSearchParams(window.location.search).get("next")
          : null;
      const target =
        nextParam && nextParam.startsWith("/") && !nextParam.startsWith("//")
          ? nextParam
          : "/command-center";
      router.push(target);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-astra-canvas">
      {/* Left Brand Showcase */}
      <div className="hidden lg:flex lg:col-span-6 flex-col justify-between bg-[#0F172A] p-12 text-white relative overflow-hidden">
        <div
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 20%, #2563EB 0%, transparent 45%), radial-gradient(circle at 80% 75%, #0072B2 0%, transparent 40%)",
          }}
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-astra-accent font-mono text-base font-bold">
            A
          </div>
          <span className="text-lg font-semibold tracking-tight">ASTRA</span>
        </div>

        <div className="relative z-10 max-w-lg space-y-6">
          <h1 className="text-4xl font-semibold tracking-tight text-white leading-[1.15]">
            See supply chain disruptions before they reach your customers.
          </h1>
          <p className="text-base text-slate-300 leading-relaxed">
            Score order-time delivery risk, simulate multi-tier port and corridor shocks on a live digital twin, and stage verified recovery plans for human sign-off.
          </p>

          <div className="grid grid-cols-3 gap-4 pt-4 border-t border-white/10">
            <div>
              <div className="font-mono text-2xl font-semibold text-white">12</div>
              <div className="mt-1 text-xs text-slate-400">Network Nodes</div>
            </div>
            <div>
              <div className="font-mono text-2xl font-semibold text-white">14</div>
              <div className="mt-1 text-xs text-slate-400">Multimodal Lanes</div>
            </div>
            <div>
              <div className="font-mono text-2xl font-semibold text-emerald-400">100%</div>
              <div className="mt-1 text-xs text-slate-400">Human-Gated</div>
            </div>
          </div>
        </div>

        <div className="relative z-10 flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>PBKDF2-HMAC-SHA256 authentication · Signed HttpOnly sessions</span>
        </div>
      </div>

      {/* Right Sign-In Card */}
      <div className="lg:col-span-6 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-8">
          <div className="space-y-2">
            <div className="flex lg:hidden items-center gap-2.5 mb-6">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-astra-ink text-white font-mono text-sm font-bold">
                A
              </div>
              <span className="text-base font-semibold text-astra-ink">ASTRA</span>
            </div>
            <h2 className="text-2xl font-semibold tracking-tight text-astra-ink">
              Sign in to your workspace
            </h2>
            <p className="text-sm text-astra-muted">
              Enter your operator credentials to access ASTRA.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-astra-redBg px-4 py-3 text-xs font-medium text-astra-red">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-astra-text">
                Work Email
              </label>
              <input
                type="email"
                required
                autoComplete="email"
                placeholder="operator@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-astra-line bg-white px-4 py-3 text-sm text-astra-ink placeholder:text-slate-400 focus:border-astra-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-astra-text">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-astra-line bg-white px-4 py-3 pr-11 text-sm text-astra-ink placeholder:text-slate-400 focus:border-astra-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((p) => !p)}
                  aria-label="Toggle password visibility"
                  className="absolute right-3.5 top-3.5 text-astra-muted hover:text-astra-ink"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-astra-ink px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-astra-accent disabled:opacity-60"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Lock className="h-4 w-4" />
              )}
              Sign In
            </button>
          </form>

          <div className="flex flex-col gap-3 pt-2 text-center text-xs text-astra-muted">
            <div>
              New to ASTRA?{" "}
              <Link
                href="/signup"
                className="font-semibold text-astra-accent hover:underline"
              >
                Create an operator account
              </Link>
            </div>
            <Link
              href="/"
              className="inline-flex items-center justify-center gap-1 font-medium text-astra-text hover:text-astra-ink"
            >
              Back to Overview <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
