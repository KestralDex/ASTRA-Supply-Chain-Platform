"""
ASTRA Cascading Disruption Propagation Engine (Milestone 4).

Transforms disruption events at suppliers, ports, or transit corridors into
traceable multi-tier downstream impact chains, calculating propagation delays,
facility Days of Inventory (DOI), projected stockout dates, and deduplicated
financial exposure.
"""

from __future__ import annotations

import uuid
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from src.context.disruption import DisruptionEvent
from src.network.models import (
    ActiveShipment,
    DataSourceType,
    NodeType,
    SupplyChainNode,
    TransportLane,
)
from src.network.twin import SupplyChainTwin
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class InventoryStockoutAnalysis:
    """Detailed inventory coverage and stockout projection for a facility."""

    node_id: str
    node_name: str
    node_type: str
    current_inventory_units: float | None
    daily_demand_units: float | None
    doi_days: float | None
    stockout_projected_day: float | None
    earliest_replenishment_day: float | None
    stockout_occurred: bool
    shortage_duration_days: float
    shortage_quantity_units: float
    estimated_shortage_cost_usd: float
    data_quality: str  # SUFFICIENT_DATA, MISSING_INVENTORY, MISSING_DEMAND, ZERO_DEMAND, ZERO_INVENTORY
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InventoryStockoutAnalysis:
        return cls(**data)


@dataclass
class ImpactedNode:
    """Downstream supply chain entity affected by disruption propagation."""

    node_id: str
    node_name: str
    node_type: str
    level: int  # 0 = origin, 1 = direct successor, 2 = 2nd tier, etc.
    propagation_path: list[str]
    lane_path: list[str]
    accumulated_delay_days: float
    coordinates: dict[str, float] | None
    data_source: str
    inventory_analysis: InventoryStockoutAnalysis | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.inventory_analysis:
            data["inventory_analysis"] = self.inventory_analysis.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ImpactedNode:
        inv_data = data.get("inventory_analysis")
        inv_obj = InventoryStockoutAnalysis.from_dict(inv_data) if inv_data else None
        data_copy = dict(data)
        data_copy["inventory_analysis"] = inv_obj
        return cls(**data_copy)


@dataclass
class ImpactedShipment:
    """Shipment affected along the propagation trajectory."""

    shipment_id: str
    order_id: str
    item_category: str
    quantity: int
    total_value_usd: float
    scheduled_days: int
    current_node_id: str
    destination_node_id: str
    active_lane_id: str | None
    accumulated_delay_days: float
    propagation_path: list[str]
    predicted_delay_prob: float
    delay_exposure_usd: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ImpactedShipment:
        return cls(**data)


@dataclass
class ImpactedOrder:
    """Deduplicated customer order affected by one or more shipments."""

    order_id: str
    total_order_value_usd: float
    shipment_ids: list[str]
    item_categories: list[str]
    max_delay_days: float
    avg_predicted_delay_prob: float
    delay_penalty_exposure_usd: float
    expected_loss_usd: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ImpactedOrder:
        return cls(**data)


@dataclass
class FinancialExposureSummary:
    """Aggregated financial exposure across all impacted orders and facilities."""

    gross_affected_order_value_usd: float
    delay_penalty_exposure_usd: float
    inventory_shortage_exposure_usd: float
    deterministic_scenario_exposure_usd: float
    probability_weighted_expected_loss_usd: float
    confidence_methodology: str
    unique_orders_count: int
    unique_shipments_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FinancialExposureSummary:
        return cls(**data)


