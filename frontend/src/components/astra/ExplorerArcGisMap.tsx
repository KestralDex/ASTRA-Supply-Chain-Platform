"use client";

import React, { useEffect, useRef, useState } from "react";
import "@arcgis/core/assets/esri/themes/dark/main.css";
import type { ExplorerGeoFeature } from "@/lib/api";

interface ExplorerArcGisMapProps {
  features: ExplorerGeoFeature[];
  selectedFeature: ExplorerGeoFeature | null;
  onSelectFeature: (feature: ExplorerGeoFeature) => void;
}

const ORIGIN_COLORS: Record<string, [number, number, number, number]> = {
  MERCHANT: [52, 211, 153, 0.9], // emerald-400
  EXTERNAL: [56, 189, 248, 0.9], // sky-400
  DEMONSTRATION: [251, 191, 36, 0.9], // amber-400
  UNCLASSIFIED: [148, 163, 184, 0.9], // slate-400
};

export function ExplorerArcGisMap({
  features,
  selectedFeature,
  onSelectFeature,
}: ExplorerArcGisMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const viewRef = useRef<import("@arcgis/core/views/MapView").default | null>(null);
  const layerRef = useRef<import("@arcgis/core/layers/GraphicsLayer").default | null>(null);
  const modulesRef = useRef<{
    Graphic: typeof import("@arcgis/core/Graphic").default;
    Point: typeof import("@arcgis/core/geometry/Point").default;
    SimpleMarkerSymbol: typeof import("@arcgis/core/symbols/SimpleMarkerSymbol").default;
    PopupTemplate: typeof import("@arcgis/core/PopupTemplate").default;
  } | null>(null);

  const onSelectRef = useRef(onSelectFeature);
  onSelectRef.current = onSelectFeature;

  const featuresRef = useRef(features);
  featuresRef.current = features;

  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);
  const apiKey = process.env.NEXT_PUBLIC_ARCGIS_API_KEY?.trim() || "";

  // Mount ArcGIS Map + MapView once on the client
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let destroyed = false;
    let clickHandle: { remove: () => void } | null = null;
    let localView: import("@arcgis/core/views/MapView").default | null = null;

    async function initMap() {
      try {
        const [
          esriConfigMod,
          MapMod,
          MapViewMod,
          GraphicsLayerMod,
          GraphicMod,
          PointMod,
          SimpleMarkerSymbolMod,
          PopupTemplateMod,
        ] = await Promise.all([
          import("@arcgis/core/config"),
          import("@arcgis/core/Map"),
          import("@arcgis/core/views/MapView"),
          import("@arcgis/core/layers/GraphicsLayer"),
          import("@arcgis/core/Graphic"),
          import("@arcgis/core/geometry/Point"),
          import("@arcgis/core/symbols/SimpleMarkerSymbol"),
          import("@arcgis/core/PopupTemplate"),
        ]);

        if (destroyed || !containerRef.current) return;

        const esriConfig = esriConfigMod.default;
        if (apiKey) {
          esriConfig.apiKey = apiKey;
        }

        const Map = MapMod.default;
        const MapView = MapViewMod.default;
        const GraphicsLayer = GraphicsLayerMod.default;

        modulesRef.current = {
          Graphic: GraphicMod.default,
          Point: PointMod.default,
          SimpleMarkerSymbol: SimpleMarkerSymbolMod.default,
          PopupTemplate: PopupTemplateMod.default,
        };

        const graphicsLayer = new GraphicsLayer({ id: "astra-explorer-geo" });
        layerRef.current = graphicsLayer;

        const map = new Map({
          basemap: apiKey ? "arcgis/dark-gray" : "dark-gray-vector",
          layers: [graphicsLayer],
        });

        localView = new MapView({
          container: containerRef.current,
          map,
          center: [10, 20],
          zoom: 2,
          constraints: {
            minZoom: 1,
          },
          popup: {
            dockEnabled: false,
          },
        });
        viewRef.current = localView;

        clickHandle = localView.on("click", async (event) => {
          if (!localView) return;
          const hit = await localView.hitTest(event, { include: graphicsLayer });
          const graphicHit = hit.results.find((r) => r.type === "graphic");
          if (!graphicHit || !("graphic" in graphicHit)) return;
          const attrs = graphicHit.graphic.attributes as
            | { __featureIndex?: number }
            | undefined;
          const idx = attrs?.__featureIndex;
          if (typeof idx === "number" && featuresRef.current[idx]) {
            onSelectRef.current(featuresRef.current[idx]);
          }
        });

        await localView.when();
        if (!destroyed) {
          setMapError(null);
          setMapReady(true);
        }
      } catch (err) {
        if (!destroyed) {
          setMapError(
            err instanceof Error
              ? err.message
              : "Failed to initialize ArcGIS MapView."
          );
        }
      }
    }

    void initMap();

    return () => {
      destroyed = true;
      clickHandle?.remove();
      localView?.destroy();
      viewRef.current = null;
      layerRef.current = null;
      setMapReady(false);
    };
  }, [apiKey]);

  // Sync plotted features & selected highlight onto GraphicsLayer
  useEffect(() => {
    const view = viewRef.current;
    const layer = layerRef.current;
    const mods = modulesRef.current;
    if (!mapReady || !view || !layer || !mods) return;

    const { Graphic, Point, SimpleMarkerSymbol, PopupTemplate } = mods;
    layer.removeAll();

    const graphics = features.map((feat, idx) => {
      const isSelected =
        selectedFeature?.dataset === feat.dataset &&
        selectedFeature?.line === feat.line;
      const color = isSelected
        ? [52, 211, 153, 1]
        : ORIGIN_COLORS[feat.origin] ?? ORIGIN_COLORS.UNCLASSIFIED;

      return new Graphic({
        geometry: new Point({
          longitude: feat.lon,
          latitude: feat.lat,
        }),
        symbol: new SimpleMarkerSymbol({
          style: "circle",
          color,
          size: isSelected ? 12 : 8,
          outline: {
            color: isSelected ? [255, 255, 255, 1] : [4, 8, 18, 0.9],
            width: isSelected ? 2 : 1,
          },
        }),
        attributes: {
          __featureIndex: idx,
          label: feat.label || feat.dataset,
          dataset: feat.dataset,
          origin: feat.origin,
          source: feat.source || "Local CSV",
          observed: feat.observed || "N/A",
          coords: `${feat.lat.toFixed(4)}, ${feat.lon.toFixed(4)}`,
        },
        popupTemplate: new PopupTemplate({
          title: "{label}",
          content: [
            {
              type: "fields",
              fieldInfos: [
                { fieldName: "dataset", label: "Dataset" },
                { fieldName: "origin", label: "Origin" },
                { fieldName: "source", label: "Source" },
                { fieldName: "observed", label: "Observed" },
                { fieldName: "coords", label: "Coordinates" },
              ],
            },
          ],
        }),
      });
    });

    if (graphics.length > 0) {
      layer.addMany(graphics);
    }
  }, [mapReady, features, selectedFeature]);

  // Zoom smoothly to features when dataset/tab changes
  useEffect(() => {
    const view = viewRef.current;
    const layer = layerRef.current;
    if (!mapReady || !view || !layer || features.length === 0) return;

    const graphics = layer.graphics.toArray();
    if (graphics.length > 0) {
      void view.goTo(graphics, { duration: 400 }).catch(() => {
        // Ignore interrupted animations during rapid tab switching
      });
    }
  }, [mapReady, features]);

  return (
    <div className="relative h-[360px] w-full overflow-hidden rounded-xl border border-white/[0.07] bg-[#050A14]">
      <div ref={containerRef} className="h-full w-full" />

      {!mapReady && !mapError && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-[#050A14]/75 text-xs text-slate-300">
          Loading ArcGIS map...
        </div>
      )}

      {mapError && (
        <div className="absolute inset-0 flex items-center justify-center bg-[#050A14]/90 p-4 text-center">
          <div className="max-w-md rounded-xl border border-rose-400/30 bg-rose-400/10 px-4 py-3 text-xs text-rose-200">
            <div className="font-semibold">ArcGIS MapView could not load</div>
            <p className="mt-1 text-[11px] text-rose-200/80">{mapError}</p>
          </div>
        </div>
      )}

      {mapReady && !mapError && features.length === 0 && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="max-w-xs rounded-xl border border-white/[0.1] bg-[#070C18]/90 px-5 py-3.5 text-center shadow-2xl">
            <div className="text-xs font-semibold text-white">
              No verified locations yet
            </div>
            <p className="mt-1 text-[11px] text-slate-400">
              Add <span className="font-mono text-sky-300">geo</span> metadata
              to a dataset&apos;s{" "}
              <span className="font-mono">.meta.json</span> to map facilities
              or suppliers.
            </p>
          </div>
        </div>
      )}

      <div className="pointer-events-none absolute bottom-2 right-2 rounded border border-white/[0.1] bg-[#070C18]/85 px-2 py-0.5 font-mono text-[10px] text-slate-300">
        {apiKey ? "ArcGIS Dark Gray" : "ArcGIS Fallback Basemap"} ·{" "}
        {features.length} pts
      </div>
    </div>
  );
}
