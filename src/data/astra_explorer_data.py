#!/usr/bin/env python3
"""Data feed for the ASTRA Data Explorer (standard library only, Python 3.9+).

  python astra_explorer_data.py demo  ./data           write SYNTHETIC sample CSVs
  python astra_explorer_data.py build ./data           write explorer.json
  python astra_explorer_data.py serve ./data           JSON API on 127.0.0.1:8765

Each <name>.csv may have a <name>.meta.json beside it:
  {"title", "description", "category", "source", "origin", "licence", "version",
   "collected_at", "last_updated", "tenant", "transformations": [], "validated": false,
   "date_column", "geo": {"lat", "lon", "label"},
   "links": [{"column", "to_dataset", "to_column", "relation"}]}
origin is MERCHANT, EXTERNAL or DEMONSTRATION. status is VERIFIED, DERIVED,
ESTIMATED, SYNTHETIC or UNAVAILABLE. Anything not supplied stays null.

This is a read-only adapter for previewing the interface. It has no authentication
or tenant isolation; in ASTRA, feed it from the existing ingestion pipeline.
"""
import argparse
import csv
import json
import random
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SENSITIVE = re.compile(r"password|e-?mail|phone|fname|lname|first.?name|last.?name|street|zip|card", re.I)
DATE_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y")
ORIGINS = {"MERCHANT", "EXTERNAL", "DEMONSTRATION"}


def to_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if abs(number) != float("inf") and number == number else None


def to_date(value):
    s = value.strip()
    if not s:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _to_date_with_fmt(value, preferred_fmt=None):
    s = value.strip()
    if not s:
        return None, preferred_fmt
    strptime = datetime.strptime
    if preferred_fmt is not None:
        try:
            return strptime(s, preferred_fmt).date(), preferred_fmt
        except ValueError:
            pass
    for fmt in DATE_FORMATS:
        if fmt == preferred_fmt:
            continue
        try:
            return strptime(s, fmt).date(), fmt
        except ValueError:
            pass
    return None, preferred_fmt


def column_type(name, values):
    has_val = False
    is_date = True
    is_num = not bool(re.search(r"(^|[_ ])(id|code|zip|zipcode)$", name, re.I))
    date_fmt = None

    for v in values:
        if v == "":
            continue
        has_val = True
        if is_date:
            d, date_fmt = _to_date_with_fmt(v, date_fmt)
            if d is None:
                is_date = False
        if is_num and to_number(v) is None:
            is_num = False
        if not is_date and not is_num:
            return "text"

    if not has_val:
        return "empty"
    if is_date:
        return "date"
    if is_num:
        return "number"
    return "text"


def read_csv(path, keep_filter=None):
    path = Path(path)
    encodings = ("latin-1", "utf-8-sig") if path.name == "DataCoSupplyChainDataset.csv" else ("utf-8-sig", "latin-1")
    for encoding in encodings:
        try:
            with open(path, newline="", encoding=encoding) as handle:
                reader = csv.DictReader(handle)
                raw_cols = list(reader.fieldnames or [])
                if keep_filter is not None:
                    cols = [c for c in raw_cols if keep_filter(c)]
                else:
                    cols = raw_cols
                rows = [{c: (r.get(c) or "").strip() for c in cols} for r in reader]
                return raw_cols, rows
        except UnicodeDecodeError:
            continue
    return [], []


def load(folder):
    datasets = {}
    for path in sorted(Path(folder).glob("*.csv")):
        meta_path = path.with_suffix(".meta.json")
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        raw_cols, rows = read_csv(path, keep_filter=lambda c: not SENSITIVE.search(c))
        hidden = [c for c in raw_cols if SENSITIVE.search(c)]
        columns = [c for c in raw_cols if not SENSITIVE.search(c)]
        types = {c: column_type(c, (r[c] for r in rows)) for c in columns}
        origin = str(meta.get("origin", "")).upper()
        datasets[path.stem] = {
            "meta": meta, "columns": columns, "rows": rows, "types": types, "hidden": hidden,
            "origin": origin if origin in ORIGINS else "UNCLASSIFIED",
            "file": path.name,
        }
    return datasets