@dataclass
class CascadeSimulationResult:
    """Complete, serializable cascading disruption propagation report."""

    simulation_id: str
    disruption_event_id: str
    disruption_title: str
    disruption_category: str
    disruption_severity: str
    initial_shock_days: float
    origin_nodes: list[str]
    max_depth_reached: int
    total_impacted_nodes: int
    total_impacted_shipments: int
    total_impacted_orders: int
    impacted_nodes: list[ImpactedNode]
    impacted_shipments: list[ImpactedShipment]
    impacted_orders: list[ImpactedOrder]
    stockout_facilities: list[InventoryStockoutAnalysis]
    financial_exposure: FinancialExposureSummary
    warnings: list[str]
    execution_timestamp: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "simulation_id": self.simulation_id,
            "disruption_event_id": self.disruption_event_id,
            "disruption_title": self.disruption_title,
            "disruption_category": self.disruption_category,
            "disruption_severity": self.disruption_severity,
            "initial_shock_days": self.initial_shock_days,
            "origin_nodes": list(self.origin_nodes),
            "max_depth_reached": self.max_depth_reached,
            "total_impacted_nodes": self.total_impacted_nodes,
            "total_impacted_shipments": self.total_impacted_shipments,
            "total_impacted_orders": self.total_impacted_orders,
            "impacted_nodes": [n.to_dict() for n in self.impacted_nodes],
            "impacted_shipments": [s.to_dict() for s in self.impacted_shipments],
            "impacted_orders": [o.to_dict() for o in self.impacted_orders],
            "stockout_facilities": [f.to_dict() for f in self.stockout_facilities],
            "financial_exposure": self.financial_exposure.to_dict(),
            "warnings": list(self.warnings),
            "execution_timestamp": self.execution_timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CascadeSimulationResult:
        return cls(
            simulation_id=str(data["simulation_id"]),
            disruption_event_id=str(data["disruption_event_id"]),
            disruption_title=str(data["disruption_title"]),
            disruption_category=str(data["disruption_category"]),
            disruption_severity=str(data["disruption_severity"]),
            initial_shock_days=float(data["initial_shock_days"]),
            origin_nodes=list(data["origin_nodes"]),
            max_depth_reached=int(data["max_depth_reached"]),
            total_impacted_nodes=int(data["total_impacted_nodes"]),
            total_impacted_shipments=int(data["total_impacted_shipments"]),
            total_impacted_orders=int(data["total_impacted_orders"]),
            impacted_nodes=[ImpactedNode.from_dict(n) for n in data["impacted_nodes"]],
            impacted_shipments=[ImpactedShipment.from_dict(s) for s in data["impacted_shipments"]],
            impacted_orders=[ImpactedOrder.from_dict(o) for o in data["impacted_orders"]],
            stockout_facilities=[InventoryStockoutAnalysis.from_dict(f) for f in data["stockout_facilities"]],
            financial_exposure=FinancialExposureSummary.from_dict(data["financial_exposure"]),
            warnings=list(data.get("warnings", [])),
            execution_timestamp=str(data["execution_timestamp"]),
        )


