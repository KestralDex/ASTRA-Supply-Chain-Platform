"""
Enterprise Supply Chain Digital Twin Loader.

Loads multi-tier network topologies from structured JSON exports into
the in-memory SupplyChainTwin graph.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.network.models import (
    DataSourceType,
    GeoCoordinate,
    NodeType,
    SupplyChainNode,
    TransportLane,
    TransportMode,
)
from src.network.twin import SupplyChainTwin
from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_ENTERPRISE_TOPOLOGY = (
    Path(__file__).resolve().parents[2] / "data" / "raw" / "network_topology_enterprise.json"
)


def load_enterprise_twin(json_path: Path | None = None) -> SupplyChainTwin:
    """Load enterprise multi-tier supply chain topology into a SupplyChainTwin instance."""
    path = json_path or DEFAULT_ENTERPRISE_TOPOLOGY
    if not path.is_file():
        raise FileNotFoundError(f"Enterprise topology JSON not found at {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    twin = SupplyChainTwin(name="Enterprise-Electronics-Twin")

    # 1. Parse & Add Nodes
    for n in data.get("nodes", []):
        raw_type = n.get("node_type", "SUPPLIER").upper()
        try:
            node_type = NodeType(raw_type)
        except ValueError:
            node_type = NodeType.SUPPLIER

        node = SupplyChainNode(
            node_id=n["node_id"],
            name=n.get("name", n["node_id"]),
            node_type=node_type,
            coordinates=GeoCoordinate(
                lat=float(n.get("latitude", 0.0)),
                lon=float(n.get("longitude", 0.0)),
            ),
            country=n.get("country", "Unknown"),
            city=n.get("city", "Unknown"),
            region=n.get("country", "Unknown"),
            operating_status=n.get("operating_status", "ACTIVE"),
            data_source=DataSourceType.SYNTHETIC_DEMO,
        )
        twin.add_node(node)

    # 2. Parse & Add Transport Lanes
    for lane_data in data.get("lanes", []):
        raw_mode = lane_data.get("mode", "OCEAN").upper()
        try:
            mode = TransportMode(raw_mode)
        except ValueError:
            mode = TransportMode.OCEAN

        lane = TransportLane(
            lane_id=lane_data["lane_id"],
            origin_node_id=lane_data["origin_node_id"],
            destination_node_id=lane_data["destination_node_id"],
            mode=mode,
            transit_time_days=float(lane_data.get("transit_time_days", 1.0)),
            cost_per_unit_usd=float(lane_data.get("cost_per_unit_usd", 1.0)),
            carbon_kg_per_unit=float(lane_data.get("co2_per_unit_kg", 0.1)),
            capacity_units_per_day=float(lane_data.get("capacity_units_per_day", 10000.0)),
            distance_km=float(lane_data.get("distance_km", 100.0)),
            is_active=True,
            data_source=DataSourceType.SYNTHETIC_DEMO,
        )
        twin.add_lane(lane)

    logger.info(
        "Successfully loaded enterprise twin '%s' with %d nodes and %d lanes",
        twin.name,
        len(twin.get_all_nodes()),
        len(twin.get_all_lanes()),
    )
    return twin
