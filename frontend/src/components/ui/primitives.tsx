import React from "react";
import { cn } from "@/lib/utils";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-white/[0.09] bg-[#040812]/85 text-slate-200 shadow-[0_20px_60px_-20px_rgba(0,0,0,0.75)] backdrop-blur-xl",
        className
      )}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "border-b border-white/[0.07] bg-[#070C18]/90 px-5 py-4",
        className
      )}
    >
      {children}
    </div>
  );
}

export function CardTitle({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <h3
      className={cn(
        "text-sm font-medium tracking-tight text-white",
        className
      )}
    >
      {children}
    </h3>
  );
}

export function CardContent({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return <div className={cn("p-5", className)}>{children}</div>;
}

export function Badge({
  variant = "slate",
  className,
  children,
}: {
  variant?: "blue" | "emerald" | "amber" | "red" | "slate";
  className?: string;
  children: React.ReactNode;
}) {
  const styles: Record<string, string> = {
    blue: "border-sky-400/25 bg-sky-400/10 text-sky-300",
    emerald: "border-emerald-500/25 bg-emerald-500/10 text-emerald-300",
    amber: "border-amber-400/25 bg-amber-400/10 text-amber-300",
    red: "border-rose-500/25 bg-rose-500/10 text-rose-300",
    slate: "border-white/[0.08] bg-white/[0.04] text-slate-300",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn("animate-pulse rounded-md bg-white/[0.07]", className)}
    />
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-2xl border border-rose-500/25 bg-rose-950/25 px-4 py-3 text-sm text-rose-200">
      <div>
        <span className="font-medium text-rose-100">API connection notice: </span>
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-xl border border-rose-400/25 bg-rose-500/10 px-3 py-1 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
        >
          Retry
        </button>
      )}
    </div>
  );
}