class CascadingEngine:
    """
    Simulation engine calculating how upstream disruptions propagate across
    multimodal network topologies, projecting inventory stockouts and systemic risk.
    """

    def __init__(
        self,
        default_max_depth: int = 6,
        default_time_horizon_days: float = 60.0,
        default_sla_penalty_rate_per_day: float = 0.02,
        default_shortage_unit_cost_usd: float = 25.0,
    ) -> None:
        self.default_max_depth = default_max_depth
        self.default_time_horizon_days = default_time_horizon_days
        self.default_sla_penalty_rate_per_day = default_sla_penalty_rate_per_day
        self.default_shortage_unit_cost_usd = default_shortage_unit_cost_usd

    def simulate(
        self,
        twin: SupplyChainTwin,
        event: DisruptionEvent,
        max_depth: int | None = None,
        time_horizon_days: float | None = None,
        sla_penalty_rate_per_day: float | None = None,
        shortage_unit_cost_usd: float | None = None,
    ) -> CascadeSimulationResult:
        """
        Executes cascading disruption propagation across the digital twin.
        """
        max_depth = max_depth if max_depth is not None else self.default_max_depth
        time_horizon = time_horizon_days if time_horizon_days is not None else self.default_time_horizon_days
        sla_rate = (
            sla_penalty_rate_per_day
            if sla_penalty_rate_per_day is not None
            else self.default_sla_penalty_rate_per_day
        )
        shortage_cost = (
            shortage_unit_cost_usd
            if shortage_unit_cost_usd is not None
            else self.default_shortage_unit_cost_usd
        )

        simulation_id = str(uuid.uuid4())
        warnings: list[str] = []
        now_iso = datetime.now(timezone.utc).isoformat()

        initial_shock_days = round(event.estimated_duration_hours / 24.0, 2)
        if initial_shock_days <= 0:
            initial_shock_days = 1.0
            warnings.append("Event duration was <= 0 hours; defaulted initial shock to 1.0 day.")

        # ---------------------------------------------------------------------
        # 1. Identify Origin Disrupted Nodes
        # ---------------------------------------------------------------------
        origin_node_ids: set[str] = set(event.affected_node_ids)

        # Spatial geofence check for all nodes in twin
        for node in twin.get_all_nodes():
            if node.node_id not in origin_node_ids:
                if event.contains_coordinate(node.coordinates):
                    origin_node_ids.add(node.node_id)

        if not origin_node_ids:
            warnings.append(
                f"Disruption '{event.event_id}' does not intersect any known nodes in the digital twin."
            )
            return self._empty_result(simulation_id, event, initial_shock_days, warnings, now_iso)

        # ---------------------------------------------------------------------
        # 2. Downstream Multi-Tier Propagation (BFS with cycle prevention)
        # ---------------------------------------------------------------------
        # Node tracking: node_id -> {
        #   "node": SupplyChainNode,
        #   "level": int,
        #   "path_nodes": list[str],
        #   "path_lanes": list[str],
        #   "delay_days": float
        # }
        impacted_nodes_map: dict[str, dict[str, Any]] = {}
        max_level_reached = 0

        # Queue items: (current_node_id, accumulated_delay, path_nodes, path_lanes, current_level)
        queue: deque[tuple[str, float, list[str], list[str], int]] = deque()

        for orig_id in origin_node_ids:
            node = twin.get_node(orig_id)
            if not node:
                warnings.append(f"Origin node '{orig_id}' not found in digital twin.")
                continue

            impacted_nodes_map[orig_id] = {
                "node": node,
                "level": 0,
                "path_nodes": [orig_id],
                "path_lanes": [],
                "delay_days": initial_shock_days,
            }
            queue.append((orig_id, initial_shock_days, [orig_id], [], 0))

        while queue:
            curr_id, curr_delay, path_nodes, path_lanes, curr_level = queue.popleft()
            max_level_reached = max(max_level_reached, curr_level)

            if curr_level >= max_depth:
                continue

            # Traverse outgoing lanes
            out_destinations = twin._out_edges.get(curr_id, {})
            for next_node_id, lane_ids in out_destinations.items():
                # Cycle prevention: if next_node is already in this path, stop loop
                if next_node_id in path_nodes:
                    continue

                next_node = twin.get_node(next_node_id)
                if not next_node:
                    continue

                for lane_id in lane_ids:
                    lane = twin.get_lane(lane_id)
                    if not lane or not lane.is_active:
                        continue

                    # The downstream delay is passed through: upstream delay propagates forward
                    # plus incremental transit congestion impact if lane is disrupted
                    propagated_delay = curr_delay * lane.congestion_factor
                    new_path_nodes = path_nodes + [next_node_id]
                    new_path_lanes = path_lanes + [lane_id]
                    new_level = curr_level + 1

                    # If this node was reached before, keep the worst-case (maximum) delay
                    if next_node_id in impacted_nodes_map:
                        existing = impacted_nodes_map[next_node_id]
                        if propagated_delay > existing["delay_days"]:
                            existing["delay_days"] = propagated_delay
                            existing["path_nodes"] = new_path_nodes
                            existing["path_lanes"] = new_path_lanes
                            existing["level"] = min(existing["level"], new_level)
                    else:
                        impacted_nodes_map[next_node_id] = {
                            "node": next_node,
                            "level": new_level,
                            "path_nodes": new_path_nodes,
                            "path_lanes": new_path_lanes,
                            "delay_days": round(propagated_delay, 2),
                        }
                        queue.append((next_node_id, propagated_delay, new_path_nodes, new_path_lanes, new_level))

        # ---------------------------------------------------------------------
        # 3. Inventory Coverage & Stockout Analysis (DOI)
        # ---------------------------------------------------------------------
        stockout_reports: list[InventoryStockoutAnalysis] = []
        all_shipments = twin.get_all_shipments()

        for node_id, data in impacted_nodes_map.items():
            node: SupplyChainNode = data["node_id" if "node_id" in data else "node"]
            accumulated_delay = data["delay_days"]

            # Inventory analysis is applicable to Plants, DCs, and Customer Markets
            if node.node_type in {
                NodeType.MANUFACTURING_PLANT,
                NodeType.DISTRIBUTION_CENTER,
                NodeType.CUSTOMER_MARKET,
            }:
                analysis = self._compute_inventory_doi(
                    node=node,
                    all_shipments=all_shipments,
                    disrupted_nodes=set(impacted_nodes_map.keys()),
                    accumulated_delay_days=accumulated_delay,
                    time_horizon_days=time_horizon,
                    shortage_unit_cost_usd=shortage_cost,
                    warnings=warnings,
                )
                data["inventory_analysis"] = analysis
                if analysis.stockout_occurred:
                    stockout_reports.append(analysis)

        # ---------------------------------------------------------------------
        # 4. Impacted Shipments Discovery & Delay Calculation
        # ---------------------------------------------------------------------
        impacted_shipments_list: list[ImpactedShipment] = []
        traversed_node_ids = set(impacted_nodes_map.keys())

        # Collect all lanes traversed in propagation
        all_traversed_lanes: set[str] = set()
        for data in impacted_nodes_map.values():
            all_traversed_lanes.update(data["path_lanes"])

        for shipment in all_shipments:
            is_impacted = False
            relevant_delay = 0.0
            shipment_path: list[str] = []

            # Case A: Shipment currently resides at an impacted node
            if shipment.current_node_id in traversed_node_ids:
                is_impacted = True
                node_info = impacted_nodes_map[shipment.current_node_id]
                relevant_delay = node_info["delay_days"]
                shipment_path = node_info["path_nodes"]

            # Case B: Shipment is traversing an active lane that connects to an impacted node
            elif shipment.active_lane_id and shipment.active_lane_id in all_traversed_lanes:
                is_impacted = True
                lane = twin.get_lane(shipment.active_lane_id)
                if lane and lane.destination_node_id in traversed_node_ids:
                    node_info = impacted_nodes_map[lane.destination_node_id]
                    relevant_delay = node_info["delay_days"]
                    shipment_path = node_info["path_nodes"]
                else:
                    relevant_delay = initial_shock_days
                    shipment_path = [shipment.current_node_id, shipment.destination_node_id]

            # Case C: Shipment destination is an impacted downstream node
            elif shipment.destination_node_id in traversed_node_ids:
                is_impacted = True
                node_info = impacted_nodes_map[shipment.destination_node_id]
                relevant_delay = node_info["delay_days"]
                shipment_path = node_info["path_nodes"]

            if is_impacted:
                # Contractual delay penalty: SLA rate * days delayed * order value
                delay_exposure = round(
                    min(shipment.total_value_usd, shipment.total_value_usd * relevant_delay * sla_rate),
                    2,
                )
                impacted_shipments_list.append(
                    ImpactedShipment(
                        shipment_id=shipment.shipment_id,
                        order_id=shipment.order_id,
                        item_category=shipment.item_category,
                        quantity=shipment.quantity,
                        total_value_usd=shipment.total_value_usd,
                        scheduled_days=shipment.scheduled_days,
                        current_node_id=shipment.current_node_id,
                        destination_node_id=shipment.destination_node_id,
                        active_lane_id=shipment.active_lane_id,
                        accumulated_delay_days=round(relevant_delay, 2),
                        propagation_path=shipment_path,
                        predicted_delay_prob=shipment.predicted_delay_prob,
                        delay_exposure_usd=delay_exposure,
                    )
                )

        # ---------------------------------------------------------------------
        # 5. Order Deduplication & Systemic Financial Exposure
        # ---------------------------------------------------------------------
        # Multiple shipments or paths may link to the same order_id.
        # Group by order_id to prevent double counting.
        orders_dict: dict[str, list[ImpactedShipment]] = defaultdict(list)
        for s in impacted_shipments_list:
            orders_dict[s.order_id].append(s)

        impacted_orders_list: list[ImpactedOrder] = []
        gross_order_value = 0.0
        total_delay_penalty_exposure = 0.0
        total_probability_weighted_expected_loss = 0.0

        for order_id, shipments in orders_dict.items():
            # Total unique order value is the sum of its distinct shipments
            order_val = sum(s.total_value_usd for s in shipments)
            categories = sorted(list({s.item_category for s in shipments}))
            max_delay = max(s.accumulated_delay_days for s in shipments)
            avg_prob = sum(s.predicted_delay_prob for s in shipments) / len(shipments)

            # Order delay penalty capped at order value
            order_penalty = min(order_val, round(order_val * max_delay * sla_rate, 2))
            expected_loss = round(order_penalty * avg_prob, 2)

            gross_order_value += order_val
            total_delay_penalty_exposure += order_penalty
            total_probability_weighted_expected_loss += expected_loss

            impacted_orders_list.append(
                ImpactedOrder(
                    order_id=order_id,
                    total_order_value_usd=round(order_val, 2),
                    shipment_ids=[s.shipment_id for s in shipments],
                    item_categories=categories,
                    max_delay_days=round(max_delay, 2),
                    avg_predicted_delay_prob=round(avg_prob, 4),
                    delay_penalty_exposure_usd=order_penalty,
                    expected_loss_usd=expected_loss,
                )
            )

        total_shortage_exposure = sum(f.estimated_shortage_cost_usd for f in stockout_reports)
        deterministic_exposure = round(total_delay_penalty_exposure + total_shortage_exposure, 2)

        financial_summary = FinancialExposureSummary(
            gross_affected_order_value_usd=round(gross_order_value, 2),
            delay_penalty_exposure_usd=round(total_delay_penalty_exposure, 2),
            inventory_shortage_exposure_usd=round(total_shortage_exposure, 2),
            deterministic_scenario_exposure_usd=deterministic_exposure,
            probability_weighted_expected_loss_usd=round(total_probability_weighted_expected_loss, 2),
            confidence_methodology=(
                "Deterministic scenario exposure is the sum of maximum delay SLA penalties (capped at order value) "
                "plus unmitigated inventory shortage costs. Expected loss applies the ML model's calibrated "
                "delay probability to each order's exposure. Not a parametric Gaussian trading VaR."
            ),
            unique_orders_count=len(impacted_orders_list),
            unique_shipments_count=len(impacted_shipments_list),
        )

        # ---------------------------------------------------------------------
        # 6. Format Impacted Nodes Output
        # ---------------------------------------------------------------------
        final_impacted_nodes: list[ImpactedNode] = []
        for node_id, data in impacted_nodes_map.items():
            n: SupplyChainNode = data["node"]
            coords_dict = (
                {"lat": n.coordinates.lat, "lon": n.coordinates.lon} if n.coordinates else None
            )
            final_impacted_nodes.append(
                ImpactedNode(
                    node_id=n.node_id,
                    node_name=n.name,
                    node_type=n.node_type.value,
                    level=data["level"],
                    propagation_path=data["path_nodes"],
                    lane_path=data["path_lanes"],
                    accumulated_delay_days=data["delay_days"],
                    coordinates=coords_dict,
                    data_source=n.data_source.value,
                    inventory_analysis=data.get("inventory_analysis"),
                )
            )

        # Sort nodes by level, then by delay descending
        final_impacted_nodes.sort(key=lambda x: (x.level, -x.accumulated_delay_days))

        return CascadeSimulationResult(
            simulation_id=simulation_id,
            disruption_event_id=event.event_id,
            disruption_title=event.title,
            disruption_category=event.category.value,
            disruption_severity=event.severity.value,
            initial_shock_days=initial_shock_days,
            origin_nodes=sorted(list(origin_node_ids)),
            max_depth_reached=max_level_reached,
            total_impacted_nodes=len(final_impacted_nodes),
            total_impacted_shipments=len(impacted_shipments_list),
            total_impacted_orders=len(impacted_orders_list),
            impacted_nodes=final_impacted_nodes,
            impacted_shipments=impacted_shipments_list,
            impacted_orders=impacted_orders_list,
            stockout_facilities=stockout_reports,
            financial_exposure=financial_summary,
            warnings=warnings,
            execution_timestamp=now_iso,
        )

    def _compute_inventory_doi(
        self,
        node: SupplyChainNode,
        all_shipments: list[ActiveShipment],
        disrupted_nodes: set[str],
        accumulated_delay_days: float,
        time_horizon_days: float,
        shortage_unit_cost_usd: float,
        warnings: list[str],
    ) -> InventoryStockoutAnalysis:
        """
        Computes Days of Inventory (DOI), compares against incoming replenishment arrival,
        and determines stockout duration and shortage quantities.
        """
        inv = node.effective_inventory
        demand = node.effective_demand

        # Handle missing data cases explicitly
        if inv is None:
            warnings.append(f"Node '{node.node_id}': Usable inventory records are missing.")
            return InventoryStockoutAnalysis(
                node_id=node.node_id,
                node_name=node.name,
                node_type=node.node_type.value,
                current_inventory_units=None,
                daily_demand_units=demand,
                doi_days=None,
                stockout_projected_day=None,
                earliest_replenishment_day=None,
                stockout_occurred=False,
                shortage_duration_days=0.0,
                shortage_quantity_units=0.0,
                estimated_shortage_cost_usd=0.0,
                data_quality="MISSING_INVENTORY",
                notes="Inventory position unavailable; DOI could not be determined.",
            )

        if demand is None:
            warnings.append(f"Node '{node.node_id}': Daily demand rate records are missing.")
            return InventoryStockoutAnalysis(
                node_id=node.node_id,
                node_name=node.name,
                node_type=node.node_type.value,
                current_inventory_units=inv,
                daily_demand_units=None,
                doi_days=None,
                stockout_projected_day=None,
                earliest_replenishment_day=None,
                stockout_occurred=False,
                shortage_duration_days=0.0,
                shortage_quantity_units=0.0,
                estimated_shortage_cost_usd=0.0,
                data_quality="MISSING_DEMAND",
                notes="Average daily demand unavailable; DOI could not be determined.",
            )

        # Zero demand: facility does not burn stock
        if demand <= 0.0:
            return InventoryStockoutAnalysis(
                node_id=node.node_id,
                node_name=node.name,
                node_type=node.node_type.value,
                current_inventory_units=inv,
                daily_demand_units=demand,
                doi_days=float("inf"),
                stockout_projected_day=None,
                earliest_replenishment_day=None,
                stockout_occurred=False,
                shortage_duration_days=0.0,
                shortage_quantity_units=0.0,
                estimated_shortage_cost_usd=0.0,
                data_quality="ZERO_DEMAND",
                notes="Facility daily demand is zero; infinite coverage.",
            )

        # Immediate stockout: inventory is already 0 or negative
        if inv <= 0.0:
            doi = 0.0
            stockout_day = 0.0
            data_quality = "ZERO_INVENTORY"
        else:
            doi = round(inv / demand, 2)
            stockout_day = doi
            data_quality = "SUFFICIENT_DATA"

        # Check for incoming replenishment shipments destined for this node
        incoming = [s for s in all_shipments if s.destination_node_id == node.node_id]
        earliest_arrival: float | None = None

        if incoming:
            arrival_times: list[float] = []
            for s in incoming:
                # If shipment originates from or traverses a disrupted node, delay applies
                if s.origin_node_id in disrupted_nodes or s.current_node_id in disrupted_nodes:
                    effective_arrival = s.scheduled_days + accumulated_delay_days
                else:
                    effective_arrival = float(s.scheduled_days)
                arrival_times.append(effective_arrival)
            earliest_arrival = min(arrival_times)

        # Evaluate stockout occurrence
        stockout_occurred = False
        shortage_duration = 0.0
        shortage_quantity = 0.0
        notes = ""

        time_horizon = time_horizon_days

        if doi <= time_horizon:
            if earliest_arrival is not None:
                if earliest_arrival > doi:
                    # Replenishment arrives AFTER stockout has already begun
                    stockout_occurred = True
                    shortage_duration = round(earliest_arrival - doi, 2)
                    shortage_quantity = round(shortage_duration * demand, 2)
                    notes = (
                        f"Stockout projected on day {doi:.1f}. Inbound replenishment delayed "
                        f"until day {earliest_arrival:.1f} ({shortage_duration:.1f} days shortage)."
                    )
                else:
                    # Replenishment arrives IN TIME before stockout occurs
                    stockout_occurred = False
                    notes = (
                        f"Coverage is {doi:.1f} days. Inbound replenishment arrives on day "
                        f"{earliest_arrival:.1f}, preventing operational stockout."
                    )
            else:
                # No incoming replenishment on record within time horizon
                stockout_occurred = True
                shortage_duration = round(time_horizon - doi, 2)
                shortage_quantity = round(shortage_duration * demand, 2)
                notes = (
                    f"Stockout projected on day {doi:.1f}. No incoming replenishment shipments "
                    f"scheduled within {time_horizon:.0f}-day simulation horizon."
                )
        else:
            notes = f"Inventory coverage ({doi:.1f} days) exceeds simulation horizon ({time_horizon:.0f} days)."

        shortage_cost = round(shortage_quantity * shortage_unit_cost_usd, 2)

        return InventoryStockoutAnalysis(
            node_id=node.node_id,
            node_name=node.name,
            node_type=node.node_type.value,
            current_inventory_units=inv,
            daily_demand_units=demand,
            doi_days=doi,
            stockout_projected_day=stockout_day,
            earliest_replenishment_day=earliest_arrival,
            stockout_occurred=stockout_occurred,
            shortage_duration_days=shortage_duration,
            shortage_quantity_units=shortage_quantity,
            estimated_shortage_cost_usd=shortage_cost,
            data_quality=data_quality,
            notes=notes,
        )

    def _empty_result(
        self,
        simulation_id: str,
        event: DisruptionEvent,
        initial_shock_days: float,
        warnings: list[str],
        now_iso: str,
    ) -> CascadeSimulationResult:
        """Returns an empty result when no nodes are impacted."""
        return CascadeSimulationResult(
            simulation_id=simulation_id,
            disruption_event_id=event.event_id,
            disruption_title=event.title,
            disruption_category=event.category.value,
            disruption_severity=event.severity.value,
            initial_shock_days=initial_shock_days,
            origin_nodes=[],
            max_depth_reached=0,
            total_impacted_nodes=0,
            total_impacted_shipments=0,
            total_impacted_orders=0,
            impacted_nodes=[],
            impacted_shipments=[],
            impacted_orders=[],
            stockout_facilities=[],
            financial_exposure=FinancialExposureSummary(
                gross_affected_order_value_usd=0.0,
                delay_penalty_exposure_usd=0.0,
                inventory_shortage_exposure_usd=0.0,
                deterministic_scenario_exposure_usd=0.0,
                probability_weighted_expected_loss_usd=0.0,
                confidence_methodology="No impacted entities identified.",
                unique_orders_count=0,
                unique_shipments_count=0,
            ),
            warnings=warnings,
            execution_timestamp=now_iso,
        )
