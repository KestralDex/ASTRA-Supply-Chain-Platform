"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Compass,
  GitBranch,
  LogIn,
  LogOut,
  ShieldCheck,
  UserCircle2,
  UserPlus,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { api, AuthUser, HealthResponse } from "@/lib/api";
import { DrawerProvider } from "@/components/DrawerContext";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: Compass },
  { href: "/command-center", label: "Command Center", icon: Activity },
  { href: "/explorer", label: "Data Explorer", icon: BarChart3 },
  { href: "/simulator", label: "Scenario Lab", icon: GitBranch },
  { href: "/governance", label: "Governance", icon: ShieldCheck },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isAuthRoute = pathname === "/login" || pathname === "/signup";
  const isStandaloneRoute = isAuthRoute || pathname === "/";

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    if (isStandaloneRoute) return;
    let active = true;
    api
      .health()
      .then((res) => {
        if (active) setHealth(res);
      })
      .catch(() => {});
    api
      .me()
      .then((u) => {
        if (active) setUser(u);
      })
      .catch(() => {
        if (active) setUser(null);
      });
    return () => {
      active = false;
    };
  }, [isStandaloneRoute, pathname]);

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    if (typeof window !== "undefined") {
      window.localStorage.removeItem("astra_token");
    }
    setUser(null);
    router.push("/login");
  };

  if (isStandaloneRoute) {
    return <DrawerProvider>{children}</DrawerProvider>;
  }

  return (
    <DrawerProvider>
      <div className="min-h-screen flex flex-col bg-astra-canvas">
        {/* Sleek Top Navigation */}
        <header className="sticky top-0 z-30 border-b border-astra-line bg-white/90 backdrop-blur-md">
          <div className="mx-auto flex max-w-[1440px] items-center justify-between px-6 py-3.5 sm:px-8">
            <Link href="/" className="flex items-center gap-3 group">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-astra-ink text-white font-mono text-sm font-bold tracking-tight transition-colors group-hover:bg-astra-accent">
                A
              </div>
              <div className="flex items-baseline gap-2.5">
                <span className="text-base font-semibold tracking-tight text-astra-ink">
                  ASTRA
                </span>
                <span className="hidden lg:inline-block text-xs text-astra-muted">
                  Supply Chain Intelligence
                </span>
              </div>
            </Link>

            <nav className="hidden md:flex items-center gap-1 rounded-full border border-astra-line bg-astra-subtle/70 p-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-medium transition-all",
                      active
                        ? "bg-white text-astra-ink shadow-sm"
                        : "text-astra-muted hover:text-astra-ink"
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>

            <div className="flex items-center gap-3">
              <div
                className="hidden sm:flex items-center gap-1.5 rounded-full border border-astra-line bg-white px-3 py-1 text-xs text-astra-muted"
                title="System status"
              >
                <span
                  className={cn(
                    "h-2 w-2 rounded-full",
                    health?.status === "healthy" ? "bg-astra-emerald" : "bg-amber-400"
                  )}
                />
                <span>{health?.status === "healthy" ? "Live" : "Connecting"}</span>
              </div>

              {user ? (
                <div className="flex items-center gap-2">
                  <div className="hidden sm:flex items-center gap-2 rounded-full border border-astra-line bg-white px-3 py-1 text-xs">
                    <UserCircle2 className="h-4 w-4 text-astra-accent" />
                    <span className="font-medium text-astra-ink">{user.full_name}</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleLogout}
                    title="Sign out"
                    className="inline-flex items-center gap-1.5 rounded-full border border-astra-line bg-white px-3 py-1.5 text-xs font-medium text-astra-text hover:bg-astra-subtle"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Sign Out</span>
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <Link
                    href="/login"
                    className="inline-flex items-center gap-1.5 rounded-full border border-astra-line bg-white px-3.5 py-1.5 text-xs font-medium text-astra-ink transition-colors hover:bg-astra-subtle"
                  >
                    <LogIn className="h-3.5 w-3.5" />
                    <span>Log in</span>
                  </Link>
                  <Link
                    href="/signup"
                    className="inline-flex items-center gap-1.5 rounded-full bg-astra-ink px-4 py-1.5 text-xs font-medium text-white transition-colors hover:bg-astra-accent"
                  >
                    <UserPlus className="h-3.5 w-3.5" />
                    <span>Sign up</span>
                  </Link>
                </div>
              )}
            </div>
          </div>

          {/* Mobile Nav */}
          <div className="flex md:hidden items-center gap-1 overflow-x-auto border-t border-slate-100 px-4 py-2">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium",
                    active
                      ? "bg-astra-accentBg text-astra-accent"
                      : "text-astra-text hover:bg-astra-subtle"
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        </header>

        {/* Spacious Full-Width Content */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-6 py-8 sm:px-8">
          {children}
        </main>
      </div>
    </DrawerProvider>
  );
}
