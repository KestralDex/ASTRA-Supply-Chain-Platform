"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import {
  ArrowDown,
  ArrowUp,
  ChevronLeft,
  ChevronRight,
  Columns3,
  Database,
  EyeOff,
  Filter,
  GitBranch,
  Globe2,
  Lock,
  RefreshCw,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import {
  api,
  ExplorerAggregateResponse,
  ExplorerDatasetProfile,
  ExplorerGeoFeature,
  ExplorerRecordsResponse,
  ExplorerRelationship,
  ExplorerSnapshotResponse,
} from "@/lib/api";
import { cn } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  StatusBadge,
} from "@/components/astra/AstraPrimitives";
import { useDetailDrawer } from "@/components/DrawerContext";

const ExplorerArcGisMap = dynamic(
  () =>
    import("@/components/astra/ExplorerArcGisMap").then(
      (m) => m.ExplorerArcGisMap
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[360px] items-center justify-center rounded-xl border border-white/[0.07] bg-[#050A14] text-xs text-slate-400">
        Loading geospatial map module...
      </div>
    ),
  }
);

type AggMode = "count" | "sum" | "avg" | "min" | "max";
type ChartKind = "Bar" | "Line" | "Pie" | "Scatter";

const ORIGIN_TONE: Record<
  string,
  "teal" | "cyan" | "amber" | "slate" | "violet"
> = {
  MERCHANT: "teal",
  EXTERNAL: "cyan",
  DEMONSTRATION: "amber",
  UNCLASSIFIED: "slate",
};

const STATUS_TONE: Record<
  string,
  "teal" | "cyan" | "amber" | "crimson" | "slate"
> = {
  VERIFIED: "teal",
  DERIVED: "cyan",
  ESTIMATED: "amber",
  SYNTHETIC: "amber",
  UNAVAILABLE: "slate",
};

const PIE_COLORS = ["#38bdf8", "#34d399", "#fbbf24", "#a78bfa", "#fb7185", "#22d3ee"];

const GEO_TABS = [
  "All",
  "Facilities",
  "Suppliers",
  "Warehouses",
  "Ports",
  "Airports",
  "Transport",
  "Trade",
  "Disruptions",
];

function ConnectDataForm({
  onUploaded,
  onRefresh,
}: {
  onUploaded: (datasetId: string) => void;
  onRefresh: () => Promise<void>;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [entityType, setEntityType] = useState("auto");
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("");
  const [licence, setLicence] = useState("MERCHANT_OWNED");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    dataset_id: string;
    entity_type: string;
    rows_received: number;
    rows_inserted: number;
    rows_deduplicated: number;
    sync_id: string;
  } | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a .csv file to upload.");
      return;
    }
    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.uploadExplorerCsv({
        file,
        title: title.trim() || undefined,
        entity_type: entityType,
        source: source.trim() || undefined,
        licence: licence.trim() || undefined,
      });
      setResult(res);
      await onRefresh();
      onUploaded(res.dataset_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV upload failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-4 text-xs text-slate-300">
      <p className="leading-relaxed">
        Upload a merchant CSV to ingest through ASTRA&apos;s{" "}
        <span className="font-mono text-sky-300">
          raw → validate → normalise → database
        </span>{" "}
        pipeline. Re-importing identical rows is automatically deduplicated, and
        sensitive PII columns are redacted.
      </p>

      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label className="mb-1 block text-[11px] text-slate-400">
            CSV file (.csv)
          </label>
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="w-full rounded-lg border border-white/[0.1] bg-[#070C18] px-3 py-2 text-xs text-slate-200 file:mr-3 file:rounded file:border-0 file:bg-sky-500/20 file:px-2.5 file:py-1 file:text-[11px] file:text-sky-300"
          />
        </div>

        <div>
          <label className="mb-1 block text-[11px] text-slate-400">
            Merchant entity category (priority order)
          </label>
          <select
            value={entityType}
            onChange={(e) => setEntityType(e.target.value)}
            className="w-full rounded-lg border border-white/[0.1] bg-[#070C18] px-3 py-2 text-xs text-slate-200 focus:border-sky-400/50 focus:outline-none"
          >
            <option value="auto">Auto-detect from filename &amp; columns</option>
            <option value="orders">1. Orders</option>
            <option value="products">2. Products</option>
            <option value="suppliers">3. Suppliers</option>
            <option value="inventory">4. Inventory</option>
            <option value="purchase_orders">5. Purchase Orders</option>
            <option value="shipments">6. Shipments</option>
            <option value="facilities">7. Facilities</option>
            <option value="other">8. Other Merchant Data</option>
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-[11px] text-slate-400">
              Dataset title (optional)
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Q4 Merchant Orders"
              className="w-full rounded-lg border border-white/[0.1] bg-[#070C18] px-3 py-1.5 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-slate-400">
              Source system (optional)
            </label>
            <input
              type="text"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder="e.g. NetSuite ERP"
              className="w-full rounded-lg border border-white/[0.1] bg-[#070C18] px-3 py-1.5 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-[11px] text-slate-400">
            Licence / Classification
          </label>
          <input
            type="text"
            value={licence}
            onChange={(e) => setLicence(e.target.value)}
            className="w-full rounded-lg border border-white/[0.1] bg-[#070C18] px-3 py-1.5 text-xs text-slate-200 focus:outline-none"
          />
        </div>

        {error && (
          <div className="rounded-lg border border-rose-400/30 bg-rose-400/10 p-2.5 text-[11px] text-rose-200">
            {error}
          </div>
        )}

        {result && (
          <div className="rounded-lg border border-emerald-400/30 bg-emerald-400/10 p-3 text-[11px] text-emerald-200">
            <div className="font-semibold">
              Ingested {result.dataset_id} ({result.entity_type})
            </div>
            <div className="mt-1 font-mono text-[10px]">
              Sync {result.sync_id} · Received: {result.rows_received} ·
              Inserted: {result.rows_inserted} · Deduplicated:{" "}
              {result.rows_deduplicated}
            </div>
          </div>
        )}

        <div className="flex items-center gap-2 pt-1">
          <button
            type="submit"
            disabled={uploading}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-400 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-300 disabled:opacity-50"
          >
            {uploading ? "Ingesting..." : "Upload & Ingest CSV"}
          </button>
          <button
            type="button"
            onClick={() => void onRefresh()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.1] bg-white/[0.04] px-3 py-2 text-xs text-slate-200 hover:bg-white/[0.08]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </form>
    </div>
  );
}

