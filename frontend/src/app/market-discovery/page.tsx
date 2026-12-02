"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bookmark,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Ship,
} from "lucide-react";
import {
  api,
  MarketDiscoveryResponse,
  MarketDiscoveryResultItem,
  MarketLogisticsOption,
  MarketMapFeature,
  MarketPartnerCard,
} from "@/lib/api";
import { useIntelligenceLayer } from "@/lib/intelligence-store";
import { cn } from "@/lib/utils";
import {
  AerospaceErrorBanner,
  StatusBadge,
} from "@/components/astra/AstraPrimitives";
import { useDetailDrawer } from "@/components/DrawerContext";

const MAP_LAYERS = [
  "ALL",
  "Countries",
  "Ports / Terminals",
  "Airports",
  "Rail",
  "Roads",
  "Industrial zones",
  "Warehouses",
  "Verified disruptions",
];

const PARTNER_FILTERS = [
  "ALL",
  "Freight forwarders",
  "Manufacturers",
  "Suppliers",
  "Distributors",
  "Customs brokers",
];

const LOGISTICS_MODES = [
  "Marine",
  "Road",
  "Rail",
  "Air",
  "Warehousing",
  "Customs",
  "Multi-modal",
];

const WORKSPACE_TABS = [
  "Businesses",
  "Markets",
  "Ports",
  "Routes",
  "Searches",
  "Watchlists",
] as const;

type WorkspaceTab = (typeof WORKSPACE_TABS)[number];

const BASIS_TONE: Record<string, "cyan" | "teal" | "violet" | "amber"> = {
  Reported: "cyan",
  Published: "teal",
  Modelled: "violet",
  Estimated: "amber",
};

function projectLonLat(lon: number, lat: number): { x: number; y: number } {
  const x = ((lon + 180) / 360) * 1000;
  const y = ((90 - lat) / 180) * 420;
  return { x, y };
}

