"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import { usePathname } from "next/navigation";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

interface DrawerState {
  open: boolean;
  title: string;
  subtitle?: string;
  content: React.ReactNode | null;
}

interface DrawerContextValue {
  openDrawer: (opts: {
    title: string;
    subtitle?: string;
    content: React.ReactNode;
  }) => void;
  closeDrawer: () => void;
}

const DrawerContext = createContext<DrawerContextValue | null>(null);

export function useDetailDrawer() {
  const ctx = useContext(DrawerContext);
  if (!ctx) {
    throw new Error("useDetailDrawer must be used inside DrawerProvider");
  }
  return ctx;
}

export function DrawerProvider({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isAerospaceDark =
    pathname !== "/" && pathname !== "/login" && pathname !== "/signup";
  const [state, setState] = useState<DrawerState>({
    open: false,
    title: "",
    subtitle: undefined,
    content: null,
  });

  const openDrawer = useCallback(
    (opts: { title: string; subtitle?: string; content: React.ReactNode }) => {
      setState({
        open: true,
        title: opts.title,
        subtitle: opts.subtitle,
        content: opts.content,
      });
    },
    []
  );

  const closeDrawer = useCallback(() => {
    setState((prev) => ({ ...prev, open: false }));
  }, []);

  return (
    <DrawerContext.Provider value={{ openDrawer, closeDrawer }}>
      {children}
      {state.open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div
            className={cn(
              "fixed inset-0 backdrop-blur-[2px] transition-opacity",
              isAerospaceDark ? "bg-black/60" : "bg-slate-900/25"
            )}
            onClick={closeDrawer}
          />
          <aside
            className={cn(
              "relative z-10 flex h-full w-full max-w-lg flex-col border-l shadow-2xl",
              isAerospaceDark
                ? "border-slate-800 bg-astra-panel text-slate-200"
                : "border-astra-line bg-white text-astra-text"
            )}
          >
            <div
              className={cn(
                "flex items-start justify-between border-b px-6 py-5",
                isAerospaceDark ? "border-slate-800/80" : "border-astra-line"
              )}
            >
              <div>
                <h2
                  className={cn(
                    "text-base font-semibold",
                    isAerospaceDark ? "text-slate-100" : "text-astra-ink"
                  )}
                >
                  {state.title}
                </h2>
                {state.subtitle && (
                  <p
                    className={cn(
                      "mt-0.5 text-xs",
                      isAerospaceDark ? "text-slate-400" : "text-astra-muted"
                    )}
                  >
                    {state.subtitle}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={closeDrawer}
                aria-label="Close detail drawer"
                className={cn(
                  "rounded-lg p-1.5 transition-colors",
                  isAerospaceDark
                    ? "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                    : "text-astra-muted hover:bg-astra-subtle hover:text-astra-ink"
                )}
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-6 py-5">{state.content}</div>
          </aside>
        </div>
      )}
    </DrawerContext.Provider>
  );
}
