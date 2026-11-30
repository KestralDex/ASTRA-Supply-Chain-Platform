"""
ASTRA External Disruption Context & Event Schema.

Defines standardized disruption event schemas (hurricanes, port strikes, canal restrictions)
and provides geospatial proximity matching against supply chain nodes and lanes.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from src.network.models import DataSourceType, GeoCoordinate


class DisruptionCategory(str, Enum):
    WEATHER = "WEATHER"
    LABOR_STRIKE = "LABOR_STRIKE"
    PORT_CONGESTION = "PORT_CONGESTION"
    CANAL_BOTTLENECK = "CANAL_BOTTLENECK"
    GEOPOLITICAL = "GEOPOLITICAL"


class DisruptionSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


def haversine_distance_km(coord1: GeoCoordinate, coord2: GeoCoordinate) -> float:
    """Computes the great-circle distance between two points on Earth in kilometers."""
    r = 6371.0  # Earth's mean radius in km

    lat1_rad = math.radians(coord1.lat)
    lon1_rad = math.radians(coord1.lon)
    lat2_rad = math.radians(coord2.lat)
    lon2_rad = math.radians(coord2.lon)

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


@dataclass
class DisruptionEvent:
    event_id: str
    title: str
    category: DisruptionCategory
    severity: DisruptionSeverity
    center_coordinates: GeoCoordinate
    radius_km: float
    estimated_duration_hours: float
    description: str = ""
    affected_node_ids: list[str] = field(default_factory=list)
    impact_start: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    impact_end: str | None = None
    status: str = "ACTIVE"
    data_source: DataSourceType = DataSourceType.SYNTHETIC_DEMO
    metadata: dict[str, Any] = field(default_factory=dict)

    def contains_coordinate(self, coord: GeoCoordinate) -> bool:
        """Determines if a geographic coordinate falls inside this disruption's radius."""
        dist = haversine_distance_km(self.center_coordinates, coord)
        return dist <= self.radius_km

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["severity"] = self.severity.value
        data["data_source"] = self.data_source.value
        data["center_coordinates"] = {
            "lat": self.center_coordinates.lat,
            "lon": self.center_coordinates.lon,
        }
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DisruptionEvent:
        coords = data["center_coordinates"]
        if isinstance(coords, dict):
            geo = GeoCoordinate(lat=float(coords["lat"]), lon=float(coords["lon"]))
        else:
            geo = coords
        return cls(
            event_id=str(data["event_id"]),
            title=str(data["title"]),
            category=DisruptionCategory(data["category"]),
            severity=DisruptionSeverity(data["severity"]),
            center_coordinates=geo,
            radius_km=float(data["radius_km"]),
            estimated_duration_hours=float(data.get("estimated_duration_hours", 24.0)),
            description=str(data.get("description", "")),
            affected_node_ids=list(data.get("affected_node_ids", [])),
            impact_start=str(data.get("impact_start", "")),
            impact_end=data.get("impact_end"),
            status=str(data.get("status", "ACTIVE")),
            data_source=DataSourceType(data.get("data_source", DataSourceType.SYNTHETIC_DEMO.value)),
            metadata=dict(data.get("metadata", {})),
        )
