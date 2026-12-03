"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  ChevronRight,
  Cpu,
  Database,
  GitBranch,
  Globe,
  LogIn,
  LogOut,
  LucideIcon,
  Menu,
  Scale,
  Search,
  ShieldCheck,
  UserCircle2,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  api,
  AuthUser,
  clearStoredAuthSession,
  getStoredAuthUser,
  HealthResponse,
  setStoredAuthSession,
} from "@/lib/api";
import { DrawerProvider } from "@/components/DrawerContext";
import {
  IntelligenceProvider,
  useIntelligenceLayer,
} from "@/lib/intelligence-store";

interface NavSection {
  href: string;
  aliases?: string[];
  label: string;
  stage?: string;
  icon: LucideIcon;
}

const PRIMARY_NAV: NavSection[] = [
  {
    href: "/command-center",
    label: "Command Center",
    icon: Activity,
  },
  {
    href: "/my-data",
    aliases: ["/explorer"],
    label: "My Data",
    stage: "01",
    icon: Database,
  },
  {
    href: "/market-discovery",
    label: "Market Discovery",
    stage: "02",
    icon: Globe,
  },
  {
    href: "/intelligence",
    label: "Intelligence",
    stage: "03",
    icon: Cpu,
  },
  {
    href: "/simulator",
    label: "Scenario Lab",
    stage: "04",
    icon: GitBranch,
  },
  {
    href: "/decision-center",
    label: "Decision Center",
    stage: "05",
    icon: Scale,
  },
];

