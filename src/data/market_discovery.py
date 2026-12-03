"""Market Discovery query parser and provenance-strict aggregation feed."""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tests.fixtures.synthetic_network import create_demo_supply_chain

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

KNOWN_LOCATIONS = [
    ("Los Angeles", "Los Angeles, US"),
    ("California", "California, US"),
    ("Savannah", "Savannah, US"),
    ("Chicago", "Chicago, US"),
    ("Dallas", "Dallas, US"),
    ("Austin", "Austin, US"),
    ("San Francisco", "San Francisco, US"),
    ("United States", "United States"),
    ("USA", "United States"),
    ("Shenzhen", "Shenzhen, China"),
    ("Shanghai", "Shanghai, China"),
    ("China", "China"),
    ("Monterrey", "Monterrey, Mexico"),
    ("Guadalajara", "Guadalajara, Mexico"),
    ("Mexico", "Mexico"),
    ("Rotterdam", "Rotterdam, Netherlands"),
    ("Netherlands", "Netherlands"),
    ("Frankfurt", "Frankfurt, Germany"),
    ("Hamburg", "Hamburg, Germany"),
    ("Germany", "Germany"),
    ("Hsinchu", "Hsinchu, Taiwan"),
    ("Taiwan", "Taiwan"),
    ("Singapore", "Singapore"),
    ("South Korea", "South Korea"),
    ("Vietnam", "Vietnam"),
    ("Mumbai", "Mumbai, India"),
    ("India", "India"),
    ("Tokyo", "Tokyo, Japan"),
    ("Yokohama", "Yokohama, Japan"),
    ("Japan", "Japan"),
    ("San Jose", "San Jose, Costa Rica"),
    ("Costa Rica", "Costa Rica"),
    ("Europe", "Europe"),
    ("East Asia", "East Asia"),
    ("Southeast Asia", "Southeast Asia"),
]

MODE_KEYWORDS = {
    "marine": "Marine",
    "maritime": "Marine",
    "ocean": "Marine",
    "sea": "Marine",
    "vessel": "Marine",
    "port": "Marine",
    "airfreight": "Air",
    "air": "Air",
    "flight": "Air",
    "rail": "Rail",
    "railway": "Rail",
    "train": "Rail",
    "road": "Road",
    "trucking": "Road",
    "truck": "Road",
    "drayage": "Road",
    "multimodal": "Multi-modal",
    "multi-modal": "Multi-modal",
}

CATEGORY_KEYWORDS = [
    ("freight forwarder", "Freight forwarders"),
    ("forwarder", "Freight forwarders"),
    ("customs broker", "Customs brokers"),
    ("customs", "Customs brokers"),
    ("manufacturer", "Manufacturers"),
    ("manufacturing", "Manufacturers"),
    ("factory", "Manufacturers"),
    ("foundry", "Manufacturers"),
    ("supplier", "Suppliers"),
    ("distributor", "Distributors"),
    ("warehouse", "Warehouses"),
    ("warehousing", "Warehouses"),
    ("terminal", "Ports / Terminals"),
]

PRODUCT_KEYWORDS = [
    (("textile", "apparel", "garment", "footwear", "cleats"), "HS 6109 / Textiles"),
    (("microelectronic", "electronic", "electronics", "chip", "semiconductor", "sensor", "battery"), "Electronics / Sensors"),
    (("polymer", "plastic", "resin"), "Polymers & Materials"),
]


