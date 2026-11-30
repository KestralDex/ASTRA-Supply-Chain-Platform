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
        "rounded-[10px] border border-astra-line bg-astra-card shadow-[0_1px_3px_rgba(15,23,42,0.04)] transition-shadow hover:shadow-[0_4px_12px_rgba(15,23,42,0.06)]",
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
    <div className={cn("border-b border-slate-100 px-5 py-4", className)}>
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
        "text-sm font-semibold tracking-tight text-astra-ink",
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
    blue: "bg-astra-accentBg text-astra-accent border-blue-200",
    emerald: "bg-astra-emeraldBg text-astra-emerald border-emerald-200",
    amber: "bg-astra-amberBg text-astra-amber border-amber-200",
    red: "bg-astra-redBg text-astra-red border-red-200",
    slate: "bg-astra-subtle text-slate-600 border-astra-line",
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
      className={cn("animate-pulse rounded-md bg-slate-200/70", className)}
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
    <div className="flex items-center justify-between gap-4 rounded-[10px] border border-red-200 bg-astra-redBg px-4 py-3 text-sm text-astra-red">
      <div>
        <span className="font-semibold">API Connection Notice: </span>
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-md border border-red-300 bg-white px-3 py-1 text-xs font-medium text-astra-red hover:bg-red-50"
        >
          Retry
        </button>
      )}
    </div>
  );
}