export default function MarketDiscoveryPage() {
  const router = useRouter();
  const { openDrawer } = useDetailDrawer();
  const { stageEntityForScenario } = useIntelligenceLayer();

  const [queryInput, setQueryInput] = useState("");
  const [activeQuery, setActiveQuery] = useState("");
  const [activeLayer, setActiveLayer] = useState("ALL");
  const [partnerFilter, setPartnerFilter] = useState("ALL");
  const [logisticsMode, setLogisticsMode] = useState("Marine");
  const [originInput, setOriginInput] = useState("");
  const [destinationInput, setDestinationInput] = useState("");
  const [cargoType, setCargoType] = useState("Container");
  const [quantityInput, setQuantityInput] = useState("");
  const [productFilter, setProductFilter] = useState("ALL");

  const [data, setData] = useState<MarketDiscoveryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedFeatureId, setSelectedFeatureId] = useState<string | null>(null);
  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTab>("Businesses");
  const [savedBusinesses, setSavedBusinesses] = useState<MarketPartnerCard[]>([]);
  const [savedPorts, setSavedPorts] = useState<MarketDiscoveryResultItem[]>([]);
  const [savedRoutes, setSavedRoutes] = useState<MarketLogisticsOption[]>([]);
  const [savedSearches, setSavedSearches] = useState<string[]>([]);
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const fetchDiscovery = useCallback(
    async (overrides?: {
      q?: string;
      layer?: string;
      partner_type?: string;
      mode?: string;
      origin?: string;
      destination?: string;
      product?: string;
    }) => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.marketDiscovery({
          q: overrides?.q ?? activeQuery,
          layer: overrides?.layer ?? activeLayer,
          partner_type: overrides?.partner_type ?? partnerFilter,
          mode: overrides?.mode ?? logisticsMode,
          origin: overrides?.origin ?? originInput,
          destination: overrides?.destination ?? destinationInput,
          product: overrides?.product ?? productFilter,
        });
        setData(res);
        setSelectedFeatureId((prev) =>
          prev && res.map_features.some((f) => f.id === prev)
            ? prev
            : res.map_features[0]?.id ?? null
        );
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load Market Discovery feed."
        );
      } finally {
        setLoading(false);
      }
    },
    [
      activeQuery,
      activeLayer,
      partnerFilter,
      logisticsMode,
      originInput,
      destinationInput,
      productFilter,
    ]
  );

  useEffect(() => {
    void fetchDiscovery();
  }, [fetchDiscovery]);

  const handleDiscoverSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = queryInput.trim();
    setActiveQuery(trimmed);
    if (trimmed && !savedSearches.includes(trimmed)) {
      setSavedSearches((prev) => [trimmed, ...prev].slice(0, 12));
    }
    void fetchDiscovery({ q: trimmed });
  };

  const toggleSavePartner = (partner: MarketPartnerCard) => {
    setSavedBusinesses((prev) =>
      prev.some((p) => p.id === partner.id)
        ? prev.filter((p) => p.id !== partner.id)
        : [partner, ...prev]
    );
  };

  const toggleSaveResult = (resItem: MarketDiscoveryResultItem) => {
    setSavedPorts((prev) =>
      prev.some((p) => p.id === resItem.id)
        ? prev.filter((p) => p.id !== resItem.id)
        : [resItem, ...prev]
    );
  };

  const toggleSaveRoute = (opt: MarketLogisticsOption) => {
    setSavedRoutes((prev) =>
      prev.some((r) => r.id === opt.id)
        ? prev.filter((r) => r.id !== opt.id)
        : [opt, ...prev]
    );
  };

  const toggleCompare = (id: string) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const openGuidedConnection = () => {
    openDrawer({
      title: "Guided Source Connection",
      subtitle: "External market & partner APIs vs active local benchmarks",
      content: (
        <div className="space-y-4 text-xs text-slate-300">
          <p className="leading-relaxed">
            ASTRA strictly separates connected benchmark/twin fixtures from
            unconnected external commercial APIs. Missing directories are never
            fabricated.
          </p>
          <div className="space-y-2">
            <div className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
              External connectors (licence &amp; key required)
            </div>
            {data?.external_sources.map((src) => (
              <div
                key={src.id}
                className="flex items-center justify-between rounded-lg border border-white/[0.08] bg-[#070C18] px-3 py-2"
              >
                <div>
                  <div className="font-medium text-white">{src.name}</div>
                  <div className="text-[11px] text-slate-400">
                    {src.description}
                  </div>
                </div>
                <StatusBadge tone="amber">Not connected</StatusBadge>
              </div>
            ))}
          </div>
          <div className="space-y-2">
            <div className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
              Active local benchmark &amp; twin sources
            </div>
            {data?.local_sources.map((src) => (
              <div
                key={src.id}
                className="flex items-center justify-between rounded-lg border border-white/[0.08] bg-[#070C18] px-3 py-2"
              >
                <div>
                  <div className="font-medium text-white">{src.name}</div>
                  <div className="text-[11px] text-slate-400">
                    {src.description}
                  </div>
                </div>
                <StatusBadge tone={src.connected ? "teal" : "slate"}>
                  {src.status}
                </StatusBadge>
              </div>
            ))}
          </div>
        </div>
      ),
    });
  };

  const openSavedSearchesDrawer = () => {
    openDrawer({
      title: "Saved Discovery Searches",
      subtitle: `${savedSearches.length} queries saved in this session`,
      content: (
        <div className="space-y-2 text-xs">
          {savedSearches.length === 0 ? (
            <div className="rounded-lg border border-white/[0.08] bg-[#070C18] p-4 text-slate-400">
              Run a search query with Discover to save it here.
            </div>
          ) : (
            savedSearches.map((sq) => (
              <button
                key={sq}
                type="button"
                onClick={() => {
                  setQueryInput(sq);
                  setActiveQuery(sq);
                  void fetchDiscovery({ q: sq });
                }}
                className="block w-full rounded-lg border border-white/[0.08] bg-[#070C18] px-3 py-2 text-left text-slate-200 hover:border-sky-400/40"
              >
                {sq}
              </button>
            ))
          )}
        </div>
      ),
    });
  };

  const handleSendToScenarioLab = () => {
    const targetFeature: MarketMapFeature | undefined =
      data?.map_features.find((f) => f.id === selectedFeatureId) ??
      data?.map_features[0];
    if (targetFeature) {
      stageEntityForScenario({
        entityType: targetFeature.node_type === "HAZARD" ? "HAZARD" : "NODE",
        id: targetFeature.id,
        label: targetFeature.name,
        region: targetFeature.region,
        suggestedCategory:
          targetFeature.node_type === "PORT"
            ? "PORT_CONGESTION"
            : "SUPPLIER_DISRUPTION",
        suggestedDelayHours: 72,
        suggestedRadiusKm: 100,
        suggestedSeverity: "HIGH",
        sourceDatasetId: "ASTRA-MARKET-DISCOVERY",
      });
    }
    router.push("/simulator");
  };

  const totalSavedCount =
    savedBusinesses.length +
    savedPorts.length +
    savedRoutes.length +
    savedSearches.length;

  const displayedPartners = useMemo(() => {
    if (!data) return [];
    if (compareIds.length >= 2) {
      const subset = data.partners.filter((p) => compareIds.includes(p.id));
      if (subset.length > 0) return subset;
    }
    return data.partners.slice(0, 4);
  }, [data, compareIds]);

  return (
    <div className="space-y-6 pb-12">
      {/* 1. Hero & Natural Language Query */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone="teal">
            <ShieldCheck className="h-3 w-3" />
            Direct access
          </StatusBadge>
          <span className="inline-flex items-center gap-1 rounded-full border border-white/[0.1] bg-white/[0.03] px-2.5 py-0.5 font-mono text-[11px] text-slate-300">
            <Bookmark className="h-3 w-3 text-sky-400" />
            {totalSavedCount} saved
          </span>
        </div>

        <div>
          <div className="font-mono text-[10px] tracking-[0.18em] text-slate-400 uppercase">
            MARKET DISCOVERY
          </div>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
            Find the markets, partners and routes behind your supply chain.
          </h1>
          <p className="mt-1.5 max-w-3xl text-xs leading-relaxed text-slate-400">
            Describe what you need in plain business language. ASTRA finds the
            sourced markets, businesses and infrastructure, and shows where
            every record comes from.
          </p>
        </div>

        {/* Search Bar */}
        <form
          onSubmit={handleDiscoverSubmit}
          className="flex flex-wrap items-center gap-2"
        >
          <div className="relative min-w-[260px] flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
              placeholder="Find freight forwarders serving California, or textile manufacturers in Vietnam..."
              className="w-full rounded-xl border border-white/[0.1] bg-[#070C18] py-2.5 pl-10 pr-4 text-xs text-slate-100 placeholder:text-slate-500 focus:border-emerald-400/60 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="rounded-xl bg-emerald-400 px-5 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-emerald-300"
          >
            Discover
          </button>
          <button
            type="button"
            onClick={openSavedSearchesDrawer}
            className="rounded-xl border border-white/[0.12] bg-white/[0.03] px-4 py-2.5 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
          >
            Saved searches ({savedSearches.length})
          </button>
        </form>

        {/* Interpreted As Chips */}
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="text-slate-500">Interpreted as:</span>
          <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-0.5 text-emerald-200">
            Category: {data?.intent.category ?? "All categories"}
          </span>
          <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-0.5 text-emerald-200">
            Destination: {data?.intent.destination ?? "Any"}
          </span>
          <span className="rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-slate-300">
            Mode: {data?.intent.mode ?? "Marine"}
          </span>
          <span className="rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-slate-300">
            Product: {data?.intent.product ?? "Any"}
          </span>
          <span className="rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-slate-300">
            Origin: {data?.intent.origin ?? "Any"}
          </span>
          <button
            type="button"
            onClick={() => setQueryInput((q) => (q ? `${q} ISO certified` : "ISO certified suppliers"))}
            className="inline-flex items-center gap-1 rounded-full border border-dashed border-white/[0.15] px-2.5 py-0.5 text-slate-400 hover:text-white"
          >
            <Plus className="h-3 w-3" />
            Service / requirement
          </button>
        </div>

        {/* External Source Connection Banner */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-white/[0.09] bg-[#060B16] px-5 py-3.5">
          <div>
            <div className="text-xs font-semibold text-white">
              No external commercial sources connected yet
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Connect World Bank, UN Comtrade, GLEIF and commercial directories
              for live discovery. Showing {data?.local_active_count ?? 3}{" "}
              verified local benchmark &amp; twin fixtures below with explicit
              provenance.
            </p>
          </div>
          <button
            type="button"
            onClick={openGuidedConnection}
            className="rounded-lg bg-white px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-slate-200"
          >
            Start guided connection
          </button>
        </div>
      </div>

      {error && (
        <AerospaceErrorBanner
          message={error}
          onRetry={() => void fetchDiscovery()}
        />
      )}

      {/* 2. Global Market Explorer */}
      <section className="space-y-3 rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Global Market Explorer
            </h2>
            <p className="text-[11px] text-slate-400">
              Mapped records only. No facility is shown unless it exists in a
              connected source.
            </p>
          </div>
          <StatusBadge tone="amber">
            Staged preview · benchmark &amp; twin fixtures
          </StatusBadge>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Left: Map + Layer Chips */}
          <div className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#060B16] p-4 lg:col-span-7">
            <div className="flex flex-wrap items-center gap-1.5">
              {MAP_LAYERS.map((layer) => (
                <button
                  key={layer}
                  type="button"
                  onClick={() => {
                    setActiveLayer(layer);
                    void fetchDiscovery({ layer });
                  }}
                  className={cn(
                    "rounded-lg px-2.5 py-1 text-[11px] transition",
                    activeLayer === layer
                      ? "bg-emerald-400/20 font-medium text-emerald-300 ring-1 ring-emerald-400/40"
                      : "bg-white/[0.03] text-slate-400 hover:bg-white/[0.07] hover:text-white"
                  )}
                >
                  {layer === "ALL" ? "All layers" : layer}
                </button>
              ))}
            </div>

            <div className="relative my-3 overflow-hidden rounded-xl border border-white/[0.06] bg-[#040812]">
              <svg
                viewBox="0 0 1000 420"
                className="h-64 w-full select-none"
                role="img"
                aria-label="Global Market Explorer Map"
              >
                {/* Schematic Continents */}
                <g fill="#101d32" stroke="#1b3050" strokeWidth="1">
                  <polygon points="110,75 265,65 295,120 240,185 180,195 140,145" />
                  <polygon points="245,215 315,235 300,320 265,375 235,310" />
                  <polygon points="445,70 545,65 555,125 470,135 445,110" />
                  <polygon points="455,145 555,145 575,220 530,315 480,275 450,200" />
                  <polygon points="555,65 815,75 845,165 760,210 645,195 570,145" />
                  <polygon points="735,265 835,265 845,325 750,330" />
                </g>

                {/* Route arcs from Digital Twin lanes */}
                {data?.map_routes.map((route) => {
                  const p1 = projectLonLat(route.from_lon, route.from_lat);
                  const p2 = projectLonLat(route.to_lon, route.to_lat);
                  const mx = (p1.x + p2.x) / 2;
                  const my = Math.min(p1.y, p2.y) - 28;
                  return (
                    <path
                      key={route.lane_id}
                      d={`M ${p1.x} ${p1.y} Q ${mx} ${my} ${p2.x} ${p2.y}`}
                      fill="none"
                      stroke="#38bdf8"
                      strokeOpacity={0.32}
                      strokeWidth={1.3}
                      strokeDasharray="4 4"
                    />
                  );
                })}

                {/* Plotted real nodes & hazard fixtures */}
                {data?.map_features.map((feat) => {
                  const { x, y } = projectLonLat(feat.lon, feat.lat);
                  const isSelected = selectedFeatureId === feat.id;
                  const isHazard = feat.node_type === "HAZARD";
                  return (
                    <g
                      key={feat.id}
                      className="cursor-pointer"
                      onClick={() => setSelectedFeatureId(feat.id)}
                    >
                      {isSelected && (
                        <circle
                          cx={x}
                          cy={y}
                          r={12}
                          fill="none"
                          stroke="#34d399"
                          strokeOpacity={0.5}
                          strokeWidth={1.5}
                        />
                      )}
                      <circle
                        cx={x}
                        cy={y}
                        r={isSelected ? 6.5 : 4.5}
                        fill={
                          isHazard
                            ? "#fb7185"
                            : isSelected
                              ? "#34d399"
                              : "#38bdf8"
                        }
                        stroke="#040812"
                        strokeWidth={1.5}
                      />
                    </g>
                  );
                })}
              </svg>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
              <div className="flex items-center gap-2">
                <span>Product filter:</span>
                <select
                  value={productFilter}
                  onChange={(e) => {
                    setProductFilter(e.target.value);
                    void fetchDiscovery({ product: e.target.value });
                  }}
                  className="rounded-lg border border-white/[0.08] bg-[#040812] px-2 py-1 text-[11px] text-slate-200 focus:outline-none"
                >
                  <option value="ALL">All products</option>
                  <option value="ELECTRONICS">Electronics &amp; Sensors</option>
                  <option value="POLYMERS">Polymers &amp; Materials</option>
                  <option value="RETAIL">Retail / Consumer Goods</option>
                </select>
              </div>
              <span>Map and results stay in sync</span>
            </div>
          </div>

          {/* Right: Ranked Results */}
          <div className="rounded-xl border border-white/[0.08] bg-[#060B16] p-4 lg:col-span-5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-white">
                Results ({data?.results.length ?? 0})
              </h3>
              {loading && (
                <RefreshCw className="h-3.5 w-3.5 animate-spin text-slate-400" />
              )}
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Ranked by geography, category, product, corridor, freshness and
              verification. Match confidence is never equal to quality score.
            </p>

            <div className="mt-3 max-h-72 space-y-2.5 overflow-y-auto pr-1">
              {data?.results.map((item) => {
                const isSelected = selectedFeatureId === item.id;
                const isSaved = savedPorts.some((p) => p.id === item.id);
                return (
                  <div
                    key={item.id}
                    onClick={() => setSelectedFeatureId(item.id)}
                    className={cn(
                      "cursor-pointer rounded-xl border p-3 transition",
                      isSelected
                        ? "border-emerald-400/50 bg-emerald-400/[0.07]"
                        : "border-white/[0.07] bg-[#040812]/80 hover:border-white/[0.15]"
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="text-xs font-semibold text-white">
                        {item.title}
                      </div>
                      <StatusBadge
                        tone={
                          item.badge === "Public geographic data"
                            ? "cyan"
                            : item.badge.includes("hazard")
                              ? "crimson"
                              : "amber"
                        }
                      >
                        {item.badge}
                      </StatusBadge>
                    </div>
                    <div className="mt-1 text-[11px] text-slate-400">
                      {item.subtitle}
                    </div>
                    <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-500">
                      <span>{item.detail}</span>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleSaveResult(item);
                        }}
                        className="font-medium text-sky-300 hover:text-sky-200"
                      >
                        {isSaved ? "Saved ✓" : "Save"}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* 3. Business & Partner Discovery */}
      <section className="space-y-3 rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Business &amp; Partner Discovery
            </h2>
            <p className="text-[11px] text-slate-400">
              Only fields found in a source are shown. Missing information is
              marked, never guessed.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {PARTNER_FILTERS.map((pf) => (
              <button
                key={pf}
                type="button"
                onClick={() => {
                  setPartnerFilter(pf);
                  void fetchDiscovery({ partner_type: pf });
                }}
                className={cn(
                  "rounded-lg px-2.5 py-1 text-[11px] transition",
                  partnerFilter === pf
                    ? "bg-emerald-400/20 font-medium text-emerald-300 ring-1 ring-emerald-400/40"
                    : "border border-white/[0.08] bg-[#060B16] text-slate-400 hover:text-white"
                )}
              >
                {pf === "ALL" ? "All types" : pf}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {displayedPartners.slice(0, 2).map((partner) => {
            const isSaved = savedBusinesses.some((b) => b.id === partner.id);
            const isCompared = compareIds.includes(partner.id);
            return (
              <div
                key={partner.id}
                className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#060B16] p-4"
              >
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="text-xs font-semibold text-white">
                      {partner.legal_name}
                    </div>
                    <StatusBadge tone="amber">{partner.badge}</StatusBadge>
                  </div>

                  <dl className="space-y-1 text-[11px]">
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Category</dt>
                      <dd className="text-slate-200">{partner.category}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Country / City</dt>
                      <dd className="text-slate-200">
                        {partner.city}, {partner.country}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Address / Contact</dt>
                      <dd className="font-mono text-slate-500">
                        {partner.address ?? "Not in source"}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Registration ID</dt>
                      <dd className="font-mono text-slate-500">
                        {partner.registration_id ?? "Not in source (GLEIF offline)"}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Services</dt>
                      <dd className="truncate text-slate-300">
                        {partner.services}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-500">Source</dt>
                      <dd className="text-slate-300">
                        {partner.source} · {partner.last_checked}
                      </dd>
                    </div>
                  </dl>

                  {/* Verification progress bar */}
                  <div className="pt-1">
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.07]">
                      <div
                        style={{ width: `${(partner.stage_completed / 6) * 100}%` }}
                        className="h-full bg-emerald-400"
                      />
                    </div>
                    <div className="mt-1.5 text-[10px] text-slate-500">
                      Identity · Listing · Verified · Connected · Quote ·
                      Availability
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => toggleSavePartner(partner)}
                    className={cn(
                      "rounded-lg border px-3 py-1.5 text-xs transition",
                      isSaved
                        ? "border-emerald-400/50 bg-emerald-400/15 text-emerald-200"
                        : "border-white/[0.1] bg-white/[0.03] text-slate-200 hover:bg-white/[0.07]"
                    )}
                  >
                    {isSaved ? "Saved" : "Save"}
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleCompare(partner.id)}
                    className={cn(
                      "rounded-lg border px-3 py-1.5 text-xs transition",
                      isCompared
                        ? "border-sky-400/50 bg-sky-400/15 text-sky-200"
                        : "border-white/[0.1] bg-white/[0.03] text-slate-200 hover:bg-white/[0.07]"
                    )}
                  >
                    {isCompared ? "Comparing" : "Compare"}
                  </button>
                </div>
              </div>
            );
          })}

          {/* Card 3: Provider adapters */}
          <div className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#060B16] p-4">
            <div>
              <div className="text-xs font-semibold text-white">
                Provider adapters
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-slate-400">
                Native commercial directories and quotation services connect
                here. Quotation and availability states appear only through a
                supported integration.
              </p>
            </div>
            <div className="mt-4">
              <StatusBadge tone="amber">No adapter connected</StatusBadge>
            </div>
          </div>
        </div>
      </section>

      {/* 4. Logistics & Infrastructure Discovery */}
      <section className="space-y-4 rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5">
        <div>
          <h2 className="text-sm font-semibold text-white">
            Logistics &amp; Infrastructure Discovery
          </h2>
          <p className="text-[11px] text-slate-400">
            Public geographic data is not bookable transport capacity.
          </p>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#060B16] p-4 space-y-4">
          <div className="flex flex-wrap items-center gap-1.5">
            {LOGISTICS_MODES.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => {
                  setLogisticsMode(m);
                  void fetchDiscovery({ mode: m });
                }}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs transition",
                  logisticsMode === m
                    ? "bg-sky-400 font-semibold text-slate-950"
                    : "border border-white/[0.08] bg-[#040812] text-slate-300 hover:text-white"
                )}
              >
                {m}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label className="mb-1 block text-[10px] text-slate-400">
                Origin
              </label>
              <input
                type="text"
                value={originInput}
                onChange={(e) => setOriginInput(e.target.value)}
                placeholder="City, port or region (e.g. East Asia)"
                className="w-full rounded-lg border border-white/[0.08] bg-[#040812] px-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-[10px] text-slate-400">
                Destination
              </label>
              <input
                type="text"
                value={destinationInput}
                onChange={(e) => setDestinationInput(e.target.value)}
                placeholder="California / US West Coast"
                className="w-full rounded-lg border border-white/[0.08] bg-[#040812] px-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-[10px] text-slate-400">
                Cargo type
              </label>
              <input
                type="text"
                value={cargoType}
                onChange={(e) => setCargoType(e.target.value)}
                className="w-full rounded-lg border border-white/[0.08] bg-[#040812] px-3 py-2 text-xs text-slate-200 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-[10px] text-slate-400">
                Quantity
              </label>
              <input
                type="text"
                value={quantityInput}
                onChange={(e) => setQuantityInput(e.target.value)}
                placeholder="e.g. TEU"
                className="w-full rounded-lg border border-white/[0.08] bg-[#040812] px-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none"
              />
            </div>
            <div className="flex items-end">
              <button
                type="button"
                onClick={() => void fetchDiscovery()}
                className="w-full rounded-lg bg-emerald-400 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-300"
              >
                Find options
              </button>
            </div>
          </div>

          {/* 4-Step Pipeline Cards */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                step: "1 · ROUTE",
                desc: "Confirm origin and destination.",
              },
              {
                step: "2 · PORTS",
                desc: "Mapped ports and terminals.",
              },
              {
                step: "3 · PROVIDERS",
                desc: "Forwarders and service providers with published details.",
              },
              {
                step: "4 · SHORTLIST",
                desc: "Save, compare, draft request quotations. Rates and capacities come from corridor benchmarks.",
              },
            ].map((card) => (
              <div
                key={card.step}
                className="rounded-xl border border-white/[0.07] bg-[#040812] p-3"
              >
                <div className="font-mono text-[10px] font-semibold text-slate-300">
                  {card.step}
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                  {card.desc}
                </p>
              </div>
            ))}
          </div>

          {/* Matching Benchmark Corridors */}
          {data && data.logistics_options.length > 0 && (
            <div className="space-y-2 border-t border-white/[0.07] pt-3">
              <div className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
                Matching Freight Benchmark Corridors ({data.logistics_options.length})
              </div>
              <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                {data.logistics_options.map((opt) => {
                  const saved = savedRoutes.some((r) => r.id === opt.id);
                  return (
                    <div
                      key={opt.id}
                      className="flex items-center justify-between rounded-xl border border-white/[0.07] bg-[#040812] px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <div className="flex items-center gap-2 font-medium text-white">
                          <Ship className="h-3.5 w-3.5 text-sky-400" />
                          <span>
                            {opt.origin_region} → {opt.destination_region}
                          </span>
                          <StatusBadge tone="cyan">
                            {opt.transport_mode}
                          </StatusBadge>
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-slate-400">
                          Std: ${opt.standard_cost_per_unit_usd}/u (
                          {opt.standard_transit_days}d) · Exp: $
                          {opt.expedited_cost_per_unit_usd}/u (
                          {opt.expedited_transit_days}d) · {opt.market_index}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => toggleSaveRoute(opt)}
                        className="rounded-lg border border-white/[0.1] px-2.5 py-1 text-[11px] text-sky-300 hover:bg-white/[0.05]"
                      >
                        {saved ? "Saved ✓" : "Save"}
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </section>

      {/* 5. Market Conditions & Trade Intelligence */}
      <section className="space-y-3 rounded-2xl border border-white/[0.08] bg-[#040812]/85 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Market Conditions &amp; Trade Intelligence
            </h2>
            <p className="text-[11px] text-slate-400">
              Country-level trade flows are not individual supplier
              relationships.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {(["Reported", "Published", "Modelled", "Estimated"] as const).map(
              (b) => (
                <StatusBadge key={b} tone={BASIS_TONE[b]}>
                  {b}
                </StatusBadge>
              )
            )}
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-white/[0.08] bg-[#060B16]">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-white/[0.08] text-[11px] text-slate-400">
                <th className="px-4 py-2.5 font-medium">Indicator</th>
                <th className="px-4 py-2.5 font-medium">(Country A / Value)</th>
                <th className="px-4 py-2.5 font-medium">(Country B / Scope)</th>
                <th className="px-4 py-2.5 font-medium">Basis</th>
                <th className="px-4 py-2.5 font-medium">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {data?.trade_indicators.map((row) => (
                <tr key={row.indicator} className="hover:bg-white/[0.02]">
                  <td className="px-4 py-2.5 text-slate-200">{row.indicator}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-300">
                    {row.country_a}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-slate-400">
                    {row.country_b}
                  </td>
                  <td className="px-4 py-2.5">
                    <StatusBadge tone={BASIS_TONE[row.basis] ?? "slate"}>
                      {row.basis}
                    </StatusBadge>
                  </td>
                  <td className="px-4 py-2.5 text-slate-300">{row.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 6. My Market Workspace */}
      <section className="space-y-3">
        <div>
          <h2 className="text-sm font-semibold text-white">
            My Market Workspace
          </h2>
          <p className="text-[11px] text-slate-400">
            Saved items, comparisons and monitoring for your tenant only.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-white/[0.08] bg-[#040812]/85 p-4 lg:col-span-8">
            <div className="flex flex-wrap items-center gap-1.5">
              {WORKSPACE_TABS.map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setWorkspaceTab(tab)}
                  className={cn(
                    "rounded-lg px-3 py-1 text-xs transition",
                    workspaceTab === tab
                      ? "bg-sky-400 font-semibold text-slate-950"
                      : "border border-white/[0.08] bg-[#060B16] text-slate-300 hover:text-white"
                  )}
                >
                  {tab}
                </button>
              ))}
            </div>

            <div className="mt-3 min-h-[56px] text-xs text-slate-400">
              {workspaceTab === "Businesses" &&
                (savedBusinesses.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {savedBusinesses.map((b) => (
                      <span
                        key={b.id}
                        className="rounded-lg border border-amber-400/30 bg-amber-400/10 px-2.5 py-1 text-amber-200"
                      >
                        {b.legal_name}
                      </span>
                    ))}
                  </div>
                ) : (
                  "Nothing saved yet. Items you save are marked as publicly discovered or synthetic fixture until you confirm them."
                ))}
              {workspaceTab === "Ports" &&
                (savedPorts.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {savedPorts.map((p) => (
                      <span
                        key={p.id}
                        className="rounded-lg border border-sky-400/30 bg-sky-400/10 px-2.5 py-1 text-sky-200"
                      >
                        {p.title}
                      </span>
                    ))}
                  </div>
                ) : (
                  "No ports saved yet. Click Save on any result card above."
                ))}
              {workspaceTab === "Routes" &&
                (savedRoutes.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {savedRoutes.map((r) => (
                      <span
                        key={r.id}
                        className="rounded-lg border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-1 text-emerald-200"
                      >
                        {r.origin_region} → {r.destination_region} (
                        {r.transport_mode})
                      </span>
                    ))}
                  </div>
                ) : (
                  "No corridors saved yet."
                ))}
              {workspaceTab === "Searches" &&
                (savedSearches.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {savedSearches.map((s) => (
                      <span
                        key={s}
                        className="rounded-lg border border-white/[0.12] bg-white/[0.04] px-2.5 py-1 text-slate-200"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                ) : (
                  "No saved searches yet."
                ))}
              {(workspaceTab === "Markets" || workspaceTab === "Watchlists") &&
                "No items pinned in this workspace tab yet."}
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-white/[0.06] pt-3 text-[10px]">
              <StatusBadge tone="slate">Merchant confirmed</StatusBadge>
              <StatusBadge tone="cyan">Publicly discovered</StatusBadge>
              <StatusBadge tone="amber">Potential alternative</StatusBadge>
              <StatusBadge tone="slate">Synthetic demo</StatusBadge>
            </div>
          </div>

          <div className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#040812]/85 p-4 lg:col-span-4">
            <div className="text-xs font-semibold text-white">
              Send selection to
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => router.push("/intelligence")}
                className="rounded-lg border border-white/[0.1] bg-[#060B16] px-3 py-1.5 text-xs text-slate-200 hover:bg-white/[0.07]"
              >
                Intelligence
              </button>
              <button
                type="button"
                onClick={handleSendToScenarioLab}
                className="rounded-lg border border-white/[0.1] bg-[#060B16] px-3 py-1.5 text-xs text-slate-200 hover:bg-white/[0.07]"
              >
                Scenario Lab
              </button>
              <button
                type="button"
                onClick={() => router.push("/decision-center")}
                className="rounded-lg border border-white/[0.1] bg-[#060B16] px-3 py-1.5 text-xs text-slate-200 hover:bg-white/[0.07]"
              >
                Decision Center
              </button>
            </div>
            <p className="mt-3 text-[10px] text-slate-500">
              Exports follow each source licence.
            </p>
          </div>
        </div>
      </section>

      {/* 7. Source status */}
      <section className="space-y-3">
        <div>
          <h2 className="text-sm font-semibold text-white">Source status</h2>
          <p className="text-[11px] text-slate-400">
            Provenance and commercial use statuses are visible on every record.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {data?.external_sources.map((src) => (
            <div
              key={src.id}
              className="rounded-xl border border-white/[0.08] bg-[#040812]/85 p-3.5"
            >
              <div className="text-xs font-semibold text-white">{src.name}</div>
              <div className="mt-0.5 text-[11px] text-slate-400">
                {src.description}
              </div>
              <div className="mt-2.5">
                <StatusBadge tone="amber">{src.status}</StatusBadge>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
