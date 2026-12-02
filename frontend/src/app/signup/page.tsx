"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Check, Eye, EyeOff, Loader2, ShieldCheck, UserPlus } from "lucide-react";
import { api } from "@/lib/api";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [organization, setOrganization] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const checks = useMemo(
    () => [
      { label: "8+ characters", ok: password.length >= 8 },
      { label: "Uppercase letter", ok: /[A-Z]/.test(password) },
      { label: "Lowercase letter", ok: /[a-z]/.test(password) },
      { label: "Number", ok: /\d/.test(password) },
    ],
    [password]
  );

  const allValid = checks.every((c) => c.ok);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const user = await api.signup({
        full_name: fullName,
        email,
        organization,
        password,
      });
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
      setError(err instanceof Error ? err.message : "Account creation failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-astra-canvas">
      {/* Left Product Intro */}
      <div className="hidden lg:flex lg:col-span-6 flex-col justify-between bg-[#0F172A] p-12 text-white relative overflow-hidden">
        <div
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "radial-gradient(circle at 75% 25%, #2563EB 0%, transparent 45%), radial-gradient(circle at 20% 80%, #059669 0%, transparent 40%)",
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
            Built for resilient global logistics teams.
          </h1>
          <p className="text-base text-slate-300 leading-relaxed">
            Create an operator profile to score shipments, run Haversine geofence simulations, and maintain an auditable approval trail.
          </p>
          <ul className="space-y-3 text-sm text-slate-300">
            <li className="flex items-center gap-2.5">
              <Check className="h-4 w-4 text-emerald-400" />
              Pre-dispatch delivery risk scoring with zero data leakage
            </li>
            <li className="flex items-center gap-2.5">
              <Check className="h-4 w-4 text-emerald-400" />
              Interactive 12-node Digital Twin &amp; HiGHS MILP recovery
            </li>
            <li className="flex items-center gap-2.5">
              <Check className="h-4 w-4 text-emerald-400" />
              Strict human-in-the-loop governance ledger
            </li>
          </ul>
        </div>

        <div className="relative z-10 flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>Salted PBKDF2-SHA256 · Rate-limited authentication</span>
        </div>
      </div>

      {/* Right Signup Card */}
      <div className="lg:col-span-6 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-7">
          <div className="space-y-2">
            <div className="flex lg:hidden items-center gap-2.5 mb-6">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-astra-ink text-white font-mono text-sm font-bold">
                A
              </div>
              <span className="text-base font-semibold text-astra-ink">ASTRA</span>
            </div>
            <h2 className="text-2xl font-semibold tracking-tight text-astra-ink">
              Create your operator account
            </h2>
            <p className="text-sm text-astra-muted">
              Start using ASTRA in seconds.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-astra-redBg px-4 py-3 text-xs font-medium text-astra-red">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-astra-text">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  placeholder="Alex Rivera"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-astra-line bg-white px-3.5 py-2.5 text-sm text-astra-ink focus:border-astra-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-astra-text">
                  Organization
                </label>
                <input
                  type="text"
                  placeholder="Global Freight Ops"
                  value={organization}
                  onChange={(e) => setOrganization(e.target.value)}
                  className="w-full rounded-xl border border-astra-line bg-white px-3.5 py-2.5 text-sm text-astra-ink focus:border-astra-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-astra-text">
                Work Email
              </label>
              <input
                type="email"
                required
                autoComplete="email"
                placeholder="alex@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-astra-line bg-white px-4 py-2.5 text-sm text-astra-ink focus:border-astra-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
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
                  autoComplete="new-password"
                  placeholder="Create a strong password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-astra-line bg-white px-4 py-2.5 pr-11 text-sm text-astra-ink focus:border-astra-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((p) => !p)}
                  aria-label="Toggle password visibility"
                  className="absolute right-3.5 top-3 text-astra-muted hover:text-astra-ink"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <div className="mt-2.5 grid grid-cols-2 gap-1.5">
                {checks.map((c) => (
                  <div
                    key={c.label}
                    className={`flex items-center gap-1.5 text-[11px] ${
                      c.ok ? "text-astra-emerald" : "text-astra-muted"
                    }`}
                  >
                    <Check className="h-3 w-3" />
                    <span>{c.label}</span>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || !allValid}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-astra-ink px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-astra-accent disabled:opacity-50"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <UserPlus className="h-4 w-4" />
              )}
              Create Account
            </button>
          </form>

          <p className="text-center text-xs text-astra-muted">
            Already have an account?{" "}
            <Link href="/login" className="font-semibold text-astra-accent hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
