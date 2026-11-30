"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import { X } from "lucide-react";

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
            className="fixed inset-0 bg-slate-900/25 backdrop-blur-[2px] transition-opacity"
            onClick={closeDrawer}
          />
          <aside className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-astra-line bg-white shadow-2xl">
            <div className="flex items-start justify-between border-b border-astra-line px-6 py-5">
              <div>
                <h2 className="text-base font-semibold text-astra-ink">
                  {state.title}
                </h2>
                {state.subtitle && (
                  <p className="mt-0.5 text-xs text-astra-muted">{state.subtitle}</p>
                )}
              </div>
              <button
                type="button"
                onClick={closeDrawer}
                aria-label="Close detail drawer"
                className="rounded-lg p-1.5 text-astra-muted hover:bg-astra-subtle hover:text-astra-ink"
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
