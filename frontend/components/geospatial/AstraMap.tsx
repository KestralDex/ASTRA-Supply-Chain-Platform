
"use client";

import { useEffect, useRef, useState } from "react";
import type MapView from "@arcgis/core/views/MapView";

export default function AstraMap() {
  const mapRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let view: MapView | undefined;
    let cancelled = false;

    async function initializeMap() {
      try {
        const apiKey = process.env.NEXT_PUBLIC_ARCGIS_API_KEY;

        if (!apiKey) {
          throw new Error("ArcGIS API key is missing.");
        }

        const [
          { default: esriConfig },
          { default: ArcGISMap },
          { default: MapViewClass },
        ] = await Promise.all([
          import("@arcgis/core/config.js"),
          import("@arcgis/core/Map.js"),
          import("@arcgis/core/views/MapView.js"),
        ]);

        if (cancelled || !mapRef.current) return;

        esriConfig.apiKey = apiKey;

        const map = new ArcGISMap({
          basemap: "arcgis/navigation",
        });

        view = new MapViewClass({
          container: mapRef.current,
          map,
          center: [78.9629, 20.5937],
          zoom: 4,
        });

        await view.when();

        if (cancelled) {
          view.destroy();
          view = undefined;
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to initialize ArcGIS map."
          );
        }
      }
    }

    initializeMap();

    return () => {
      cancelled = true;
      view?.destroy();
    };
  }, []);

  return (
    <div className="relative w-full h-[650px] rounded-xl overflow-hidden">
      <div
        ref={mapRef}
        className="w-full h-full"
      />

      {error && (
        <div className="absolute inset-0 flex items-center justify-center bg-background p-6">
          <p className="text-red-500">{error}</p>
        </div>
      )}
    </div>
  );
}