def profile(key, ds):
    meta, rows, columns, types = ds["meta"], ds["rows"], ds["columns"], ds["types"]
    cells = len(rows) * len(columns)
    missing_counts = {c: 0 for c in columns}
    for r in rows:
        for c in columns:
            if r[c] == "":
                missing_counts[c] += 1
    filled = cells - sum(missing_counts.values())
    duplicates = len(rows) - len({tuple(r.values()) for r in rows})
    date_col = meta.get("date_column") or next((c for c in columns if types[c] == "date"), None)
    min_date = None
    max_date = None
    if date_col:
        date_fmt = None
        for r in rows:
            d, date_fmt = _to_date_with_fmt(r.get(date_col, ""), date_fmt)
            if d is not None:
                if min_date is None or d < min_date:
                    min_date = d
                if max_date is None or d > max_date:
                    max_date = d
    status = "SYNTHETIC" if meta.get("status") == "SYNTHETIC" else meta.get("status", "UNAVAILABLE")
    return {
        "id": key,
        "title": meta.get("title", key.replace("_", " ").title()),
        "description": meta.get("description"),
        "category": meta.get("category", "Uncategorised"),
        "origin": ds["origin"],
        "status": status,
        "record_count": len(rows),
        "columns": [{"name": c, "type": types[c], "missing": missing_counts[c]} for c in columns],
        "hidden_sensitive_columns": ds["hidden"],
        "dimensions": [c for c in columns if types[c] in ("text", "date")],
        "measures": [c for c in columns if types[c] == "number"],
        "observation_period": [min_date.isoformat(), max_date.isoformat()] if min_date and max_date else None,
        "quality": {
            "completeness_pct": round(100 * filled / cells, 2) if cells else None,
            "duplicate_rows": duplicates if rows else None,
        },
        "provenance": {
            "source": meta.get("source"), "file": ds["file"], "version": meta.get("version"),
            "collected_at": meta.get("collected_at"), "last_updated": meta.get("last_updated"),
            "licence": meta.get("licence", "UNVERIFIED"), "tenant": meta.get("tenant"),
            "transformations": meta.get("transformations", []),
        },
        "scenario_lab_ready": meta.get("validated") is True and bool(rows),
    }


def filtered(ds, filters=None, search="", start=None, end=None):
    date_col = ds["meta"].get("date_column") or next((c for c in ds["columns"] if ds["types"][c] == "date"), None)
    needle = search.lower()
    out = []
    for number, row in enumerate(ds["rows"], start=2):  # line 1 is the header
        if any(row.get(c) != v for c, v in (filters or {}).items()):
            continue
        if needle and not any(needle in v.lower() for v in row.values()):
            continue
        if (start or end) and date_col:
            when = to_date(row[date_col])
            if not when or (start and when.isoformat() < start) or (end and when.isoformat() > end):
                continue
        out.append((number, row))
    return out


def records(ds, page=1, size=25, sort=None, descending=False, **query):
    rows = filtered(ds, **query)
    if sort in ds["columns"]:
        convert = {"number": to_number, "date": to_date}.get(ds["types"][sort], str.lower)
        present = [p for p in rows if p[1][sort] != ""]
        present.sort(key=lambda p: convert(p[1][sort]), reverse=descending)
        rows = present + [p for p in rows if p[1][sort] == ""]
    page, size = max(page, 1), min(max(size, 1), 200)
    return {
        "total": len(rows), "page": page, "size": size,
        "rows": [{"values": r, "provenance": {"file": ds["file"], "line": n, "origin": ds["origin"]}}
                 for n, r in rows[(page - 1) * size:page * size]],
    }