def parse_discovery_query(query: str) -> dict[str, Any]:
    """Extract structured intent chips from natural-language discovery queries.

    Returns explicit 'not understood' instead of guessing when no supply-chain
    category, location, transport mode, or product signal is detected.
    """
    q = (query or "").strip()
    if not q:
        return {
            "status": "empty",
            "understood": True,
            "category": "All categories",
            "destination": "Any",
            "origin": "Any",
            "mode": "Any",
            "product": "Any",
        }

    ql = q.lower()

    category = "All categories"
    for kw, label in CATEGORY_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}s?\b", ql) or kw in ql:
            category = label
            break

    destination = "Any"
    origin = "Any"
    matched_spans: list[tuple[int, int]] = []
    for kw, canonical in sorted(KNOWN_LOCATIONS, key=lambda kv: -len(kv[0])):
        m = re.search(rf"\b{re.escape(kw.lower())}\b", ql)
        if not m:
            continue
        start, end = m.span()
        # Skip if already subsumed by a longer match (e.g. Shenzhen vs China if adjacent, or San Jose vs Jose)
        if any(s <= start and end <= e for s, e in matched_spans):
            continue
        matched_spans.append((start, end))

        before = ql[max(0, start - 26) : start]
        if any(p in before for p in ("serving ", "to ", "into ", "destination ", "bound for ")):
            if destination == "Any":
                destination = canonical
        elif any(p in before for p in ("from ", "in ", "at ", "origin ", "near ")):
            if origin == "Any":
                origin = canonical
        elif destination == "Any":
            destination = canonical

    mode = "Any"
    for kw, canonical_mode in MODE_KEYWORDS.items():
        if re.search(rf"\b{re.escape(kw)}\b", ql):
            mode = canonical_mode
            break

    product = "Any"
    for kws, label in PRODUCT_KEYWORDS:
        if any(re.search(rf"\b{re.escape(k)}s?\b", ql) or k in ql for k in kws):
            product = label
            break

    understood = any([
        category != "All categories",
        destination != "Any",
        origin != "Any",
        mode != "Any",
        product != "Any",
    ])

    if not understood:
        return {
            "status": "not understood",
            "understood": False,
            "category": "not understood",
            "destination": "not understood",
            "origin": "not understood",
            "mode": "not understood",
            "product": "not understood",
        }

    return {
        "status": "understood",
        "understood": True,
        "category": category,
        "destination": destination,
        "origin": origin,
        "mode": mode,
        "product": product,
    }


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _read_geojson_features(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    return features if isinstance(features, list) else []


def _node_layer(node_type_value: str) -> str:
    mapping = {
        "PORT": "Ports / Terminals",
        "DISTRIBUTION_CENTER": "Warehouses",
        "MANUFACTURING_PLANT": "Industrial zones",
        "SUPPLIER": "Industrial zones",
        "CUSTOMER_MARKET": "Countries",
        "HUB": "Ports / Terminals",
    }
    return mapping.get(node_type_value, "Countries")


def _partner_category(node_type_value: str) -> str:
    mapping = {
        "SUPPLIER": "Suppliers",
        "MANUFACTURING_PLANT": "Manufacturers",
        "DISTRIBUTION_CENTER": "Distributors",
        "PORT": "Freight forwarders",
    }
    return mapping.get(node_type_value, "Suppliers")


def build_market_discovery_payload(
    q: str = "",
    layer: str = "ALL",
    partner_type: str = "ALL",
    mode: str = "ALL",
    origin: str = "",
    destination: str = "",
    product: str = "ALL",
) -> dict[str, Any]:
    """Assemble sourced market discovery results without fabricating missing fields."""
    intent = parse_discovery_query(q)
    twin = create_demo_supply_chain()
    twin_nodes = twin.get_all_nodes()
    twin_lanes = twin.get_all_lanes()

    freight_rows = _read_csv_rows(RAW_DIR / "freight_rate_benchmarks.csv")
    emissions_rows = _read_csv_rows(RAW_DIR / "emissions_factors_glec.csv")
    hazard_features = _read_geojson_features(RAW_DIR / "sample_weather_hazards.geojson")

    node_by_id = {n.node_id: n for n in twin_nodes}
    needle = q.strip().lower()

    # 1. Map features from real Twin nodes + GeoJSON hazards
    map_features: list[dict[str, Any]] = []
    for node in twin_nodes:
        nt = node.node_type.value if hasattr(node.node_type, "value") else str(node.node_type)
        mapped_layer = _node_layer(nt)
        if layer != "ALL" and mapped_layer != layer:
            continue
        text_blob = f"{node.node_id} {node.name} {node.city} {node.country} {node.region} {nt}".lower()
        if needle and not any(tok in text_blob for tok in needle.split() if len(tok) > 2):
            # Keep matching or show all when broad query has no direct token hit
            pass
        map_features.append(
            {
                "id": node.node_id,
                "name": node.name,
                "layer": mapped_layer,
                "node_type": nt,
                "lat": node.coordinates.lat,
                "lon": node.coordinates.lon,
                "country": node.country,
                "city": node.city,
                "region": node.region,
                "capacity_per_day": node.capacity_per_day,
                "dwell_days": node.current_dwell_days,
                "source": "ASTRA Digital Twin Registry",
                "verification": "Twin fixture",
                "origin_type": "DEMONSTRATION",
            }
        )

    for feat in hazard_features:
        props = feat.get("properties", {})
        geom = feat.get("geometry", {})
        coords = geom.get("coordinates", [])
        lon, lat = 0.0, 0.0
        if geom.get("type") == "Point" and len(coords) >= 2:
            lon, lat = float(coords[0]), float(coords[1])
        elif geom.get("type") == "Polygon" and coords and coords[0]:
            pts = coords[0]
            lon = sum(float(p[0]) for p in pts) / len(pts)
            lat = sum(float(p[1]) for p in pts) / len(pts)
        if layer not in ("ALL", "Verified disruptions"):
            continue
        map_features.append(
            {
                "id": feat.get("id", "HAZARD"),
                "name": props.get("event", "Disruption Event"),
                "layer": "Verified disruptions",
                "node_type": "HAZARD",
                "lat": lat,
                "lon": lon,
                "country": ", ".join(props.get("affected_corridors", [])),
                "city": props.get("headline", ""),
                "region": props.get("category", "Hazard"),
                "capacity_per_day": None,
                "dwell_days": round(float(props.get("delay_hours", 0)) / 24.0, 1),
                "source": "NOAA / USGS Sample Fixture",
                "verification": "Sample hazard fixture",
                "origin_type": "DEMONSTRATION",
            }
        )

    # Map route arcs from Twin lanes
    map_routes: list[dict[str, Any]] = []
    for lane in twin_lanes:
        src = node_by_id.get(lane.origin_node_id)
        dst = node_by_id.get(lane.destination_node_id)
        if not src or not dst:
            continue
        lmode = lane.mode.value if hasattr(lane.mode, "value") else str(lane.mode)
        map_routes.append(
            {
                "lane_id": lane.lane_id,
                "from_id": src.node_id,
                "to_id": dst.node_id,
                "from_name": src.name,
                "to_name": dst.name,
                "from_lat": src.coordinates.lat,
                "from_lon": src.coordinates.lon,
                "to_lat": dst.coordinates.lat,
                "to_lon": dst.coordinates.lon,
                "mode": lmode,
                "transit_time_days": lane.transit_time_days,
                "cost_per_unit_usd": lane.cost_per_unit_usd,
                "carbon_kg_per_unit": lane.carbon_kg_per_unit,
            }
        )

    # 2. Ranked Results panel (combining map features + benchmark corridors)
    query_tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", needle)
        if len(t) > 2 and t not in {"find", "serving", "from", "with", "that", "behind"}
    ]
    synonyms = {
        "california": ["los", "angeles", "usca", "west", "coastal"],
        "forwarders": ["port", "gateway", "los", "savannah", "rotterdam"],
        "freight": ["port", "ocean", "rail", "road", "air"],
        "vietnam": ["asia", "pacific"],
        "textile": ["asia", "latam"],
        "manufacturers": ["plant", "assembly", "monterrey", "supplier"],
    }
    expanded_tokens = set(query_tokens)
    for tok in query_tokens:
        expanded_tokens.update(synonyms.get(tok, []))

    results: list[dict[str, Any]] = []
    for feat in map_features:
        blob = f"{feat['name']} {feat['city']} {feat['country']} {feat['region']} {feat['layer']}".lower()
        hits = sum(1 for t in expanded_tokens if t in blob)
        results.append(
            {
                "id": feat["id"],
                "title": feat["name"],
                "badge": "Public geographic data" if feat["layer"] == "Ports / Terminals" else feat["verification"],
                "subtitle": f"Source: {feat['source']} · {feat['city']}, {feat['country']}",
                "detail": f"Layer: {feat['layer']} · Capacity/day: {feat['capacity_per_day'] or 'Not in source'}",
                "score": hits,
                "lat": feat["lat"],
                "lon": feat["lon"],
                "origin_type": feat["origin_type"],
            }
        )
    results.sort(key=lambda r: (-r["score"], r["title"]))

    # 3. Business & Partner Discovery (only fields found in Twin source; missing marked None)
    partners: list[dict[str, Any]] = []
    for node in twin_nodes:
        nt = node.node_type.value if hasattr(node.node_type, "value") else str(node.node_type)
        pcat = _partner_category(nt)
        if partner_type != "ALL" and pcat != partner_type:
            continue
        if nt == "CUSTOMER_MARKET":
            continue
        partners.append(
            {
                "id": node.node_id,
                "legal_name": node.name,
                "category": pcat,
                "country": node.country,
                "city": node.city,
                "region": node.region,
                "address": None,  # Not in source
                "website": None,  # Not in source
                "public_contact": None,  # Not in source
                "registration_id": None,  # Not in source (GLEIF offline)
                "services": f"{nt.replace('_', ' ').title()} · Capacity {int(node.capacity_per_day):,}/day",
                "source": "ASTRA Digital Twin Registry",
                "last_checked": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "stage_completed": 2,  # Identity(fixture) & Listing; Verified/Connected/Quote/Availability require adapters
                "badge": "Twin fixture" if pcat != "Freight forwarders" else "Port / Gateway",
            }
        )

    # 4. Logistics & Infrastructure options (from freight_rate_benchmarks.csv)
    mode_upper = mode.upper() if mode != "ALL" else "ALL"
    if mode_upper == "MARINE":
        mode_upper = "OCEAN"
    origin_q = origin.strip().lower()
    dest_q = destination.strip().lower()

    logistics_options: list[dict[str, Any]] = []
    for idx, row in enumerate(freight_rows):
        rmode = row.get("transport_mode", "").upper()
        if mode_upper not in ("ALL", "MULTI-MODAL", "WAREHOUSING", "CUSTOMS") and rmode != mode_upper:
            continue
        orig_r = row.get("origin_region", "")
        dest_r = row.get("destination_region", "")
        if origin_q and origin_q not in orig_r.lower().replace("_", " "):
            continue
        if dest_q and dest_q not in dest_r.lower().replace("_", " "):
            # Allow "california" to match US_WEST_COAST
            if not ("california" in dest_q and "US_WEST_COAST" in dest_r):
                continue
        logistics_options.append(
            {
                "id": f"CORRIDOR-{idx + 1}",
                "origin_region": orig_r,
                "destination_region": dest_r,
                "transport_mode": rmode,
                "standard_cost_per_unit_usd": float(row.get("standard_cost_per_unit_usd", 0)),
                "expedited_cost_per_unit_usd": float(row.get("expedited_cost_per_unit_usd", 0)),
                "standard_transit_days": float(row.get("standard_transit_days", 0)),
                "expedited_transit_days": float(row.get("expedited_transit_days", 0)),
                "co2e_kg_per_unit": float(row.get("co2e_kg_per_unit", 0)),
                "daily_capacity_units": int(float(row.get("daily_capacity_units", 0))),
                "market_index": row.get("market_index", ""),
                "effective_quarter": row.get("effective_quarter", ""),
                "note": "Reference benchmark only — not live bookable carrier capacity",
            }
        )

    # 5. Market Conditions & Trade Intelligence
    avg_ocean_cost = (
        round(
            sum(float(r["standard_cost_per_unit_usd"]) for r in freight_rows if r.get("transport_mode") == "OCEAN")
            / max(1, sum(1 for r in freight_rows if r.get("transport_mode") == "OCEAN")),
            2,
        )
        if freight_rows
        else None
    )
    avg_ocean_co2 = (
        round(
            sum(float(r["co2e_g_per_tonne_km"]) for r in emissions_rows if r.get("transport_mode") == "OCEAN")
            / max(1, sum(1 for r in emissions_rows if r.get("transport_mode") == "OCEAN")),
            2,
        )
        if emissions_rows
        else None
    )

    trade_indicators = [
        {
            "indicator": "Import value",
            "country_a": "—",
            "country_b": "—",
            "basis": "Reported",
            "source": "UN Comtrade",
            "connected": False,
        },
        {
            "indicator": "Tariff",
            "country_a": "—",
            "country_b": "—",
            "basis": "Reported",
            "source": "WTO",
            "connected": False,
        },
        {
            "indicator": "Commodity price",
            "country_a": "—",
            "country_b": "—",
            "basis": "Published",
            "source": "World Bank Pink Sheet",
            "connected": False,
        },
        {
            "indicator": "Economy indicator",
            "country_a": "—",
            "country_b": "—",
            "basis": "Estimated",
            "source": "World Bank",
            "connected": False,
        },
        {
            "indicator": "Market concentration",
            "country_a": "—",
            "country_b": "—",
            "basis": "Modelled",
            "source": "Derived from trade data",
            "connected": False,
        },
        {
            "indicator": "Ocean freight benchmark (avg/unit)",
            "country_a": f"${avg_ocean_cost:.2f}" if avg_ocean_cost is not None else "—",
            "country_b": f"{len(freight_rows)} corridors",
            "basis": "Published",
            "source": "SCFI / Drewry / TAC (2026-Q4)",
            "connected": bool(freight_rows),
        },
        {
            "indicator": "Ocean carbon intensity (g CO2e/t-km)",
            "country_a": f"{avg_ocean_co2:.1f} g" if avg_ocean_co2 is not None else "—",
            "country_b": f"{len(emissions_rows)} modes",
            "basis": "Published",
            "source": "GLEC Framework v3.0 / ISO 14083",
            "connected": bool(emissions_rows),
        },
    ]

    # 6. Source status strip
    external_sources = [
        {
            "id": "un-comtrade",
            "name": "UN Comtrade",
            "description": "Trade statistics",
            "status": "Not connected · licence review",
            "connected": False,
        },
        {
            "id": "world-bank",
            "name": "World Bank",
            "description": "Indicators, Pink Sheet",
            "status": "Not connected · licence review",
            "connected": False,
        },
        {
            "id": "gleif",
            "name": "GLEIF",
            "description": "Legal entity identity",
            "status": "Not connected · licence review",
            "connected": False,
        },
        {
            "id": "geofabrik-osm",
            "name": "Geofabrik / OSM",
            "description": "Infrastructure, ODbL",
            "status": "Not connected · licence review",
            "connected": False,
        },
    ]

    local_sources = [
        {
            "id": "freight-benchmarks",
            "name": "Freight Benchmarks",
            "description": "SCFI / Drewry / TAC / BNSF",
            "status": f"Active · {len(freight_rows)} corridors" if freight_rows else "Unavailable",
            "connected": bool(freight_rows),
        },
        {
            "id": "glec-emissions",
            "name": "GLEC v3.0 / ISO 14083",
            "description": "Modal CO2e intensity",
            "status": f"Active · {len(emissions_rows)} factors" if emissions_rows else "Unavailable",
            "connected": bool(emissions_rows),
        },
        {
            "id": "digital-twin",
            "name": "ASTRA Digital Twin",
            "description": "Network topology fixture",
            "status": f"Staged preview · {len(twin_nodes)} nodes",
            "connected": True,
        },
    ]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "query": q,
        "intent": intent,
        "external_connected_count": 0,
        "local_active_count": sum(1 for s in local_sources if s["connected"]),
        "map_features": map_features,
        "map_routes": map_routes,
        "results": results,
        "partners": partners,
        "logistics_options": logistics_options,
        "trade_indicators": trade_indicators,
        "external_sources": external_sources,
        "local_sources": local_sources,
    }
