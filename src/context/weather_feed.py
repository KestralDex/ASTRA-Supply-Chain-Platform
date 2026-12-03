"""
Real-Time & Cached Weather Hazard Geofencing Adapter for ASTRA.

Translates NOAA severe weather alerts and USGS seismic GeoJSON feeds into
spatial disruption events that intersect with Digital Twin nodes and corridors.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.context.disruption import (
    DisruptionCategory,
    DisruptionEvent,
    DisruptionSeverity,
)
from src.network.models import GeoCoordinate, SupplyChainNode
from src.network.twin import SupplyChainTwin
from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_HAZARDS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "raw" / "sample_weather_hazards.geojson"
)


@dataclass(frozen=True)
class HazardAlert:
    alert_id: str
    headline: str
    event_type: str
    severity: str
    delay_hours: float
    radius_km: float
    geometry_type: str
    coordinates: list[Any]
    effective: str
    expires: str


def haversine_distance_km(coord1: GeoCoordinate, coord2: GeoCoordinate) -> float:
    """Calculate great-circle distance between two geographic coordinates in kilometers."""
    r_earth = 6371.0  # Earth mean radius in km
    dlat = math.radians(coord2.lat - coord1.lat)
    dlon = math.radians(coord2.lon - coord1.lon)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(coord1.lat))
        * math.cos(math.radians(coord2.lat))
        * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r_earth * c


def _point_on_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float, eps: float = 1e-9) -> bool:
    """Return True if point (px, py) lies on the closed line segment [(x1, y1), (x2, y2)]."""
    cross = (px - x1) * (y2 - y1) - (py - y1) * (x2 - x1)
    if abs(cross) > eps:
        return False
    dot = (px - x1) * (px - x2) + (py - y1) * (py - y2)
    return dot <= eps


def point_in_polygon(point: GeoCoordinate, polygon_coords: list[list[float]]) -> bool:
    """Ray-casting + explicit boundary check to determine if (lon, lat) is inside/on a 2D polygon."""
    x, y = point.lon, point.lat
    inside = False
    n = len(polygon_coords)
    if n < 3:
        return False

    p1x, p1y = polygon_coords[0]
    for i in range(1, n + 1):
        p2x, p2y = polygon_coords[i % n]
        if _point_on_segment(x, y, p1x, p1y, p2x, p2y):
            return True
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    else:
                        xinters = p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y

    return inside


@dataclass(frozen=True)
class GeofenceMatch:
    """Detailed HALO spatial geofence match for a network node."""

    hazard_id: str
    node_id: str
    node_name: str
    distance_km: float
    rule_used: str
    fixture_label: str = "SAMPLE_GEOJSON_FIXTURE"


class WeatherHazardAdapter:
    """Loads weather hazard feeds and performs spatial geofencing against the Digital Twin."""

    def __init__(self, geojson_path: Path | None = None) -> None:
        self.geojson_path = geojson_path or DEFAULT_HAZARDS_PATH
        self.alerts: list[HazardAlert] = []
        self.load_alerts()

    def load_alerts(self) -> list[HazardAlert]:
        """Load alerts from local GeoJSON fixture or cached API stream."""
        if not self.geojson_path.is_file():
            logger.warning("Hazard GeoJSON not found at %s", self.geojson_path)
            return []

        try:
            with open(self.geojson_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            alerts = []
            for feat in data.get("features", []):
                props = feat.get("properties", {})
                geom = feat.get("geometry", {})
                alert = HazardAlert(
                    alert_id=feat.get("id", f"HAZARD-{len(alerts)+1}"),
                    headline=props.get("headline", props.get("event", "Hazard Alert")),
                    event_type=props.get("event", "Severe Hazard"),
                    severity=props.get("severity", "Severe"),
                    delay_hours=float(props.get("delay_hours", 72.0)),
                    radius_km=float(props.get("radius_km", 100.0)),
                    geometry_type=geom.get("type", "Point"),
                    coordinates=geom.get("coordinates", []),
                    effective=props.get("effective", datetime.now(timezone.utc).isoformat()),
                    expires=props.get("expires", ""),
                )
                alerts.append(alert)

            self.alerts = alerts
            logger.info("Loaded %d hazard alerts from %s", len(self.alerts), self.geojson_path)
            return self.alerts
        except Exception as exc:
            logger.error("Failed to parse hazard alerts (%s)", exc)
            return []

    def geofence_nodes_detailed(
        self,
        alert: HazardAlert,
        twin: SupplyChainTwin,
    ) -> list[GeofenceMatch]:
        """Identify Digital Twin nodes inside a hazard footprint with distance, rule, and fixture provenance."""
        all_nodes = twin.get_all_nodes()
        matches: list[GeofenceMatch] = []

        if alert.geometry_type == "Polygon":
            polygon = alert.coordinates[0] if alert.coordinates else []
            for node in all_nodes:
                if not polygon:
                    continue
                is_boundary = any(
                    _point_on_segment(
                        node.coordinates.lon,
                        node.coordinates.lat,
                        polygon[i][0],
                        polygon[i][1],
                        polygon[(i + 1) % len(polygon)][0],
                        polygon[(i + 1) % len(polygon)][1],
                    )
                    for i in range(len(polygon))
                )
                if point_in_polygon(node.coordinates, polygon):
                    matches.append(
                        GeofenceMatch(
                            hazard_id=alert.alert_id,
                            node_id=node.node_id,
                            node_name=node.name,
                            distance_km=0.0,
                            rule_used="POLYGON_BOUNDARY" if is_boundary else "POINT_IN_POLYGON",
                            fixture_label="SAMPLE_GEOJSON_FIXTURE",
                        )
                    )
                else:
                    min_vertex_dist = min(
                        haversine_distance_km(
                            node.coordinates, GeoCoordinate(lat=v[1], lon=v[0])
                        )
                        for v in polygon
                    )
                    if min_vertex_dist <= (alert.radius_km * 0.25):
                        matches.append(
                            GeofenceMatch(
                                hazard_id=alert.alert_id,
                                node_id=node.node_id,
                                node_name=node.name,
                                distance_km=round(min_vertex_dist, 2),
                                rule_used="POLYGON_VERTEX_BUFFER",
                                fixture_label="SAMPLE_GEOJSON_FIXTURE",
                            )
                        )

        elif alert.geometry_type == "Point":
            center_lon, center_lat = alert.coordinates[0], alert.coordinates[1]
            center_coord = GeoCoordinate(lat=center_lat, lon=center_lon)
            for node in all_nodes:
                dist = haversine_distance_km(node.coordinates, center_coord)
                if dist <= alert.radius_km:
                    matches.append(
                        GeofenceMatch(
                            hazard_id=alert.alert_id,
                            node_id=node.node_id,
                            node_name=node.name,
                            distance_km=round(dist, 2),
                            rule_used="HAVERSINE_RADIUS",
                            fixture_label="SAMPLE_GEOJSON_FIXTURE",
                        )
                    )

        return matches

    def geofence_nodes(
        self,
        alert: HazardAlert,
        twin: SupplyChainTwin,
    ) -> list[SupplyChainNode]:
        """Identify Digital Twin nodes situated within the alert's hazard footprint."""
        matched_ids = {m.node_id for m in self.geofence_nodes_detailed(alert, twin)}
        return [n for n in twin.get_all_nodes() if n.node_id in matched_ids]

    def create_disruption_event(
        self,
        alert: HazardAlert,
        impacted_nodes: list[SupplyChainNode],
    ) -> DisruptionEvent:
        """Construct an ASTRA DisruptionEvent from an active hazard alert and its geofenced targets."""
        severity_map = {
            "EXTREME": DisruptionSeverity.CRITICAL,
            "SEVERE": DisruptionSeverity.HIGH,
            "MODERATE": DisruptionSeverity.MEDIUM,
            "MINOR": DisruptionSeverity.LOW,
        }
        severity_enum = severity_map.get(alert.severity.upper(), DisruptionSeverity.HIGH)

        category_enum = DisruptionCategory.WEATHER
        if "quake" in alert.event_type.lower() or "seismic" in alert.event_type.lower():
            category_enum = DisruptionCategory.WEATHER

        node_ids = [n.node_id for n in impacted_nodes]
        
        # Center coordinates
        if alert.geometry_type == "Point" and len(alert.coordinates) >= 2:
            center = GeoCoordinate(lat=float(alert.coordinates[1]), lon=float(alert.coordinates[0]))
        elif alert.geometry_type == "Polygon" and alert.coordinates and len(alert.coordinates[0]) > 0:
            poly = alert.coordinates[0]
            avg_lon = sum(pt[0] for pt in poly) / len(poly)
            avg_lat = sum(pt[1] for pt in poly) / len(poly)
            center = GeoCoordinate(lat=avg_lat, lon=avg_lon)
        else:
            center = GeoCoordinate(lat=33.74, lon=-118.27)

        return DisruptionEvent(
            event_id=f"DISRUPT-{alert.alert_id}",
            title=alert.headline,
            category=category_enum,
            severity=severity_enum,
            center_coordinates=center,
            radius_km=alert.radius_km,
            estimated_duration_hours=alert.delay_hours,
            description=f"Auto-geofenced via {alert.alert_id} ({alert.event_type}). Impacts {len(node_ids)} nodes.",
            affected_node_ids=node_ids,
        )