def aggregate(ds, dimension, measure=None, how="count", limit=20, **query):
    if dimension not in ds["columns"]:
        raise ValueError(f"unknown dimension: {dimension}")
    if how not in ("count", "sum", "avg", "min", "max"):
        raise ValueError(f"unknown aggregation: {how}")
    if how != "count" and ds["types"].get(measure) != "number":
        raise ValueError("this aggregation needs a numeric measure")
    groups = defaultdict(list)
    for _, row in filtered(ds, **query):
        value = 1 if how == "count" else to_number(row[measure])
        if value is not None:
            groups[row[dimension] or "(missing)"].append(value)
    reduce = {"count": len, "sum": sum, "avg": lambda v: sum(v) / len(v), "min": min, "max": max}[how]
    series = [{"label": k, "value": round(reduce(v), 4)} for k, v in groups.items()]
    if ds["types"][dimension] == "date":
        series.sort(key=lambda s: to_date(s["label"]) or date.min)
        series = series[-limit:]
    else:
        series.sort(key=lambda s: -s["value"])
        series = series[:limit]
    return {"dimension": dimension, "measure": measure, "aggregation": how, "status": "DERIVED", "series": series}


def geography(datasets):
    features = []
    for key, ds in datasets.items():
        geo = ds["meta"].get("geo")
        if not geo:
            continue  # never guess which columns are locations
        for line, row in enumerate(ds["rows"], start=2):
            lat, lon = to_number(row.get(geo["lat"])), to_number(row.get(geo["lon"]))
            if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            features.append({"dataset": key, "line": line, "label": row.get(geo.get("label", "")),
                             "lat": lat, "lon": lon, "origin": ds["origin"], "attributes": row,
                             "source": ds["meta"].get("source"), "observed": ds["meta"].get("collected_at")})
    return features


def relationships(datasets):
    """Only links declared in metadata, matched on exact key values."""
    found = []
    for key, ds in datasets.items():
        for link in ds["meta"].get("links", []):
            target = datasets.get(link["to_dataset"])
            if not target:
                continue
            keys = {r.get(link["to_column"]) for r in target["rows"]} - {"", None}
            values = [r.get(link["column"]) for r in ds["rows"] if r.get(link["column"])]
            matched = sum(v in keys for v in values)
            if matched:
                synthetic = "DEMONSTRATION" in (ds["origin"], target["origin"])
                found.append({"from": key, "to": link["to_dataset"], "relation": link["relation"],
                              "status": "SYNTHETIC" if synthetic else "DERIVED",
                              "evidence": {"key": f'{link["column"]} = {link["to_column"]}',
                                           "matched_rows": matched, "rows_with_key": len(values)}})
    return found


def snapshot(datasets):
    profiles = [profile(k, d) for k, d in datasets.items()]
    by_origin = defaultdict(int)
    for p in profiles:
        by_origin[p["origin"]] += p["record_count"]
    sources = {p["provenance"]["source"] for p in profiles if p["provenance"]["source"]}
    synced = [p["provenance"]["last_updated"] for p in profiles if p["provenance"]["last_updated"]]
    scored = [(p["quality"]["completeness_pct"], p["record_count"]) for p in profiles
              if p["quality"]["completeness_pct"] is not None]
    weight = sum(n for _, n in scored)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "telemetry": {
            "datasets": len(profiles),
            "records": sum(p["record_count"] for p in profiles),
            "connected_sources": len(sources),
            "completeness_pct": round(sum(c * n for c, n in scored) / weight, 2) if weight else None,
            "last_sync": max(synced) if synced else None,
            "records_by_origin": dict(by_origin),
        },
        "datasets": profiles,
        "geography": geography(datasets),
        "relationships": relationships(datasets),
    }


