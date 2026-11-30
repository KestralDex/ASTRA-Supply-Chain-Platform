"""
ASTRA Supply Chain Network Entity Models.

Defines canonical entity representations for nodes (suppliers, plants, ports,
distribution centers, customer markets), multimodal transport lanes, and
shipments within the Supply Chain Digital Twin.

All records retain explicit data provenance (source, quality status, classification).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class NodeType(str, Enum):
    SUPPLIER = "SUPPLIER"
    MANUFACTURING_PLANT = "MANUFACTURING_PLANT"
    PORT = "PORT"
    AIRPORT = "AIRPORT"
    DISTRIBUTION_CENTER = "DISTRIBUTION_CENTER"
    CUSTOMER_MARKET = "CUSTOMER_MARKET"


class TransportMode(str, Enum):
    ROAD = "ROAD"
    OCEAN = "OCEAN"
    AIR = "AIR"
    RAIL = "RAIL"
    MULTIMODAL = "MULTIMODAL"


class DataSourceType(str, Enum):
    VERIFIED_EXTERNAL = "VERIFIED_EXTERNAL"
    USER_IMPORTED = "USER_IMPORTED"
    SYNTHETIC_DEMO = "SYNTHETIC_DEMO"


@dataclass(frozen=True)
class GeoCoordinate:
    lat: float
    lon: float

    def __post_init__(self) -> None:
        if not (-90.0 <= self.lat <= 90.0):
            raise ValueError(f"Latitude must be between -90 and 90, got {self.lat}")
        if not (-180.0 <= self.lon <= 180.0):
            raise ValueError(f"Longitude must be between -180 and 180, got {self.lon}")


@dataclass
class SupplyChainNode:
    node_id: str
    name: str
    node_type: NodeType
    coordinates: GeoCoordinate
    country: str
    city: str
    region: str
    capacity_per_day: float = 1000.0
    current_dwell_days: float = 0.0
    current_inventory_units: float | None = None
    daily_demand_units: float | None = None
    safety_stock_units: float | None = None
    operating_status: str = "OPERATIONAL"  # OPERATIONAL, CONGESTED, DISRUPTED, CLOSED
    data_source: DataSourceType = DataSourceType.SYNTHETIC_DEMO
    attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def effective_inventory(self) -> float | None:
        """Returns usable inventory from explicit field or attributes fallback."""
        if self.current_inventory_units is not None:
            return self.current_inventory_units
        if "current_inventory_units" in self.attributes:
            return float(self.attributes["current_inventory_units"])
        if "safety_stock_units" in self.attributes:
            return float(self.attributes["safety_stock_units"])
        return None

    @property
    def effective_demand(self) -> float | None:
        """Returns average daily demand from explicit field or attributes fallback."""
        if self.daily_demand_units is not None:
            return self.daily_demand_units
        if "daily_demand_units" in self.attributes:
            return float(self.attributes["daily_demand_units"])
        if "daily_burn_rate_units" in self.attributes:
            return float(self.attributes["daily_burn_rate_units"])
        return None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["node_type"] = self.node_type.value
        data["data_source"] = self.data_source.value
        data["coordinates"] = {"lat": self.coordinates.lat, "lon": self.coordinates.lon}
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SupplyChainNode:
        coords = data["coordinates"]
        if isinstance(coords, dict):
            geo = GeoCoordinate(lat=float(coords["lat"]), lon=float(coords["lon"]))
        else:
            geo = coords
        return cls(
            node_id=str(data["node_id"]),
            name=str(data["name"]),
            node_type=NodeType(data["node_type"]),
            coordinates=geo,
            country=str(data["country"]),
            city=str(data["city"]),
            region=str(data["region"]),
            capacity_per_day=float(data.get("capacity_per_day", 1000.0)),
            current_dwell_days=float(data.get("current_dwell_days", 0.0)),
            current_inventory_units=(
                float(data["current_inventory_units"])
                if data.get("current_inventory_units") is not None
                else None
            ),
            daily_demand_units=(
                float(data["daily_demand_units"])
                if data.get("daily_demand_units") is not None
                else None
            ),
            safety_stock_units=(
                float(data["safety_stock_units"])
                if data.get("safety_stock_units") is not None
                else None
            ),
            operating_status=str(data.get("operating_status", "OPERATIONAL")),
            data_source=DataSourceType(data.get("data_source", DataSourceType.SYNTHETIC_DEMO.value)),
            attributes=dict(data.get("attributes", {})),
        )


@dataclass
class TransportLane:
    lane_id: str
    origin_node_id: str
    destination_node_id: str
    mode: TransportMode
    transit_time_days: float
    cost_per_unit_usd: float
    carbon_kg_per_unit: float
    capacity_units_per_day: float = 5000.0
    distance_km: float = 500.0
    is_active: bool = True
    congestion_factor: float = 1.0  # 1.0 = normal, > 1.0 = delayed
    data_source: DataSourceType = DataSourceType.SYNTHETIC_DEMO
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["mode"] = self.mode.value
        data["data_source"] = self.data_source.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TransportLane:
        return cls(
            lane_id=str(data["lane_id"]),
            origin_node_id=str(data["origin_node_id"]),
            destination_node_id=str(data["destination_node_id"]),
            mode=TransportMode(data["mode"]),
            transit_time_days=float(data["transit_time_days"]),
            cost_per_unit_usd=float(data["cost_per_unit_usd"]),
            carbon_kg_per_unit=float(data["carbon_kg_per_unit"]),
            capacity_units_per_day=float(data.get("capacity_units_per_day", 5000.0)),
            distance_km=float(data.get("distance_km", 500.0)),
            is_active=bool(data.get("is_active", True)),
            congestion_factor=float(data.get("congestion_factor", 1.0)),
            data_source=DataSourceType(data.get("data_source", DataSourceType.SYNTHETIC_DEMO.value)),
            attributes=dict(data.get("attributes", {})),
        )


@dataclass
class ActiveShipment:
    shipment_id: str
    order_id: str
    origin_node_id: str
    destination_node_id: str
    current_node_id: str
    active_lane_id: str | None
    item_category: str
    quantity: int
    total_value_usd: float
    scheduled_days: int
    predicted_delay_prob: float = 0.0
    status: str = "IN_TRANSIT"  # IN_TRANSIT, DELAYED, REROUTED, DELIVERED
    data_source: DataSourceType = DataSourceType.SYNTHETIC_DEMO

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["data_source"] = self.data_source.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ActiveShipment:
        return cls(
            shipment_id=str(data["shipment_id"]),
            order_id=str(data["order_id"]),
            origin_node_id=str(data["origin_node_id"]),
            destination_node_id=str(data["destination_node_id"]),
            current_node_id=str(data["current_node_id"]),
            active_lane_id=data.get("active_lane_id"),
            item_category=str(data.get("item_category", "General")),
            quantity=int(data.get("quantity", 1)),
            total_value_usd=float(data.get("total_value_usd", 0.0)),
            scheduled_days=int(data.get("scheduled_days", 3)),
            predicted_delay_prob=float(data.get("predicted_delay_prob", 0.0)),
            status=str(data.get("status", "IN_TRANSIT")),
            data_source=DataSourceType(data.get("data_source", DataSourceType.SYNTHETIC_DEMO.value)),
        )
