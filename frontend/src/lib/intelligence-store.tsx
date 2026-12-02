"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  api,
  CascadeSimulationResponse,
  DatasetCatalogItem,
  EdaSummaryResponse,
  IntelligenceCatalogResponse,
  NetworkTwinResponse,
} from "@/lib/api";

export interface StagedScenarioEntity {
  entityType: "NODE" | "LANE" | "REGION" | "HAZARD";
  id: string;
  label: string;
  region?: string;
  suggestedCategory?: string;
  suggestedDelayHours?: number;
  suggestedRadiusKm?: number;
  suggestedSeverity?: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  sourceDatasetId?: string;
  stagedAtUtc: string;
}

export interface ScenarioHistoryEntry {
  runId: string;
  label: string;
  createdAtUtc: string;
  params: {
    nodeIds: string[];
    laneIds: string[];
    delayHours: number;
    radiusKm: number;
    category: string;
    severity: string;
    preferredProfile: string;
    inventoryBufferPct: number;
    affectedCapacityPct: number;
  };
  result: CascadeSimulationResponse;
}

export interface WorkflowContextState {
  selectedBusiness: string | null;
  selectedLocation: string | null;
  selectedProduct: string | null;
  selectedSupplierId: string | null;
  timeRange: "7d" | "30d" | "90d" | "all";
}

interface IntelligenceContextValue {
  catalog: IntelligenceCatalogResponse | null;
  eda: EdaSummaryResponse | null;
  twin: NetworkTwinResponse | null;
  loading: boolean;
  error: string | null;
  refreshIntelligence: () => void;

  /** Shared merchant workflow context preserved across all 6 stages */
  workflowContext: WorkflowContextState;
  updateWorkflowContext: (patch: Partial<WorkflowContextState>) => void;

  /** Datasets activated in the Intelligence Layer for Scenario Lab consumption */
  activeDatasetIds: string[];
  toggleDatasetActive: (datasetId: string) => void;
  activeDatasets: DatasetCatalogItem[];

  /** Cross-module entity handoff: Data Explorer -> Intelligence Layer -> Scenario Lab */
  stagedEntity: StagedScenarioEntity | null;
  stageEntityForScenario: (entity: Omit<StagedScenarioEntity, "stagedAtUtc">) => void;
  clearStagedEntity: () => void;

  /** Simulation history & feedback loop: Scenario Lab -> Intelligence Layer -> Data Explorer */
  scenarioHistory: ScenarioHistoryEntry[];
  recordSimulationRun: (entry: ScenarioHistoryEntry) => void;
  clearScenarioHistory: () => void;
  latestSimulation: ScenarioHistoryEntry | null;
}

const IntelligenceContext = createContext<IntelligenceContextValue | null>(null);

const STORAGE_KEY_STAGED = "astra_intel_staged_entity_v1";
const STORAGE_KEY_ACTIVE_DS = "astra_intel_active_datasets_v1";
const STORAGE_KEY_WORKFLOW = "astra_workflow_context_v1";

const DEFAULT_WORKFLOW_CONTEXT: WorkflowContextState = {
  selectedBusiness: "Global Electronics Ops",
  selectedLocation: null,
  selectedProduct: null,
  selectedSupplierId: null,
  timeRange: "30d",
};

export function useIntelligenceLayer() {
  const ctx = useContext(IntelligenceContext);
  if (!ctx) {
    throw new Error("useIntelligenceLayer must be used within IntelligenceProvider");
  }
  return ctx;
}