function WorkspaceShell({
  pathname,
  health,
  user,
  onLogout,
  children,
}: {
  pathname: string;
  health: HealthResponse | null;
  user: AuthUser | null;
  onLogout: () => void;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const {
    activeDatasets,
    stagedEntity,
    scenarioHistory,
    workflowContext,
    updateWorkflowContext,
    twin,
  } = useIntelligenceLayer();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      } else if (e.key === "Escape") {
        setPaletteOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const currentSection = useMemo(() => {
    if (pathname === "/governance") return "Governance & Settings";
    const found = PRIMARY_NAV.find(
      (n) => n.href === pathname || n.aliases?.includes(pathname)
    );
    return found?.label ?? "Workspace";
  }, [pathname]);

  const paletteResults = useMemo(() => {
    const q = paletteQuery.trim().toLowerCase();
    const navMatches = [
      ...PRIMARY_NAV.map((n) => ({
        kind: "Stage",
        label: n.label,
        sub: n.stage ? `Workflow ${n.stage}` : "Overview",
        href: n.href,
      })),
      {
        kind: "Settings",
        label: "Governance & Settings",
        sub: "Audit ledger, RBAC & provenance",
        href: "/governance",
      },
    ].filter(
      (item) =>
        !q ||
        item.label.toLowerCase().includes(q) ||
        item.sub.toLowerCase().includes(q)
    );

    const nodeMatches = (twin?.nodes || [])
      .filter(
        (n) =>
          q &&
          (n.name.toLowerCase().includes(q) ||
            n.node_id.toLowerCase().includes(q) ||
            n.city.toLowerCase().includes(q))
      )
      .slice(0, 5)
      .map((n) => ({
        kind: "Twin Node",
        label: `${n.node_id} · ${n.name}`,
        sub: `${n.city}, ${n.country}`,
        href: "/simulator",
      }));

    return [...navMatches, ...nodeMatches];
  }, [paletteQuery, twin]);

  return (
    <div
      className="relative min-h-screen flex bg-[#02050A] text-slate-100"
      style={{
        fontFamily:
          'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
      }}
    >
      {/* Subtle top atmospheric backdrop matching landing page */}
      <div className="pointer-events-none fixed inset-x-0 top-0 z-0 h-[380px] overflow-hidden">
        <div
          className="absolute inset-0 bg-cover bg-center bg-no-repeat opacity-25"
          style={{ backgroundImage: "url('/images/astra-hero-bg.jpg')" }}
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(180deg, rgba(2,5,10,0.4) 0%, rgba(2,5,10,0.8) 65%, #02050A 100%)",
          }}
        />
      </div>

      {/* Mobile Sidebar Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Persistent Left Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-white/[0.08] bg-[#040812]/95 backdrop-blur-xl transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand */}
        <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-4">
          <Link href="/" className="group flex flex-col">
            <span className="text-base font-medium tracking-[0.34em] text-white transition-opacity group-hover:opacity-85">
              ASTRA
            </span>
            <span className="mt-1 font-mono text-[10px] uppercase tracking-[0.14em] text-slate-400">
              Supply Chain OS
            </span>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-white/[0.06] hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        {/* Primary 6-Section Navigation */}
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Primary">
          {PRIMARY_NAV.map((item, idx) => {
            const Icon = item.icon;
            const active =
              pathname === item.href || Boolean(item.aliases?.includes(pathname));
            return (
              <React.Fragment key={item.href}>
                {idx === 1 && (
                  <div className="px-3 pb-1.5 pt-4 text-[11px] font-medium text-slate-500">
                    Merchant workflow
                  </div>
                )}
                <Link
                  href={item.href}
                  prefetch={item.href === "/my-data" ? false : undefined}
                  onClick={() => setMobileOpen(false)}
                  className={cn(
                    "group flex items-center justify-between rounded-xl px-3 py-2.5 text-xs font-medium transition-colors",
                    active
                      ? "border border-white/[0.1] bg-white/[0.08] text-white"
                      : "border border-transparent text-slate-400 hover:bg-white/[0.04] hover:text-slate-100"
                  )}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon
                      className={cn(
                        "h-4 w-4 transition-colors",
                        active ? "text-sky-400" : "text-slate-400 group-hover:text-slate-200"
                      )}
                      strokeWidth={1.5}
                    />
                    <span>{item.label}</span>
                  </span>
                  {item.stage && (
                    <span className="font-mono text-[10px] text-slate-500">
                      {item.stage}
                    </span>
                  )}
                </Link>
              </React.Fragment>
            );
          })}
        </nav>

        {/* Compact Sidebar Footer + Governance Shield Icon */}
        <div className="border-t border-white/[0.07] p-3 space-y-3">
          <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-black/30 px-3 py-2 text-[11px]">
            <div className="flex items-center gap-2">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  health?.status === "healthy" ? "bg-emerald-400" : "bg-amber-400"
                )}
              />
              <span className="text-slate-300">
                {health?.status === "healthy" ? "API connected" : "Connecting"}
              </span>
            </div>
            <Link
              href="/governance"
              onClick={() => setMobileOpen(false)}
              title="Governance & Settings"
              aria-label="Governance & Settings"
              className={cn(
                "rounded-lg p-1.5 transition-colors",
                pathname === "/governance"
                  ? "bg-sky-400/15 text-sky-300"
                  : "text-slate-400 hover:bg-white/[0.06] hover:text-white"
              )}
            >
              <ShieldCheck className="h-4 w-4" strokeWidth={1.5} />
            </Link>
          </div>

          {user ? (
            <div className="flex items-center justify-between gap-2 px-1">
              <div className="flex min-w-0 items-center gap-2 text-xs text-slate-300">
                <UserCircle2 className="h-4 w-4 shrink-0 text-emerald-400" strokeWidth={1.5} />
                <div className="min-w-0">
                  <div className="truncate font-medium text-white">{user.full_name}</div>
                  <div className="truncate text-[10px] text-slate-400">{user.organization}</div>
                </div>
              </div>
              <button
                type="button"
                onClick={onLogout}
                title="Sign out"
                aria-label="Sign out"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.06] hover:text-white"
              >
                <LogOut className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
          ) : (
            <div className="flex items-center justify-between gap-2 px-1 text-xs">
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 text-slate-400 hover:text-white"
              >
                <LogIn className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span>Sign in</span>
              </Link>
              <span className="font-mono text-[10px] text-amber-400">
                Auth required
              </span>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        {/* Top Breadcrumb & Shared Context Bar */}
        <header className="sticky top-0 z-30 border-b border-white/[0.07] bg-[#02050A]/80 backdrop-blur-xl">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-5 py-3 sm:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-white/[0.08] bg-white/[0.04] p-1.5 text-slate-300 lg:hidden"
                aria-label="Open navigation"
              >
                <Menu className="h-4 w-4" strokeWidth={1.5} />
              </button>

              <div className="flex items-center gap-1.5 text-xs">
                <Link href="/" className="text-slate-400 hover:text-white">
                  ASTRA
                </Link>
                <ChevronRight className="h-3.5 w-3.5 text-slate-600" strokeWidth={1.5} />
                <span className="font-medium text-white">{currentSection}</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => setPaletteOpen(true)}
                className="inline-flex items-center gap-2 rounded-lg border border-white/[0.08] bg-white/[0.04] px-3 py-1.5 text-xs text-slate-300 transition-colors hover:bg-white/[0.08]"
              >
                <Search className="h-3.5 w-3.5 text-slate-400" strokeWidth={1.5} />
                <span className="hidden sm:inline">Jump</span>
                <kbd className="rounded border border-white/[0.1] bg-black/40 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
                  Ctrl K
                </kbd>
              </button>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 py-7 sm:px-8">
          {children}
        </main>
      </div>

      {/* Command Palette Modal */}
      {paletteOpen && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/70 px-4 pt-24 backdrop-blur-sm"
          onClick={() => setPaletteOpen(false)}
        >
          <div
            className="w-full max-w-lg overflow-hidden rounded-2xl border border-white/[0.1] bg-[#040812] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center gap-2.5 border-b border-white/[0.08] px-4 py-3">
              <Search className="h-4 w-4 text-slate-400" strokeWidth={1.5} />
              <input
                type="text"
                autoFocus
                value={paletteQuery}
                onChange={(e) => setPaletteQuery(e.target.value)}
                placeholder="Jump to stage, governance, or twin node"
                className="w-full bg-transparent text-sm text-white placeholder:text-slate-500 focus:outline-none"
              />
            </div>
            <div className="max-h-72 overflow-y-auto p-2">
              {paletteResults.map((res, i) => (
                <button
                  key={`${res.href}-${i}`}
                  type="button"
                  onClick={() => {
                    setPaletteOpen(false);
                    setPaletteQuery("");
                    router.push(res.href);
                  }}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-xs transition-colors hover:bg-white/[0.06]"
                >
                  <div>
                    <div className="font-medium text-slate-100">{res.label}</div>
                    <div className="text-[11px] text-slate-400">{res.sub}</div>
                  </div>
                  <span className="font-mono text-[10px] text-slate-500">
                    {res.kind}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isAuthRoute = pathname === "/login" || pathname === "/signup";
  const isStandaloneRoute = isAuthRoute || pathname === "/";

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const pathnameRef = useRef(pathname);
  pathnameRef.current = pathname;

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onUnauthorized = () => {
      clearStoredAuthSession();
      setUser(null);
      setAuthChecked(true);
      if (!isStandaloneRoute) {
        router.replace(`/login?next=${encodeURIComponent(pathnameRef.current)}`);
      }
    };
    window.addEventListener("astra:unauthorized", onUnauthorized);
    return () => window.removeEventListener("astra:unauthorized", onUnauthorized);
  }, [isStandaloneRoute, router]);

  useEffect(() => {
    if (isStandaloneRoute || health) return;
    let active = true;
    api
      .health()
      .then((res) => {
        if (active) setHealth(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [isStandaloneRoute, health]);

  useEffect(() => {
    if (isStandaloneRoute) {
      if (isAuthRoute && user) {
        setUser(null);
      }
      setAuthChecked(true);
      return;
    }

    const cachedUser = getStoredAuthUser();
    if (cachedUser && !user) {
      setUser(cachedUser);
      setAuthChecked(true);
    }

    if (user) {
      setAuthChecked(true);
      return;
    }

    let active = true;
    if (!cachedUser) {
      setAuthChecked(false);
    }
    api
      .session()
      .then((res) => {
        if (!active) return;
        if (res.authenticated && res.user) {
          setStoredAuthSession(res.user);
          setUser(res.user);
          setAuthChecked(true);
        } else {
          clearStoredAuthSession();
          setUser(null);
          setAuthChecked(true);
          router.replace(`/login?next=${encodeURIComponent(pathnameRef.current)}`);
        }
      })
      .catch(() => {
        if (!active) return;
        if (!cachedUser) {
          setUser(null);
          setAuthChecked(true);
          router.replace(`/login?next=${encodeURIComponent(pathnameRef.current)}`);
        }
      });
    return () => {
      active = false;
    };
  }, [isStandaloneRoute, isAuthRoute, user, router]);

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    clearStoredAuthSession();
    setUser(null);
    router.push("/login");
  };

  if (isStandaloneRoute) {
    return <DrawerProvider>{children}</DrawerProvider>;
  }

  if (!authChecked || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#02050A] px-6 text-slate-200">
        <div className="w-full max-w-sm rounded-2xl border border-white/[0.08] bg-[#040812] p-6 text-center shadow-2xl">
          <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-xl border border-sky-400/30 bg-sky-400/10 font-mono text-sm font-bold text-sky-300">
            A
          </div>
          <h2 className="text-sm font-semibold text-white">
            {!authChecked
              ? "Verifying operator session..."
              : "Authentication required"}
          </h2>
          <p className="mt-1.5 text-xs text-slate-400">
            {!authChecked
              ? "Checking access to ASTRA workspace and risk models."
              : "Redirecting to sign in so authenticated operators can access ASTRA."}
          </p>
          {authChecked && !user && (
            <div className="mt-4 flex justify-center gap-2">
              <Link
                href={`/login?next=${encodeURIComponent(pathname)}`}
                className="rounded-lg bg-white px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-100"
              >
                Sign In
              </Link>
              <Link
                href="/signup"
                className="rounded-lg border border-white/15 px-4 py-2 text-xs font-medium text-slate-200 hover:bg-white/[0.06]"
              >
                Sign Up
              </Link>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <DrawerProvider>
      <IntelligenceProvider>
        <WorkspaceShell
          pathname={pathname}
          health={health}
          user={user}
          onLogout={handleLogout}
        >
          {children}
        </WorkspaceShell>
      </IntelligenceProvider>
    </DrawerProvider>
  );
}