export default function DataExplorerPage() {
  const router = useRouter();
  const { openDrawer } = useDetailDrawer();
  const analyticsRef = useRef<HTMLDivElement | null>(null);

  const [snapshot, setSnapshot] = useState<ExplorerSnapshotResponse | null>(null);
  const [snapshotLoading, setSnapshotLoading] = useState(true);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);

  // Global & sidebar filters
  const [globalSearch, setGlobalSearch] = useState("");
  const [sidebarSearch, setSidebarSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [qualityFilter, setQualityFilter] = useState("ALL");
  const [selectedDatasetId, setSelectedDatasetId] = useState<string | null>(null);

  // Records table state
  const [recordSearch, setRecordSearch] = useState("");
  const [showDateInputs, setShowDateInputs] = useState(false);
  const [showColumnMenu, setShowColumnMenu] = useState(false);
  const [hiddenCols, setHiddenCols] = useState<Record<string, boolean>>({});
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [columnFilters, setColumnFilters] = useState<Record<string, string>>({});
  const [page, setPage] = useState(1);
  const [pageSize] = useState(25);
  const [sortCol, setSortCol] = useState<string | null>(null);
  const [sortDesc, setSortDesc] = useState(false);
  const [recordsData, setRecordsData] = useState<ExplorerRecordsResponse | null>(null);
  const [recordsLoading, setRecordsLoading] = useState(false);
  const [recordsError, setRecordsError] = useState<string | null>(null);

  // Visual Analytics state
  const [aggDimension, setAggDimension] = useState("");
  const [aggMode, setAggMode] = useState<AggMode>("count");
  const [aggMeasure, setAggMeasure] = useState("");
  const [chartKind, setChartKind] = useState<ChartKind>("Bar");
  const [aggData, setAggData] = useState<ExplorerAggregateResponse | null>(null);
  const [trendData, setTrendData] = useState<ExplorerAggregateResponse | null>(null);
  const [aggLoading, setAggLoading] = useState(false);

  // Geo & Relationship selection
  const [geoTab, setGeoTab] = useState("All");
  const [selectedGeo, setSelectedGeo] = useState<ExplorerGeoFeature | null>(null);
  const [selectedRel, setSelectedRel] = useState<ExplorerRelationship | null>(null);

  const loadSnapshot = useCallback(async () => {
    setSnapshotLoading(true);
    setSnapshotError(null);
    try {
      const data = await api.explorerSnapshot();
      setSnapshot(data);
      setSelectedDatasetId((prev) =>
        prev && data.datasets.some((d) => d.id === prev)
          ? prev
          : data.datasets[0]?.id ?? null
      );
    } catch (err) {
      setSnapshotError(
        err instanceof Error ? err.message : "Failed to load explorer feed."
      );
    } finally {
      setSnapshotLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

  const sourcesList = useMemo(() => {
    if (!snapshot) return [];
    return Array.from(
      new Set(
        snapshot.datasets
          .map((d) => d.provenance.source)
          .filter((s): s is string => Boolean(s))
      )
    ).sort();
  }, [snapshot]);

  const filteredDatasets = useMemo(() => {
    if (!snapshot) return [];
    const q = (sidebarSearch || globalSearch).trim().toLowerCase();
    return snapshot.datasets.filter((ds) => {
      if (sourceFilter !== "ALL" && ds.provenance.source !== sourceFilter) {
        return false;
      }
      if (qualityFilter === "HIGH" && (ds.quality.completeness_pct ?? 0) < 95) {
        return false;
      }
      if (qualityFilter === "READY" && !ds.scenario_lab_ready) {
        return false;
      }
      if (!q) return true;
      return (
        ds.id.toLowerCase().includes(q) ||
        ds.title.toLowerCase().includes(q) ||
        (ds.provenance.source || "").toLowerCase().includes(q) ||
        ds.columns.some((c) => c.name.toLowerCase().includes(q))
      );
    });
  }, [snapshot, sidebarSearch, globalSearch, sourceFilter, qualityFilter]);

  const groupedDatasets = useMemo(() => {
    const merchant = filteredDatasets.filter((d) => d.origin === "MERCHANT");
    const demo = filteredDatasets.filter((d) => d.origin === "DEMONSTRATION");
    const market = filteredDatasets.filter(
      (d) => d.origin === "EXTERNAL" || d.origin === "UNCLASSIFIED"
    );
    return { merchant, demo, market };
  }, [filteredDatasets]);

  const selectedDataset = useMemo(
    () =>
      snapshot?.datasets.find((d) => d.id === selectedDatasetId) ??
      filteredDatasets[0] ??
      null,
    [snapshot, selectedDatasetId, filteredDatasets]
  );

  // Reset per-dataset state
  useEffect(() => {
    if (!selectedDataset) return;
    setPage(1);
    setSortCol(null);
    setSortDesc(false);
    setColumnFilters({});
    setRecordSearch("");
    setStartDate("");
    setEndDate("");
    setHiddenCols({});
    setShowColumnMenu(false);
    setAggDimension(
      selectedDataset.dimensions[0] ?? selectedDataset.columns[0]?.name ?? ""
    );
    setAggMode("count");
    setAggMeasure(selectedDataset.measures[0] ?? "");
  }, [selectedDataset?.id]);

  // Fetch paginated records
  useEffect(() => {
    if (!selectedDataset) return;
    let cancelled = false;
    setRecordsLoading(true);
    setRecordsError(null);

    api
      .explorerRecords({
        dataset: selectedDataset.id,
        page,
        size: pageSize,
        sort: sortCol,
        desc: sortDesc,
        search: recordSearch.trim() || undefined,
        start: startDate || undefined,
        end: endDate || undefined,
        filters: columnFilters,
      })
      .then((res) => {
        if (!cancelled) setRecordsData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setRecordsError(
            err instanceof Error ? err.message : "Failed to load records."
          );
        }
      })
      .finally(() => {
        if (!cancelled) setRecordsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    selectedDataset,
    page,
    pageSize,
    sortCol,
    sortDesc,
    recordSearch,
    startDate,
    endDate,
    columnFilters,
  ]);

  // Fetch primary aggregation + date trend (if a date dimension exists)
  useEffect(() => {
    if (!selectedDataset || !aggDimension) {
      setAggData(null);
      setTrendData(null);
      return;
    }
    if (aggMode !== "count" && !aggMeasure) {
      setAggData(null);
      return;
    }
    let cancelled = false;
    setAggLoading(true);

    const dateDim =
      selectedDataset.columns.find((c) => c.type === "date")?.name ?? null;

    const primaryPromise = api.explorerAggregate({
      dataset: selectedDataset.id,
      dimension: aggDimension,
      measure: aggMode === "count" ? undefined : aggMeasure,
      agg: aggMode,
      limit: 12,
      search: recordSearch.trim() || undefined,
      start: startDate || undefined,
      end: endDate || undefined,
      filters: columnFilters,
    });

    const trendPromise =
      dateDim && dateDim !== aggDimension
        ? api.explorerAggregate({
            dataset: selectedDataset.id,
            dimension: dateDim,
            measure: aggMode === "count" ? undefined : aggMeasure,
            agg: aggMode,
            limit: 16,
            search: recordSearch.trim() || undefined,
            start: startDate || undefined,
            end: endDate || undefined,
            filters: columnFilters,
          })
        : Promise.resolve(null);

    Promise.all([primaryPromise, trendPromise])
      .then(([primary, trend]) => {
        if (!cancelled) {
          setAggData(primary);
          setTrendData(trend);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAggData(null);
          setTrendData(null);
        }
      })
      .finally(() => {
        if (!cancelled) setAggLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    selectedDataset,
    aggDimension,
    aggMode,
    aggMeasure,
    recordSearch,
    startDate,
    endDate,
    columnFilters,
  ]);

  const visibleColumns = useMemo(() => {
    if (!selectedDataset) return [];
    const cols = selectedDataset.columns.filter((c) => !hiddenCols[c.name]);
    return cols.length > 0 ? cols : selectedDataset.columns.slice(0, 7);
  }, [selectedDataset, hiddenCols]);

  const datasetRelationships = useMemo(() => {
    if (!snapshot || !selectedDataset) return [];
    return snapshot.relationships.filter(
      (r) => r.from === selectedDataset.id || r.to === selectedDataset.id
    );
  }, [snapshot, selectedDataset]);

  const filteredGeo = useMemo(() => {
    if (!snapshot) return [];
    if (geoTab === "All") return snapshot.geography;
    const needle = geoTab.toLowerCase().slice(0, -1);
    return snapshot.geography.filter((g) =>
      g.dataset.toLowerCase().includes(needle)
    );
  }, [snapshot, geoTab]);

  const originBreakdown = useMemo(() => {
    const byOrigin = snapshot?.telemetry.records_by_origin ?? {};
    const merchant = byOrigin["MERCHANT"] ?? 0;
    const external = byOrigin["EXTERNAL"] ?? 0;
    const demo = byOrigin["DEMONSTRATION"] ?? 0;
    const unclassified = byOrigin["UNCLASSIFIED"] ?? 0;
    const total = Math.max(1, merchant + external + demo + unclassified);
    return {
      merchantPct: Math.round((merchant / total) * 100),
      externalPct: Math.round((external / total) * 100),
      demoPct: Math.round((demo / total) * 100),
      unclassifiedPct: Math.round((unclassified / total) * 100),
      merchant,
      external,
      demo,
      unclassified,
    };
  }, [snapshot]);

  const openConnectDrawer = () => {
    openDrawer({
      title: "Connect Merchant Data",
      subtitle: "Tenant-isolated CSV ingestion · Deduplicated & PII-redacted",
      content: (
        <ConnectDataForm
          onRefresh={loadSnapshot}
          onUploaded={(datasetId) => setSelectedDatasetId(datasetId)}
        />
      ),
    });
  };

  const openCompareDrawer = () => {
    if (!snapshot) return;
    openDrawer({
      title: "Compare Datasets",
      subtitle: `${snapshot.datasets.length} datasets profiled`,
      content: (
        <div className="space-y-2 text-xs">
          {snapshot.datasets.map((ds) => (
            <div
              key={ds.id}
              className="rounded-lg border border-white/[0.08] bg-[#070C18] p-3"
            >
              <div className="flex items-center justify-between">
                <span className="font-medium text-white">{ds.title}</span>
                <StatusBadge tone={ORIGIN_TONE[ds.origin] ?? "slate"}>
                  {ds.origin}
                </StatusBadge>
              </div>
              <div className="mt-1.5 grid grid-cols-3 gap-2 font-mono text-[11px] text-slate-400">
                <span>{ds.record_count.toLocaleString()} rows</span>
                <span>{ds.columns.length} cols</span>
                <span className="text-emerald-300">
                  {ds.quality.completeness_pct != null
                    ? `${ds.quality.completeness_pct}%`
                    : "N/A"}
                </span>
              </div>
            </div>
          ))}
        </div>
      ),
    });
  };

  const openSchemaDrawer = (ds: ExplorerDatasetProfile) => {
    openDrawer({
      title: ds.title,
      subtitle: `${ds.provenance.file} · ${ds.columns.length} visible columns`,
      content: (
        <div className="space-y-4 text-xs">
          {ds.hidden_sensitive_columns.length > 0 && (
            <div className="rounded-lg border border-amber-400/25 bg-amber-400/10 p-3 text-amber-200">
              <div className="flex items-center gap-1.5 font-medium">
                <EyeOff className="h-3.5 w-3.5" />
                Redacted PII columns ({ds.hidden_sensitive_columns.length})
              </div>
              <div className="mt-1.5 font-mono text-[11px]">
                {ds.hidden_sensitive_columns.join(", ")}
              </div>
            </div>
          )}
          <div className="space-y-1.5">
            {ds.columns.map((c) => (
              <div
                key={c.name}
                className="flex items-center justify-between rounded border border-white/[0.06] bg-white/[0.02] px-2.5 py-1.5"
              >
                <span className="font-mono text-slate-200">{c.name}</span>
                <span className="font-mono text-[11px] text-slate-400">
                  {c.type} · {c.missing} missing
                </span>
              </div>
            ))}
          </div>
        </div>
      ),
    });
  };

  const toggleSort = (col: string) => {
    setPage(1);
    if (sortCol === col) {
      setSortDesc((prev) => !prev);
    } else {
      setSortCol(col);
      setSortDesc(false);
    }
  };

  const totalPages = recordsData
    ? Math.max(1, Math.ceil(recordsData.total / recordsData.size))
    : 1;

  const activeFilterEntries = Object.entries(columnFilters).filter(
    ([, v]) => v !== ""
  );

  const toggleCrossFilter = (label?: string) => {
    if (!label || label === "(missing)" || !aggDimension) return;
    setPage(1);
    setColumnFilters((prev) => {
      if (prev[aggDimension] === label) {
        const next = { ...prev };
        delete next[aggDimension];
        return next;
      }
      return { ...prev, [aggDimension]: label };
    });
  };

  return (
    <div className="space-y-5 pb-10">
      {/* 1. Hero Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.07] pb-5">
        <div className="max-w-2xl">
          <div className="font-mono text-[10px] tracking-[0.18em] text-slate-400 uppercase">
            MY DATA / DATA EXPLORER
          </div>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-white">
            Explore the data behind every supply-chain decision.
          </h1>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">
            Unify your merchant operations and global market intelligence.
            Discover relationships, investigate patterns and understand the data
            driving ASTRA&apos;s predictions.
          </p>
        </div>

        <div className="flex flex-col items-end gap-2">
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-500" />
              <input
                type="text"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search datasets, columns, sources"
                className="w-64 rounded-lg border border-white/[0.1] bg-[#070C18] py-2 pl-8 pr-3 text-xs text-slate-200 placeholder:text-slate-500 focus:border-sky-400/50 focus:outline-none"
              />
            </div>
            <button
              type="button"
              onClick={openConnectDrawer}
              className="rounded-lg bg-white px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-slate-200"
            >
              Connect data
            </button>
          </div>
          <div className="text-[11px] text-slate-400">
            Active source:{" "}
            <span className="font-mono text-slate-200">
              {selectedDataset?.provenance.source ||
                selectedDataset?.id ||
                "Local feed"}
            </span>{" "}
            · Last sync:{" "}
            <span className="font-mono text-slate-300">
              {snapshot?.telemetry.last_sync || "Awaiting sync"}
            </span>
          </div>
        </div>
      </div>

      {snapshotError && (
        <AerospaceErrorBanner
          message={snapshotError}
          onRetry={() => void loadSnapshot()}
        />
      )}

      {/* 2. 6-Column Telemetry Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 p-3.5">
          <div className="text-[11px] text-slate-400">Available datasets</div>
          <div className="mt-1 font-mono text-xl font-semibold text-white">
            {snapshotLoading ? "—" : snapshot?.telemetry.datasets ?? 0}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            Indexed from local feed
          </div>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 p-3.5">
          <div className="text-[11px] text-slate-400">Total records</div>
          <div className="mt-1 font-mono text-xl font-semibold text-white">
            {snapshotLoading
              ? "—"
              : (snapshot?.telemetry.records ?? 0).toLocaleString()}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            Across all loaded CSVs
          </div>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 p-3.5">
          <div className="text-[11px] text-slate-400">Connected sources</div>
          <div className="mt-1 font-mono text-xl font-semibold text-white">
            {snapshotLoading ? "—" : snapshot?.telemetry.connected_sources ?? 0}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            {snapshot?.telemetry.connected_sources
              ? "Declared in metadata"
              : "Not declared"}
          </div>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 p-3.5">
          <div className="text-[11px] text-slate-400">Data quality</div>
          <div className="mt-1 font-mono text-xl font-semibold text-emerald-300">
            {snapshot?.telemetry.completeness_pct != null
              ? `${snapshot.telemetry.completeness_pct}%`
              : "—"}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            Weighted completeness
          </div>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 p-3.5">
          <div className="text-[11px] text-slate-400">Last successful sync</div>
          <div className="mt-1 truncate font-mono text-sm font-semibold text-slate-200">
            {snapshot?.telemetry.last_sync
              ? snapshot.telemetry.last_sync
              : "Awaiting data"}
          </div>
          <div className="mt-1.5 text-[10px] text-slate-500">
            {snapshot?.generated_at
              ? `Snapshot ${new Date(snapshot.generated_at).toLocaleTimeString()}`
              : "—"}
          </div>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 p-3.5">
          <div className="text-[11px] text-slate-400">Merchant vs external</div>
          <div className="mt-2.5 flex h-2 w-full overflow-hidden rounded-full bg-white/[0.06]">
            {originBreakdown.merchantPct > 0 && (
              <div
                style={{ width: `${originBreakdown.merchantPct}%` }}
                className="bg-emerald-400"
              />
            )}
            {originBreakdown.externalPct > 0 && (
              <div
                style={{ width: `${originBreakdown.externalPct}%` }}
                className="bg-sky-400"
              />
            )}
            {originBreakdown.demoPct > 0 && (
              <div
                style={{ width: `${originBreakdown.demoPct}%` }}
                className="bg-amber-400"
              />
            )}
            {originBreakdown.unclassifiedPct > 0 && (
              <div
                style={{ width: `${originBreakdown.unclassifiedPct}%` }}
                className="bg-slate-500"
              />
            )}
          </div>
          <div className="mt-1.5 truncate text-[10px] text-slate-500">
            M:{originBreakdown.merchant} · E:{originBreakdown.external} · D:
            {originBreakdown.demo}
          </div>
        </div>
      </div>

      {/* 3. 3-Column Origin Summary Strip */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 px-4 py-3">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] tracking-wider text-slate-300 uppercase">
              MERCHANT DATA
            </span>
            <span className="rounded border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
              {groupedDatasets.merchant.length > 0
                ? `${groupedDatasets.merchant.length} CONNECTED`
                : "NOT CONNECTED"}
            </span>
          </div>
          <p className="mt-1.5 truncate text-[11px] text-slate-500">
            Orders · Products · Suppliers · Inventory · Purchase orders ·
            Shipments · Facilities
          </p>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 px-4 py-3">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] tracking-wider text-slate-300 uppercase">
              EXTERNAL MARKET DATA
            </span>
            <span className="rounded border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
              {groupedDatasets.market.length > 0
                ? `${groupedDatasets.market.length} DATASETS`
                : "LICENCE CHECK PENDING"}
            </span>
          </div>
          <p className="mt-1.5 truncate text-[11px] text-slate-500">
            UN Comtrade · World Bank · GLEIF · OpenStreetMap · USGS · NASA FIRMS
            · Weather · Commodities
          </p>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#040812]/80 px-4 py-3">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] tracking-wider text-slate-300 uppercase">
              DEMONSTRATION DATA
            </span>
            <span className="rounded border border-amber-400/25 bg-amber-400/10 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">
              NOT MERCHANT DATA
            </span>
          </div>
          <p className="mt-1.5 truncate text-[11px] text-slate-500">
            DataCo history · Synthetic inventory · Synthetic purchase orders ·
            Simulation fixtures
          </p>
        </div>
      </div>

      {/* 4. Main 3-Column Workspace */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left Sidebar: Grouped Datasets + Filters */}
        <div className="rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-3.5 lg:col-span-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={sidebarSearch}
              onChange={(e) => setSidebarSearch(e.target.value)}
              placeholder="Find a dataset"
              className="w-full rounded-lg border border-white/[0.08] bg-[#070C18] py-1.5 pl-8 pr-2.5 text-xs text-slate-200 placeholder:text-slate-500 focus:border-sky-400/50 focus:outline-none"
            />
          </div>

          <div className="mt-4 space-y-4">
            {/* MERCHANT */}
            <div>
              <div className="mb-1.5 font-mono text-[10px] tracking-wider text-slate-500 uppercase">
                MERCHANT
              </div>
              {groupedDatasets.merchant.length > 0 ? (
                <div className="space-y-1">
                  {groupedDatasets.merchant.map((ds) => (
                    <button
                      key={ds.id}
                      type="button"
                      onClick={() => setSelectedDatasetId(ds.id)}
                      className={cn(
                        "flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs transition",
                        selectedDataset?.id === ds.id
                          ? "bg-sky-400/15 text-sky-200 ring-1 ring-sky-400/40"
                          : "text-slate-300 hover:bg-white/[0.04]"
                      )}
                    >
                      <span className="truncate">{ds.title}</span>
                      <span className="font-mono text-[10px] text-slate-400">
                        {ds.record_count}
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="space-y-1 px-2 text-xs text-slate-500">
                  {["Orders", "Products", "Suppliers", "Inventory"].map((n) => (
                    <div key={n} className="flex justify-between py-0.5">
                      <span>{n}</span>
                      <span>—</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* DEMONSTRATION */}
            <div>
              <div className="mb-1.5 font-mono text-[10px] tracking-wider text-slate-500 uppercase">
                DEMONSTRATION
              </div>
              {groupedDatasets.demo.length > 0 ? (
                <div className="space-y-1">
                  {groupedDatasets.demo.map((ds) => (
                    <button
                      key={ds.id}
                      type="button"
                      onClick={() => setSelectedDatasetId(ds.id)}
                      className={cn(
                        "flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs transition",
                        selectedDataset?.id === ds.id
                          ? "bg-sky-400/15 text-sky-200 ring-1 ring-sky-400/40"
                          : "text-slate-300 hover:bg-white/[0.04]"
                      )}
                    >
                      <span className="truncate">{ds.title}</span>
                      <span className="rounded bg-amber-400/15 px-1.5 py-0.5 font-mono text-[9px] text-amber-300">
                        DEMO
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="px-2 text-[11px] text-slate-500">
                  No demonstration datasets loaded
                </div>
              )}
            </div>

            {/* MARKET & WORLD */}
            <div>
              <div className="mb-1.5 font-mono text-[10px] tracking-wider text-slate-500 uppercase">
                MARKET &amp; WORLD
              </div>
              <div className="space-y-1">
                {groupedDatasets.market.map((ds) => (
                  <button
                    key={ds.id}
                    type="button"
                    onClick={() => setSelectedDatasetId(ds.id)}
                    className={cn(
                      "flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs transition",
                      selectedDataset?.id === ds.id
                        ? "bg-sky-400/15 text-sky-200 ring-1 ring-sky-400/40"
                        : "text-slate-300 hover:bg-white/[0.04]"
                    )}
                  >
                    <span className="truncate">{ds.title}</span>
                    <span className="font-mono text-[10px] text-slate-400">
                      {ds.record_count}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* FILTERS */}
            <div className="border-t border-white/[0.07] pt-3">
              <div className="mb-2 font-mono text-[10px] tracking-wider text-slate-500 uppercase">
                FILTERS
              </div>
              <div className="space-y-2">
                <select
                  value={sourceFilter}
                  onChange={(e) => setSourceFilter(e.target.value)}
                  className="w-full rounded-lg border border-white/[0.08] bg-[#070C18] px-2.5 py-1.5 text-xs text-slate-300 focus:outline-none"
                >
                  <option value="ALL">Source: all</option>
                  {sourcesList.map((s) => (
                    <option key={s} value={s}>
                      Source: {s}
                    </option>
                  ))}
                </select>
                <select
                  value={qualityFilter}
                  onChange={(e) => setQualityFilter(e.target.value)}
                  className="w-full rounded-lg border border-white/[0.08] bg-[#070C18] px-2.5 py-1.5 text-xs text-slate-300 focus:outline-none"
                >
                  <option value="ALL">Quality: all</option>
                  <option value="HIGH">Completeness ≥ 95%</option>
                  <option value="READY">Scenario Lab ready</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        {/* Center Panel: Dataset Metadata + Records Table */}
        <div className="flex flex-col rounded-2xl border border-white/[0.08] bg-[#040812]/85 lg:col-span-6">
          {/* Dataset Header */}
          <div className="border-b border-white/[0.07] p-4">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-white">
                {selectedDataset?.title ?? "No dataset selected"}
              </h2>
              {selectedDataset && (
                <>
                  <StatusBadge tone={ORIGIN_TONE[selectedDataset.origin] ?? "slate"}>
                    {selectedDataset.origin}
                  </StatusBadge>
                  <StatusBadge tone={STATUS_TONE[selectedDataset.status] ?? "slate"}>
                    {selectedDataset.status}
                  </StatusBadge>
                </>
              )}
            </div>
            <p className="mt-1 text-xs text-slate-400">
              {selectedDataset?.description ||
                "Read-only record feed with automatic sensitive-column redaction."}
            </p>

            {/* 6 Metadata Columns */}
            <div className="mt-3 grid grid-cols-3 gap-3 border-t border-white/[0.06] pt-3 text-[11px] sm:grid-cols-6">
              <div>
                <div className="text-slate-500">Records</div>
                <div className="mt-0.5 font-mono text-slate-200">
                  {selectedDataset?.record_count.toLocaleString() ?? "—"}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Source</div>
                <div className="mt-0.5 truncate text-slate-200">
                  {selectedDataset?.provenance.source || "Local CSV"}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Licence</div>
                <div className="mt-0.5 truncate text-amber-300">
                  {selectedDataset?.provenance.licence || "UNVERIFIED"}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Observation period</div>
                <div className="mt-0.5 truncate font-mono text-slate-300">
                  {selectedDataset?.observation_period
                    ? `${selectedDataset.observation_period[0]} → ${selectedDataset.observation_period[1]}`
                    : "Awaiting data"}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Dataset version</div>
                <div className="mt-0.5 truncate font-mono text-slate-300">
                  {selectedDataset?.provenance.version || "Awaiting data"}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Last updated</div>
                <div className="mt-0.5 truncate font-mono text-slate-300">
                  {selectedDataset?.provenance.last_updated || "Awaiting data"}
                </div>
              </div>
            </div>

            {/* Search + Action Buttons */}
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <div className="relative min-w-[180px] flex-1">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
                <input
                  type="text"
                  value={recordSearch}
                  onChange={(e) => {
                    setPage(1);
                    setRecordSearch(e.target.value);
                  }}
                  placeholder="Search records"
                  className="w-full rounded-lg border border-white/[0.08] bg-[#070C18] py-1.5 pl-8 pr-2.5 text-xs text-slate-200 placeholder:text-slate-500 focus:border-sky-400/50 focus:outline-none"
                />
              </div>

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setShowColumnMenu((s) => !s)}
                  className="inline-flex items-center gap-1 rounded-lg border border-white/[0.08] bg-[#070C18] px-2.5 py-1.5 text-xs text-slate-300 hover:bg-white/[0.05]"
                >
                  <Columns3 className="h-3 w-3" />
                  Columns
                </button>
                {showColumnMenu && selectedDataset && (
                  <div className="absolute right-0 z-20 mt-1 max-h-60 w-56 overflow-y-auto rounded-xl border border-white/[0.12] bg-[#070C18] p-2 shadow-xl">
                    {selectedDataset.columns.map((c) => (
                      <label
                        key={c.name}
                        className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-xs text-slate-200 hover:bg-white/[0.05]"
                      >
                        <input
                          type="checkbox"
                          checked={!hiddenCols[c.name]}
                          onChange={() =>
                            setHiddenCols((prev) => ({
                              ...prev,
                              [c.name]: !prev[c.name],
                            }))
                          }
                        />
                        <span className="truncate font-mono text-[11px]">
                          {c.name}
                        </span>
                      </label>
                    ))}
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={() => setShowDateInputs((s) => !s)}
                className={cn(
                  "inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs transition",
                  showDateInputs
                    ? "border-sky-400/40 bg-sky-400/10 text-sky-200"
                    : "border-white/[0.08] bg-[#070C18] text-slate-300 hover:bg-white/[0.05]"
                )}
              >
                <SlidersHorizontal className="h-3 w-3" />
                Date range
              </button>
            </div>

            {showDateInputs && (
              <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => {
                    setPage(1);
                    setStartDate(e.target.value);
                  }}
                  className="rounded-lg border border-white/[0.08] bg-[#070C18] px-2 py-1 text-xs text-slate-200"
                />
                <span>→</span>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => {
                    setPage(1);
                    setEndDate(e.target.value);
                  }}
                  className="rounded-lg border border-white/[0.08] bg-[#070C18] px-2 py-1 text-xs text-slate-200"
                />
              </div>
            )}

            {activeFilterEntries.length > 0 && (
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                {activeFilterEntries.map(([col, val]) => (
                  <button
                    key={col}
                    type="button"
                    onClick={() => {
                      setPage(1);
                      setColumnFilters((prev) => {
                        const next = { ...prev };
                        delete next[col];
                        return next;
                      });
                    }}
                    className="inline-flex items-center gap-1 rounded-full border border-sky-400/30 bg-sky-400/10 px-2 py-0.5 text-[11px] text-sky-200"
                  >
                    <Filter className="h-2.5 w-2.5" />
                    {col}: {val}
                    <X className="h-2.5 w-2.5" />
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Records Table */}
          {recordsError && (
            <div className="m-3 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {recordsError}
            </div>
          )}

          <div className="flex-1 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-white/[0.08] bg-[#070C18]/70 text-[11px] text-slate-400">
                  {visibleColumns.slice(0, 7).map((col) => (
                    <th
                      key={col.name}
                      onClick={() => toggleSort(col.name)}
                      className="cursor-pointer whitespace-nowrap px-3.5 py-2.5 font-medium hover:text-white"
                    >
                      <span className="inline-flex items-center gap-1">
                        {col.name}
                        {sortCol === col.name &&
                          (sortDesc ? (
                            <ArrowDown className="h-3 w-3 text-sky-300" />
                          ) : (
                            <ArrowUp className="h-3 w-3 text-sky-300" />
                          ))}
                      </span>
                    </th>
                  ))}
                  <th className="whitespace-nowrap px-3.5 py-2.5 text-right font-medium">
                    Origin
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {recordsLoading ? (
                  <tr>
                    <td
                      colSpan={visibleColumns.slice(0, 7).length + 1}
                      className="px-4 py-10 text-center text-slate-400"
                    >
                      Loading records...
                    </td>
                  </tr>
                ) : recordsData && recordsData.rows.length > 0 ? (
                  recordsData.rows.map((row) => (
                    <tr
                      key={`${row.provenance.file}:${row.provenance.line}`}
                      className="hover:bg-white/[0.025]"
                    >
                      {visibleColumns.slice(0, 7).map((col) => (
                        <td
                          key={col.name}
                          className="max-w-[160px] truncate whitespace-nowrap px-3.5 py-2 text-slate-200"
                          title={row.values[col.name] || ""}
                        >
                          {row.values[col.name] || (
                            <span className="text-slate-600">—</span>
                          )}
                        </td>
                      ))}
                      <td className="whitespace-nowrap px-3.5 py-2 text-right">
                        <span
                          title={[
                            row.provenance.record_id ? `ID: ${row.provenance.record_id}` : null,
                            row.provenance.source ? `Source: ${row.provenance.source}` : null,
                            row.provenance.collected_at ? `Collected: ${row.provenance.collected_at}` : null,
                            row.provenance.licence ? `Licence: ${row.provenance.licence}` : null,
                            row.provenance.verification_status ? `Status: ${row.provenance.verification_status}` : null,
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                          className="rounded border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-slate-300"
                        >
                          {row.provenance.origin} ·{" "}
                          {row.provenance.record_id || `#${row.provenance.line}`}
                        </span>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td
                      colSpan={visibleColumns.slice(0, 7).length + 1}
                      className="px-4 py-10 text-center text-slate-400"
                    >
                      No matching records.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-white/[0.07] px-4 py-2.5 text-[11px] text-slate-400">
            <span>
              {recordsData
                ? `${recordsData.total.toLocaleString()} records · page ${page} of ${totalPages}`
                : "Record values load from /api/records"}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || recordsLoading}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded border border-white/[0.08] bg-white/[0.03] px-2.5 py-1 text-slate-200 hover:bg-white/[0.07] disabled:opacity-40"
              >
                <ChevronLeft className="h-3 w-3" />
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages || recordsLoading}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="inline-flex items-center gap-1 rounded border border-white/[0.08] bg-white/[0.03] px-2.5 py-1 text-slate-200 hover:bg-white/[0.07] disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-3 w-3" />
              </button>
            </div>
          </div>
        </div>

        {/* Right Panel: CONTEXT ANALYSIS */}
        <div className="space-y-4 rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-4 lg:col-span-3">
          <div>
            <div className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
              CONTEXT ANALYSIS
            </div>
            <h3 className="mt-1 text-sm font-semibold text-white">
              {selectedDataset?.title ?? "Select a dataset"}
            </h3>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Follows your dataset, chart, map or graph selection.
            </p>
          </div>

          {/* 2x2 KPI grid */}
          <div className="grid grid-cols-2 gap-2">
            <div className="rounded-xl border border-white/[0.07] bg-[#070C18] p-2.5">
              <div className="text-[10px] text-slate-400">Records</div>
              <div className="mt-0.5 font-mono text-sm font-semibold text-white">
                {selectedDataset?.record_count.toLocaleString() ?? "—"}
              </div>
            </div>
            <div className="rounded-xl border border-white/[0.07] bg-[#070C18] p-2.5">
              <div className="text-[10px] text-slate-400">Completeness</div>
              <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-300">
                {selectedDataset?.quality.completeness_pct != null
                  ? `${selectedDataset.quality.completeness_pct}%`
                  : "—"}
              </div>
            </div>
            <div className="rounded-xl border border-white/[0.07] bg-[#070C18] p-2.5">
              <div className="text-[10px] text-slate-400">Duplicates</div>
              <div className="mt-0.5 font-mono text-sm font-semibold text-slate-200">
                {selectedDataset?.quality.duplicate_rows ?? "—"}
              </div>
            </div>
            <div className="rounded-xl border border-white/[0.07] bg-[#070C18] p-2.5">
              <div className="text-[10px] text-slate-400">Relationships</div>
              <div className="mt-0.5 font-mono text-sm font-semibold text-sky-300">
                {datasetRelationships.length}
              </div>
            </div>
          </div>

          {/* PROVENANCE */}
          <div className="border-t border-white/[0.07] pt-3">
            <div className="mb-2 font-mono text-[10px] tracking-wider text-slate-400 uppercase">
              PROVENANCE
            </div>
            <dl className="space-y-1.5 text-[11px]">
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Source</dt>
                <dd className="truncate text-right text-slate-200">
                  {selectedDataset?.provenance.source || "Local CSV"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-500">Origin</dt>
                <dd>
                  <StatusBadge
                    tone={ORIGIN_TONE[selectedDataset?.origin ?? "UNCLASSIFIED"]}
                  >
                    {selectedDataset?.origin ?? "UNCLASSIFIED"}
                  </StatusBadge>
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Version</dt>
                <dd className="font-mono text-slate-300">
                  {selectedDataset?.provenance.version || "Awaiting data"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Collected</dt>
                <dd className="truncate font-mono text-slate-300">
                  {selectedDataset?.provenance.collected_at || "Awaiting data"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Licence</dt>
                <dd className="text-amber-300">
                  {selectedDataset?.provenance.licence || "UNVERIFIED"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">PII redacted</dt>
                <dd className="font-mono text-amber-300">
                  {selectedDataset?.hidden_sensitive_columns.length ?? 0} cols
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Tenant owner</dt>
                <dd className="text-slate-300">
                  {selectedDataset?.provenance.tenant || "Awaiting data"}
                </dd>
              </div>
            </dl>
          </div>

          {/* OBSERVATIONS & PATTERNS + CTAs */}
          <div className="border-t border-white/[0.07] pt-3">
            <div className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
              OBSERVATIONS &amp; PATTERNS
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
              {selectedGeo
                ? `Selected map point: ${selectedGeo.label || selectedGeo.dataset} (${selectedGeo.lat.toFixed(2)}, ${selectedGeo.lon.toFixed(2)}).`
                : selectedRel
                  ? `Selected link: ${selectedRel.from} → ${selectedRel.to} (${selectedRel.evidence.matched_rows} matched).`
                  : "Statistical summaries derive directly from loaded records. No predictions are shown until validated."}
            </p>

            <div className="mt-3 space-y-2">
              <button
                type="button"
                onClick={() =>
                  selectedDataset
                    ? openSchemaDrawer(selectedDataset)
                    : analyticsRef.current?.scrollIntoView({ behavior: "smooth" })
                }
                className="w-full rounded-lg bg-sky-400 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-300"
              >
                Explore further
              </button>
              <button
                type="button"
                onClick={openCompareDrawer}
                className="w-full rounded-lg border border-white/[0.1] bg-white/[0.03] px-3 py-1.5 text-xs text-slate-200 hover:bg-white/[0.07]"
              >
                Compare datasets
              </button>
              <button
                type="button"
                onClick={() => router.push("/intelligence")}
                className="w-full rounded-lg border border-white/[0.1] bg-white/[0.03] px-3 py-1.5 text-xs text-slate-200 hover:bg-white/[0.07]"
              >
                Open in Intelligence →
              </button>
              <button
                type="button"
                disabled={!selectedDataset?.scenario_lab_ready}
                onClick={() => router.push("/simulator")}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.02] px-3 py-1.5 text-xs text-slate-300 hover:bg-white/[0.06] disabled:cursor-not-allowed disabled:opacity-45"
              >
                {!selectedDataset?.scenario_lab_ready && (
                  <Lock className="h-3 w-3" />
                )}
                Use in Scenario Lab
              </button>
              {!selectedDataset?.scenario_lab_ready && (
                <p className="text-center text-[10px] text-slate-500">
                  Scenario Lab unlocks once this dataset passes validation.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* 5. VISUAL ANALYTICS */}
      <section
        ref={analyticsRef}
        className="rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="font-mono text-[11px] tracking-wider text-slate-300 uppercase">
            VISUAL ANALYTICS · DERIVED FROM LOADED RECORDS
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={openCompareDrawer}
              className="rounded-lg border border-white/[0.1] bg-white/[0.03] px-3 py-1 text-xs text-slate-300 hover:bg-white/[0.07]"
            >
              Compare datasets
            </button>
          </div>
        </div>

        {/* Controls row */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-y border-white/[0.07] py-3">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={aggDimension}
              onChange={(e) => setAggDimension(e.target.value)}
              className="rounded-lg border border-white/[0.08] bg-[#070C18] px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none"
            >
              {selectedDataset?.dimensions.map((d) => (
                <option key={d} value={d}>
                  Dimension: {d}
                </option>
              ))}
            </select>

            <select
              value={aggMode}
              onChange={(e) => setAggMode(e.target.value as AggMode)}
              className="rounded-lg border border-white/[0.08] bg-[#070C18] px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none"
            >
              <option value="count">Aggregate: Count</option>
              <option
                value="sum"
                disabled={(selectedDataset?.measures.length ?? 0) === 0}
              >
                Aggregate: Sum
              </option>
              <option
                value="avg"
                disabled={(selectedDataset?.measures.length ?? 0) === 0}
              >
                Aggregate: Avg
              </option>
              <option
                value="min"
                disabled={(selectedDataset?.measures.length ?? 0) === 0}
              >
                Aggregate: Min
              </option>
              <option
                value="max"
                disabled={(selectedDataset?.measures.length ?? 0) === 0}
              >
                Aggregate: Max
              </option>
            </select>

            {aggMode !== "count" && (
              <select
                value={aggMeasure}
                onChange={(e) => setAggMeasure(e.target.value)}
                className="rounded-lg border border-white/[0.08] bg-[#070C18] px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none"
              >
                {selectedDataset?.measures.map((m) => (
                  <option key={m} value={m}>
                    Measure: {m}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex items-center rounded-lg border border-white/[0.08] bg-[#070C18] p-0.5 text-xs">
            {(["Bar", "Line", "Pie", "Scatter"] as ChartKind[]).map((kind) => (
              <button
                key={kind}
                type="button"
                onClick={() => setChartKind(kind)}
                className={cn(
                  "rounded-md px-3 py-1 transition",
                  chartKind === kind
                    ? "bg-sky-400 font-semibold text-slate-950"
                    : "text-slate-400 hover:text-white"
                )}
              >
                {kind}
              </button>
            ))}
          </div>
        </div>

        {/* Two-column chart layout */}
        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
          {/* Left Chart */}
          <div className="rounded-xl border border-white/[0.07] bg-[#070C18]/70 p-4">
            <div className="mb-3 flex items-center justify-between">
              <div className="text-xs font-medium text-slate-200">
                {aggMode === "count" ? "Record count" : `${aggMode}(${aggMeasure})`}{" "}
                by {aggDimension || "dimension"}
              </div>
              <StatusBadge tone="cyan">
                {aggData?.status ?? "DERIVED"}
              </StatusBadge>
            </div>
            <div className="h-56 w-full">
              {aggLoading ? (
                <div className="flex h-full items-center justify-center text-xs text-slate-400">
                  Loading aggregation...
                </div>
              ) : aggData && aggData.series.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  {chartKind === "Bar" ? (
                    <BarChart data={aggData.series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                      <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                      <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#070C18",
                          borderColor: "rgba(255,255,255,0.12)",
                          borderRadius: "8px",
                          fontSize: "11px",
                        }}
                      />
                      <Bar
                        dataKey="value"
                        radius={[4, 4, 0, 0]}
                        className="cursor-pointer"
                        onClick={(d) => toggleCrossFilter(d?.label)}
                      >
                        {aggData.series.map((s) => (
                          <Cell
                            key={s.label}
                            fill={
                              columnFilters[aggDimension] === s.label
                                ? "#34d399"
                                : "#38bdf8"
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  ) : chartKind === "Line" ? (
                    <LineChart data={aggData.series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                      <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                      <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#070C18",
                          borderColor: "rgba(255,255,255,0.12)",
                          borderRadius: "8px",
                          fontSize: "11px",
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="value"
                        stroke="#38bdf8"
                        strokeWidth={2}
                        dot={{ r: 3 }}
                      />
                    </LineChart>
                  ) : chartKind === "Pie" ? (
                    <PieChart>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#070C18",
                          borderColor: "rgba(255,255,255,0.12)",
                          borderRadius: "8px",
                          fontSize: "11px",
                        }}
                      />
                      <Pie
                        data={aggData.series}
                        dataKey="value"
                        nameKey="label"
                        cx="50%"
                        cy="50%"
                        outerRadius={78}
                        onClick={(d) => toggleCrossFilter(d?.label)}
                      >
                        {aggData.series.map((s, idx) => (
                          <Cell
                            key={s.label}
                            fill={PIE_COLORS[idx % PIE_COLORS.length]}
                          />
                        ))}
                      </Pie>
                    </PieChart>
                  ) : (
                    <ScatterChart>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                      <XAxis dataKey="label" name={aggDimension} tick={{ fill: "#94a3b8", fontSize: 10 }} />
                      <YAxis dataKey="value" name={aggMode} tick={{ fill: "#94a3b8", fontSize: 10 }} />
                      <ZAxis range={[60, 60]} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#070C18",
                          borderColor: "rgba(255,255,255,0.12)",
                          borderRadius: "8px",
                          fontSize: "11px",
                        }}
                      />
                      <Scatter data={aggData.series} fill="#38bdf8" />
                    </ScatterChart>
                  )}
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-xs text-slate-500">
                  No aggregation series available.
                </div>
              )}
            </div>
            <div className="mt-2 text-[11px] text-slate-500">
              Click a bar or slice to cross-filter the table, trend, and context panel.
            </div>
          </div>

          {/* Right Chart: Date Trend */}
          <div className="rounded-xl border border-white/[0.07] bg-[#070C18]/70 p-4">
            <div className="mb-3 flex items-center justify-between">
              <div className="text-xs font-medium text-slate-200">
                Trend over time{" "}
                {columnFilters[aggDimension]
                  ? `(${columnFilters[aggDimension]})`
                  : ""}
              </div>
              <StatusBadge tone="cyan">DERIVED</StatusBadge>
            </div>
            <div className="h-56 w-full">
              {trendData && trendData.series.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trendData.series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#070C18",
                        borderColor: "rgba(255,255,255,0.12)",
                        borderRadius: "8px",
                        fontSize: "11px",
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="value"
                      stroke="#34d399"
                      strokeWidth={2}
                      strokeDasharray="4 4"
                      dot={{ r: 2.5, fill: "#34d399" }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-center text-xs text-slate-500">
                  No date column detected in this dataset for time-series trend.
                </div>
              )}
            </div>
            <div className="mt-2 text-[11px] text-slate-500">
              {columnFilters[aggDimension]
                ? `Filter: ${aggDimension} = ${columnFilters[aggDimension]}`
                : "Filter: all records"}
            </div>
          </div>
        </div>
      </section>

      {/* 6. GLOBAL GEOGRAPHIC EXPLORER */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-mono text-[11px] tracking-wider text-slate-300 uppercase">
            <Globe2 className="h-3.5 w-3.5 text-sky-400" />
            GLOBAL GEOGRAPHIC EXPLORER
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {GEO_TABS.map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setGeoTab(tab)}
                className={cn(
                  "rounded-lg px-2.5 py-1 text-xs transition",
                  geoTab === tab
                    ? "bg-sky-400 font-semibold text-slate-950"
                    : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
                )}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4">
          <ExplorerArcGisMap
            features={filteredGeo}
            selectedFeature={selectedGeo}
            onSelectFeature={(feat) => setSelectedGeo(feat)}
          />
        </div>

        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
          <span>
            {selectedGeo
              ? `${selectedGeo.label || selectedGeo.dataset} · (${selectedGeo.lat.toFixed(3)}, ${selectedGeo.lon.toFixed(3)}) · ${selectedGeo.origin}`
              : "Select a feature to see attributes, source, observation date and confidence"}
          </span>
          <span>ArcGIS Maps SDK</span>
        </div>
      </section>

      {/* 7. RELATIONSHIP EXPLORER */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-mono text-[11px] tracking-wider text-slate-300 uppercase">
            <GitBranch className="h-3.5 w-3.5 text-violet-400" />
            RELATIONSHIP EXPLORER ·{" "}
            {snapshot && snapshot.relationships.length > 0
              ? `${snapshot.relationships.length} DECLARED LINKS`
              : "SCHEMA VIEW, NO RECORDS LINKED"}
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {["VERIFIED", "DERIVED", "ESTIMATED", "SYNTHETIC", "UNAVAILABLE"].map(
              (s) => (
                <StatusBadge key={s} tone={STATUS_TONE[s] ?? "slate"}>
                  {s}
                </StatusBadge>
              )
            )}
          </div>
        </div>

        {snapshot && snapshot.relationships.length > 0 ? (
          <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {snapshot.relationships.map((rel, idx) => {
              const active = selectedRel === rel;
              return (
                <button
                  key={`${rel.from}-${rel.to}-${idx}`}
                  type="button"
                  onClick={() => setSelectedRel(rel)}
                  className={cn(
                    "rounded-xl border p-3.5 text-left transition",
                    active
                      ? "border-sky-400/50 bg-sky-400/10"
                      : "border-white/[0.07] bg-[#070C18]/70 hover:border-white/[0.15]"
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-xs text-white">
                      {rel.from} → {rel.to}
                    </span>
                    <StatusBadge tone={STATUS_TONE[rel.status] ?? "slate"}>
                      {rel.status}
                    </StatusBadge>
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">
                    {rel.relation} ·{" "}
                    <span className="font-mono text-slate-300">
                      {rel.evidence.key}
                    </span>
                  </div>
                  <div className="mt-1 font-mono text-[10px] text-emerald-300">
                    {rel.evidence.matched_rows} / {rel.evidence.rows_with_key}{" "}
                    matched rows
                  </div>
                </button>
              );
            })}
          </div>
        ) : (
          <div className="mt-4 rounded-xl border border-white/[0.06] bg-[#050A14] p-6">
            <div className="flex flex-wrap items-center justify-around gap-6 text-center text-xs text-slate-300">
              {[
                { label: "Suppliers", color: "border-emerald-400" },
                { label: "Products", color: "border-sky-400" },
                { label: "Orders", color: "border-slate-400" },
                { label: "Purchase orders", color: "border-amber-400" },
                { label: "Facilities", color: "border-teal-400" },
                { label: "Disruption events", color: "border-rose-400" },
              ].map((node) => (
                <div key={node.label} className="flex flex-col items-center gap-2">
                  <div
                    className={cn(
                      "h-7 w-7 rounded-full border-2 bg-[#070C18]",
                      node.color
                    )}
                  />
                  <span className="text-[11px] text-slate-400">
                    {node.label}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="mt-2.5 text-[11px] text-slate-500">
          {selectedRel
            ? `Edge evidence: ${selectedRel.evidence.key} (${selectedRel.evidence.matched_rows}/${selectedRel.evidence.rows_with_key} matched rows) · Status: ${selectedRel.status}`
            : "Select an edge to see its evidence and confidence. Shared country, category or name never creates a link."}
        </div>
      </section>
    </div>
  );
}