export function IntelligenceProvider({ children }: { children: React.ReactNode }) {
  const [catalog, setCatalog] = useState<IntelligenceCatalogResponse | null>(null);
  const [eda, setEda] = useState<EdaSummaryResponse | null>(null);
  const [twin, setTwin] = useState<NetworkTwinResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeDatasetIds, setActiveDatasetIds] = useState<string[]>([]);
  const [stagedEntity, setStagedEntity] = useState<StagedScenarioEntity | null>(null);
  const [scenarioHistory, setScenarioHistory] = useState<ScenarioHistoryEntry[]>([]);
  const [workflowContext, setWorkflowContext] = useState<WorkflowContextState>(
    DEFAULT_WORKFLOW_CONTEXT
  );

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const savedStaged = window.sessionStorage.getItem(STORAGE_KEY_STAGED);
      if (savedStaged) {
        setStagedEntity(JSON.parse(savedStaged) as StagedScenarioEntity);
      }
      const savedDs = window.sessionStorage.getItem(STORAGE_KEY_ACTIVE_DS);
      if (savedDs) {
        setActiveDatasetIds(JSON.parse(savedDs) as string[]);
      }
      const savedWf = window.sessionStorage.getItem(STORAGE_KEY_WORKFLOW);
      if (savedWf) {
        setWorkflowContext({
          ...DEFAULT_WORKFLOW_CONTEXT,
          ...(JSON.parse(savedWf) as Partial<WorkflowContextState>),
        });
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const updateWorkflowContext = useCallback((patch: Partial<WorkflowContextState>) => {
    setWorkflowContext((prev) => {
      const next = { ...prev, ...patch };
      if (typeof window !== "undefined") {
        try {
          window.sessionStorage.setItem(STORAGE_KEY_WORKFLOW, JSON.stringify(next));
        } catch {
          // ignore
        }
      }
      return next;
    });
  }, []);

  const refreshIntelligence = useCallback(() => {
    setLoading(true);
    setError(null);
    Promise.all([
      api.intelligenceCatalog(),
      api.edaSummary(100),
      api.networkTwin(),
    ])
      .then(([catRes, edaRes, twinRes]) => {
        setCatalog(catRes);
        setEda(edaRes);
        setTwin(twinRes);
        setActiveDatasetIds((prev) => {
          if (prev.length > 0) return prev;
          return catRes.datasets
            .filter((d) => d.availability === "ACTIVE")
            .map((d) => d.dataset_id);
        });
      })
      .catch((err: Error) => {
        setError(err.message || "Failed to load ASTRA Intelligence Layer");
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    refreshIntelligence();
  }, [refreshIntelligence]);

  const toggleDatasetActive = useCallback((datasetId: string) => {
    setActiveDatasetIds((prev) => {
      const next = prev.includes(datasetId)
        ? prev.filter((id) => id !== datasetId)
        : [...prev, datasetId];
      if (typeof window !== "undefined") {
        try {
          window.sessionStorage.setItem(STORAGE_KEY_ACTIVE_DS, JSON.stringify(next));
        } catch {
          // ignore
        }
      }
      return next;
    });
  }, []);

  const stageEntityForScenario = useCallback(
    (entity: Omit<StagedScenarioEntity, "stagedAtUtc">) => {
      const full: StagedScenarioEntity = {
        ...entity,
        stagedAtUtc: new Date().toISOString(),
      };
      setStagedEntity(full);
      if (typeof window !== "undefined") {
        try {
          window.sessionStorage.setItem(STORAGE_KEY_STAGED, JSON.stringify(full));
        } catch {
          // ignore
        }
      }
    },
    []
  );

  const clearStagedEntity = useCallback(() => {
    setStagedEntity(null);
    if (typeof window !== "undefined") {
      try {
        window.sessionStorage.removeItem(STORAGE_KEY_STAGED);
      } catch {
        // ignore
      }
    }
  }, []);

  const recordSimulationRun = useCallback((entry: ScenarioHistoryEntry) => {
    setScenarioHistory((prev) => [entry, ...prev].slice(0, 12));
  }, []);

  const clearScenarioHistory = useCallback(() => {
    setScenarioHistory([]);
  }, []);

  const activeDatasets = useMemo(() => {
    if (!catalog) return [];
    const set = new Set(activeDatasetIds);
    return catalog.datasets.filter(
      (d) => d.availability === "ACTIVE" && set.has(d.dataset_id)
    );
  }, [catalog, activeDatasetIds]);

  const latestSimulation = scenarioHistory[0] ?? null;

  const value = useMemo<IntelligenceContextValue>(
    () => ({
      catalog,
      eda,
      twin,
      loading,
      error,
      refreshIntelligence,
      workflowContext,
      updateWorkflowContext,
      activeDatasetIds,
      toggleDatasetActive,
      activeDatasets,
      stagedEntity,
      stageEntityForScenario,
      clearStagedEntity,
      scenarioHistory,
      recordSimulationRun,
      clearScenarioHistory,
      latestSimulation,
    }),
    [
      catalog,
      eda,
      twin,
      loading,
      error,
      refreshIntelligence,
      workflowContext,
      updateWorkflowContext,
      activeDatasetIds,
      toggleDatasetActive,
      activeDatasets,
      stagedEntity,
      stageEntityForScenario,
      clearStagedEntity,
      scenarioHistory,
      recordSimulationRun,
      clearScenarioHistory,
      latestSimulation,
    ]
  );

  return (
    <IntelligenceContext.Provider value={value}>
      {children}
    </IntelligenceContext.Provider>
  );
}
