"""
ASTRA Supply Chain Digital Twin Graph Engine.

Provides an in-memory directed multi-graph representation of the supply chain network,
supporting upstream dependency analysis, downstream disruption tracing, shortest-path
routing, bottleneck detection, and multimodal detour calculations.

Designed for high-throughput Python execution with optional NetworkX interop.
"""

from __future__ import annotations

import heapq
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Iterable

from src.network.models import (
    ActiveShipment,
    DataSourceType,
    GeoCoordinate,
    NodeType,
    SupplyChainNode,
    TransportLane,
    TransportMode,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class NetworkMetrics:
    total_nodes: int
    total_lanes: int
    nodes_by_type: dict[str, int]
    lanes_by_mode: dict[str, int]
    isolated_nodes: list[str]
    bottleneck_nodes: list[str]
    average_degree: float


class SupplyChainTwin:
    """Directed Multi-Modal Supply Chain Network Graph."""

    def __init__(self, name: str = "ASTRA-Digital-Twin") -> None:
        self.name = name
        self._nodes: dict[str, SupplyChainNode] = {}
        self._lanes: dict[str, TransportLane] = {}
        # Adjacency: origin -> {dest: [lane_id, ...]}
        self._out_edges: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        # Reverse Adjacency: dest -> {origin: [lane_id, ...]}
        self._in_edges: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        # Active shipments currently mapped to this network
        self._shipments: dict[str, ActiveShipment] = {}
        # Memoization caches
        self._upstream_cache: dict[tuple[str, int], set[str]] = {}
        self._downstream_cache: dict[tuple[str, int], set[str]] = {}
        self._path_cache: dict[tuple[Any, ...], tuple[list[str], list[str], float] | None] = {}

    def _invalidate_caches(self) -> None:
        self._upstream_cache.clear()
        self._downstream_cache.clear()
        self._path_cache.clear()

    def add_node(self, node: SupplyChainNode) -> None:
        """Add a physical supply chain node."""
        self._invalidate_caches()
        self._nodes[node.node_id] = node

    def add_lane(self, lane: TransportLane) -> None:
        """Add a transport lane connecting two existing nodes."""
        if lane.origin_node_id not in self._nodes:
            raise KeyError(f"Origin node '{lane.origin_node_id}' does not exist in graph.")
        if lane.destination_node_id not in self._nodes:
            raise KeyError(f"Destination node '{lane.destination_node_id}' does not exist in graph.")

        self._invalidate_caches()
        self._lanes[lane.lane_id] = lane
        self._out_edges[lane.origin_node_id][lane.destination_node_id].append(lane.lane_id)
        self._in_edges[lane.destination_node_id][lane.origin_node_id].append(lane.lane_id)

    def add_shipment(self, shipment: ActiveShipment) -> None:
        """Register an active shipment in transit across the network."""
        self._shipments[shipment.shipment_id] = shipment

    def get_node(self, node_id: str) -> SupplyChainNode | None:
        return self._nodes.get(node_id)

    def get_lane(self, lane_id: str) -> TransportLane | None:
        return self._lanes.get(lane_id)

    def get_all_nodes(self) -> list[SupplyChainNode]:
        return list(self._nodes.values())

    def get_all_lanes(self) -> list[TransportLane]:
        return list(self._lanes.values())

    def get_all_shipments(self) -> list[ActiveShipment]:
        return list(self._shipments.values())

    # --- TOPOLOGICAL QUERIES ---

    def get_upstream_dependencies(self, node_id: str, max_depth: int = 10) -> set[str]:
        """
        Recursively traverse predecessors to find all upstream suppliers, plants,
        and intermediary ports that feed into the target node.
        """
        if node_id not in self._nodes:
            return set()

        cache_key = (node_id, max_depth)
        if cache_key in self._upstream_cache:
            return set(self._upstream_cache[cache_key])

        visited: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(node_id, 0)])

        while queue:
            curr, depth = queue.popleft()
            if depth >= max_depth:
                continue

            for pred in self._in_edges.get(curr, {}):
                if pred not in visited:
                    visited.add(pred)
                    queue.append((pred, depth + 1))

        self._upstream_cache[cache_key] = set(visited)
        return visited

    def get_downstream_impact(self, node_id: str, max_depth: int = 10) -> set[str]:
        """
        Recursively traverse successors to identify all downstream facilities,
        distribution centers, and customer markets affected if target node fails.
        """
        if node_id not in self._nodes:
            return set()

        cache_key = (node_id, max_depth)
        if cache_key in self._downstream_cache:
            return set(self._downstream_cache[cache_key])

        visited: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(node_id, 0)])

        while queue:
            curr, depth = queue.popleft()
            if depth >= max_depth:
                continue

            for succ in self._out_edges.get(curr, {}):
                if succ not in visited:
                    visited.add(succ)
                    queue.append((succ, depth + 1))

        self._downstream_cache[cache_key] = set(visited)
        return visited

    def get_impacted_shipments_for_node(self, disrupted_node_id: str) -> list[ActiveShipment]:
        """Find active shipments that originate, terminate, or currently reside at disrupted node."""
        downstream = self.get_downstream_impact(disrupted_node_id)
        affected: list[ActiveShipment] = []

        for shipment in self._shipments.values():
            if (
                shipment.current_node_id == disrupted_node_id
                or shipment.destination_node_id == disrupted_node_id
                or shipment.destination_node_id in downstream
            ):
                affected.append(shipment)
        return affected

    def get_impacted_shipments_for_lane(self, disrupted_lane_id: str) -> list[ActiveShipment]:
        """Find active shipments currently routed across a disrupted lane."""
        return [s for s in self._shipments.values() if s.active_lane_id == disrupted_lane_id]

    def find_shortest_path(
        self,
        origin_id: str,
        destination_id: str,
        weight_attribute: str = "transit_time_days",
        excluded_nodes: set[str] | None = None,
        excluded_lanes: set[str] | None = None,
    ) -> tuple[list[str], list[str], float] | None:
        """
        Dijkstra shortest path algorithm.
        Returns: (node_path, lane_path, total_weight) or None if unreachable.
        """
        if origin_id not in self._nodes or destination_id not in self._nodes:
            return None

        cache_key = (
            origin_id,
            destination_id,
            weight_attribute,
            frozenset(excluded_nodes) if excluded_nodes else None,
            frozenset(excluded_lanes) if excluded_lanes else None,
        )
        if cache_key in self._path_cache:
            res = self._path_cache[cache_key]
            if res is None:
                return None
            return list(res[0]), list(res[1]), res[2]

        excluded_nodes = excluded_nodes or set()
        excluded_lanes = excluded_lanes or set()

        if origin_id in excluded_nodes or destination_id in excluded_nodes:
            self._path_cache[cache_key] = None
            return None

        distances: dict[str, float] = {origin_id: 0.0}
        previous: dict[str, tuple[str, str, float]] = {}  # target -> (prev_node, lane_id, edge_cost)
        heap: list[tuple[float, str]] = [(0.0, origin_id)]

        while heap:
            curr_dist, curr_node = heapq.heappop(heap)

            if curr_node == destination_id:
                break

            if curr_dist > distances.get(curr_node, float("inf")):
                continue

            for next_node, lane_ids in self._out_edges.get(curr_node, {}).items():
                if next_node in excluded_nodes:
                    continue

                for lane_id in lane_ids:
                    if lane_id in excluded_lanes:
                        continue
                    lane = self._lanes[lane_id]
                    if not lane.is_active:
                        continue

                    # Calculate weight based on attribute
                    if weight_attribute == "transit_time_days":
                        w = lane.transit_time_days * lane.congestion_factor
                    elif weight_attribute == "cost_per_unit_usd":
                        w = lane.cost_per_unit_usd
                    elif weight_attribute == "carbon_kg_per_unit":
                        w = lane.carbon_kg_per_unit
                    else:
                        w = 1.0

                    new_dist = curr_dist + w
                    if new_dist < distances.get(next_node, float("inf")):
                        distances[next_node] = new_dist
                        previous[next_node] = (curr_node, lane_id, w)
                        heapq.heappush(heap, (new_dist, next_node))

        if destination_id not in distances:
            self._path_cache[cache_key] = None
            return None

        # Reconstruct path
        node_path: list[str] = [destination_id]
        lane_path: list[str] = []
        curr = destination_id

        while curr != origin_id:
            prev_node, lane_id, _ = previous[curr]
            lane_path.append(lane_id)
            node_path.append(prev_node)
            curr = prev_node

        node_path.reverse()
        lane_path.reverse()
        result = (node_path, lane_path, distances[destination_id])
        self._path_cache[cache_key] = result
        return list(node_path), list(lane_path), distances[destination_id]

    def compute_network_metrics(self) -> NetworkMetrics:
        """Compute structural health and topological bottleneck metrics."""
        nodes_by_type: dict[str, int] = defaultdict(int)
        for n in self._nodes.values():
            nodes_by_type[n.node_type.value] += 1

        lanes_by_mode: dict[str, int] = defaultdict(int)
        for l in self._lanes.values():
            lanes_by_mode[l.mode.value] += 1

        isolated: list[str] = []
        bottlenecks: list[str] = []
        degrees: list[int] = []

        for node_id in self._nodes:
            in_deg = sum(len(lanes) for lanes in self._in_edges.get(node_id, {}).values())
            out_deg = sum(len(lanes) for lanes in self._out_edges.get(node_id, {}).values())
            total_deg = in_deg + out_deg
            degrees.append(total_deg)

            if total_deg == 0:
                isolated.append(node_id)
            # A bottleneck is a node with high betweenness or high flow ratio
            # (e.g. single port connecting multi suppliers to all DCs)
            if in_deg >= 2 and out_deg >= 2 and total_deg >= 5:
                bottlenecks.append(node_id)

        avg_degree = sum(degrees) / max(len(degrees), 1)

        return NetworkMetrics(
            total_nodes=len(self._nodes),
            total_lanes=len(self._lanes),
            nodes_by_type=dict(nodes_by_type),
            lanes_by_mode=dict(lanes_by_mode),
            isolated_nodes=isolated,
            bottleneck_nodes=bottlenecks,
            average_degree=round(avg_degree, 2),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize complete digital twin state to JSON-compatible dictionary."""
        return {
            "name": self.name,
            "nodes": [n.to_dict() for n in self._nodes.values()],
            "lanes": [l.to_dict() for l in self._lanes.values()],
            "shipments": [s.to_dict() for s in self._shipments.values()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SupplyChainTwin:
        twin = cls(name=data.get("name", "ASTRA-Digital-Twin"))
        for n_data in data.get("nodes", []):
            twin.add_node(SupplyChainNode.from_dict(n_data))
        for l_data in data.get("lanes", []):
            twin.add_lane(TransportLane.from_dict(l_data))
        for s_data in data.get("shipments", []):
            twin.add_shipment(ActiveShipment.from_dict(s_data))
        return twin