def make_demo(folder, seed=7):
    """Write clearly labelled synthetic data. Never overwrites existing files."""
    rng, root = random.Random(seed), Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    start = date(2025, 1, 1)
    countries = ["India", "Germany", "United States", "Singapore", "Brazil"]
    suppliers = [{"supplier_id": f"SYN-S{i:02}", "name": f"Synthetic Supplier {i}",
                  "country": rng.choice(countries)} for i in range(1, 13)]
    products = [{"product_id": f"SYN-P{i:03}", "name": f"Synthetic Product {i}",
                 "category": rng.choice(["Electronics", "Apparel", "Home", "Industrial"]),
                 "supplier_id": rng.choice(suppliers)["supplier_id"]} for i in range(1, 41)]
    facilities = [{"facility_id": f"SYN-F{i}", "name": f"Synthetic Facility {i}",
                   "latitude": round(rng.uniform(-35, 55), 3), "longitude": round(rng.uniform(-120, 130), 3)}
                  for i in range(1, 7)]
    orders = [{"order_id": f"SYN-O{i:05}", "order_date": (start + timedelta(rng.randrange(365))).isoformat(),
               "country": rng.choice(countries), "product_id": rng.choice(products)["product_id"],
               "shipping_mode": rng.choice(["Air", "Sea", "Road", "Rail"]), "quantity": rng.randint(1, 50),
               "sales_value": round(rng.uniform(20, 2500), 2), "delivery_days": rng.randint(1, 30)}
              for i in range(1, 1001)]
    purchases = [{"po_id": f"SYN-PO{i:04}", "po_date": (start + timedelta(rng.randrange(365))).isoformat(),
                  "supplier_id": rng.choice(suppliers)["supplier_id"], "quantity": rng.randint(50, 900)}
                 for i in range(1, 201)]
    inventory = [{"product_id": p["product_id"], "facility_id": rng.choice(facilities)["facility_id"],
                  "on_hand": rng.randint(0, 800)} for p in products]

    def link(column, to_dataset, to_column, relation):
        return {"column": column, "to_dataset": to_dataset, "to_column": to_column, "relation": relation}

    tables = {
        "suppliers": (suppliers, {}),
        "products": (products, {"links": [link("supplier_id", "suppliers", "supplier_id", "supplied by")]}),
        "facilities": (facilities, {"geo": {"lat": "latitude", "lon": "longitude", "label": "name"}}),
        "orders": (orders, {"date_column": "order_date",
                            "links": [link("product_id", "products", "product_id", "orders")]}),
        "purchase_orders": (purchases, {"date_column": "po_date",
                                        "links": [link("supplier_id", "suppliers", "supplier_id", "placed with")]}),
        "inventory": (inventory, {"links": [link("facility_id", "facilities", "facility_id", "stocked at"),
                                            link("product_id", "products", "product_id", "stock of")]}),
    }
    written = []
    for name, (rows, extra) in tables.items():
        path = root / f"synthetic_{name}.csv"
        if path.exists():
            continue
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        for item in extra.get("links", []):
            item["to_dataset"] = "synthetic_" + item["to_dataset"]
        meta = {"title": "Synthetic " + name.replace("_", " "), "description": "Randomly generated. Not real data.",
                "category": "Demonstration", "source": "ASTRA synthetic generator", "origin": "DEMONSTRATION",
                "status": "SYNTHETIC", "licence": "Synthetic fixture", "version": f"seed-{seed}",
                "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "validated": False, **extra}
        path.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        written.append(path.name)
    return written


def serve(datasets, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                query = {"filters": {k[2:]: v for k, v in q.items() if k.startswith("f.")},
                         "search": q.get("search", ""), "start": q.get("start"), "end": q.get("end")}
                if url.path == "/api/explorer":
                    body, code = snapshot(datasets), 200
                elif url.path == "/api/records":
                    body, code = records(datasets[q["dataset"]], int(q.get("page", 1)), int(q.get("size", 25)),
                                         q.get("sort"), q.get("desc") == "1", **query), 200
                elif url.path == "/api/aggregate":
                    body, code = aggregate(datasets[q["dataset"]], q["dimension"], q.get("measure"),
                                           q.get("agg", "count"), **query), 200
                else:
                    body, code = {"error": "not found"}, 404
            except (KeyError, ValueError) as error:
                body, code = {"error": str(error)}, 400
            payload = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    print(f"Serving on http://127.0.0.1:{port}/api/explorer (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main():
    parser = argparse.ArgumentParser(description="ASTRA Data Explorer data feed")
    parser.add_argument("command", choices=["demo", "build", "serve"])
    parser.add_argument("folder")
    parser.add_argument("--out", default="explorer.json")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.command == "demo":
        print("Wrote:", ", ".join(make_demo(args.folder)) or "nothing (files already exist)")
        return
    datasets = load(args.folder)
    if args.command == "build":
        result = snapshot(datasets)
        Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result["telemetry"], indent=2))
    else:
        serve(datasets, args.port)


if __name__ == "__main__":
    main()
