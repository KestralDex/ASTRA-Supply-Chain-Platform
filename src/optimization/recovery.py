"""
ASTRA Prescriptive Recovery Strategy Optimizer (Milestone 5).

Formulates multi-echelon disruption recovery as a Mixed-Integer Linear Program
(MILP) solved by HiGHS via ``scipy.optimize.milp``, with a deterministic
greedy Pareto heuristic fallback. Generates ranked, constraint-satisfying
recovery plans across Cost, Speed (Delay Mitigation), and Carbon (CO2e)
while enforcing strict human-in-the-loop staging (execution_performed=False).
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from src.network.models import NodeType, SupplyChainNode, TransportMode
from src.network.twin import SupplyChainTwin
from src.optimization.models import (
    DEFAULT_STRATEGY_PROFILES,
    OptimizationResult,
    RecoveryActionType,
    RecoveryOption,
    RecoveryPlan,
    StrategyProfile,
    StrategyProfileName,
)
from src.simulation.cascade import CascadeSimulationResult, ImpactedShipment
from src.utils.config import load_config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RecoveryOptimizer:
    """
    Prescriptive MILP recovery optimizer balancing Cost, Speed, and Carbon.
    """

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        raw_cfg = config if config is not None else self._safe_load_config()
        opt_cfg = raw_cfg.get("optimization", {})

        self.timeout_seconds = float(opt_cfg.get("timeout_seconds", 3.0))
        self.budget_cap_usd = float(opt_cfg.get("budget_cap_usd", 150000.0))
        self.carbon_ceiling_multiplier = float(opt_cfg.get("carbon_ceiling_multiplier", 3.5))

        sla_cfg = opt_cfg.get("sla", {})
        self.baseline_daily_penalty_rate = float(sla_cfg.get("baseline_daily_penalty_rate", 0.02))
        self.priority_daily_penalty_rate = float(sla_cfg.get("priority_daily_penalty_rate", 0.035))
        self.hard_breach_horizon_days = float(sla_cfg.get("hard_breach_horizon_days", 14.0))
        self.dc_stockout_penalty_per_unit = float(sla_cfg.get("dc_stockout_penalty_per_unit_usd", 25.0))
        self.plant_stockout_penalty_per_unit = float(sla_cfg.get("plant_stockout_penalty_per_unit_usd", 75.0))

        trans_cfg = opt_cfg.get("transshipment", {})
        self.transship_cost_per_unit = float(trans_cfg.get("cost_per_unit_usd", 3.50))
        self.transship_domestic_days = float(trans_cfg.get("domestic_transit_days", 2.0))
        self.transship_intl_days = float(trans_cfg.get("international_transit_days", 4.0))
        self.safety_stock_floor_ratio = float(trans_cfg.get("safety_stock_floor_ratio", 0.25))

        alt_sup_cfg = opt_cfg.get("alt_supplier", {})
        self.alt_supplier_premium_ratio = float(alt_sup_cfg.get("cost_premium_ratio", 0.20))
        self.alt_supplier_lead_time_days = float(alt_sup_cfg.get("lead_time_days", 2.5))
        self.alt_supplier_capacity_per_day = float(alt_sup_cfg.get("capacity_units_per_day", 4000.0))

        self.modal_rates = opt_cfg.get("modal_rates", self._default_modal_rates())
        self.profiles = self._load_profiles(opt_cfg.get("profiles", {}))

    @staticmethod
    def _safe_load_config() -> dict[str, Any]:
        try:
            return load_config()
        except Exception:
            return {}

    @classmethod
    def _default_modal_rates(cls) -> dict[str, dict[str, float]]:
        rates = {
            "AIR_EXPEDITE": {
                "cost_multiplier": 6.0,
                "transit_time_days": 2.0,
                "carbon_kg_per_unit": 14.5,
                "capacity_units_per_day": 2500.0,
            },
            "EXPEDITED_ROAD": {
                "cost_multiplier": 2.0,
                "transit_time_days": 2.5,
                "carbon_kg_per_unit": 3.2,
                "capacity_units_per_day": 5000.0,
            },
            "MARITIME_REROUTE": {
                "cost_multiplier": 1.15,
                "transit_time_days": 22.0,
                "carbon_kg_per_unit": 2.2,
                "capacity_units_per_day": 8000.0,
            },
            "RAIL_DETOUR": {
                "cost_multiplier": 1.0,
                "transit_time_days": 4.0,
                "carbon_kg_per_unit": 1.1,
                "capacity_units_per_day": 10000.0,
            },
        }
        try:
            from src.data.freight_loader import FreightRateRegistry
            f_reg = FreightRateRegistry.get_instance()
            air_t = f_reg.lookup_tariff("AIR")
            if air_t:
                rates["AIR_EXPEDITE"]["capacity_units_per_day"] = air_t.daily_capacity_units
            rail_t = f_reg.lookup_tariff("RAIL")
            if rail_t:
                rates["RAIL_DETOUR"]["capacity_units_per_day"] = rail_t.daily_capacity_units
        except Exception:
            pass
        return rates

    @staticmethod
    def _load_profiles(profiles_cfg: dict[str, Any]) -> dict[StrategyProfileName, StrategyProfile]:
        profiles = dict(DEFAULT_STRATEGY_PROFILES)
        for key, val in profiles_cfg.items():
            try:
                p_enum = StrategyProfileName(key)
                base = profiles[p_enum]
                profiles[p_enum] = StrategyProfile(
                    name=p_enum,
                    label=str(val.get("label", base.label)),
                    description=str(val.get("description", base.description)),
                    w_cost=float(val.get("w_cost", base.w_cost)),
                    w_delay=float(val.get("w_delay", base.w_delay)),
                    w_carbon=float(val.get("w_carbon", base.w_carbon)),
                )
            except (ValueError, KeyError):
                continue
        return profiles

    def _compute_sla_penalty(self, order_value_usd: float, delay_days: float, is_priority: bool = False) -> float:
        if delay_days <= 0.0:
            return 0.0
        if delay_days >= self.hard_breach_horizon_days:
            return float(order_value_usd)
        rate = self.priority_daily_penalty_rate if is_priority else self.baseline_daily_penalty_rate
        return float(min(order_value_usd, order_value_usd * delay_days * rate))

    def _generate_options_for_shipment(
        self,
        shipment: ImpactedShipment,
        twin: SupplyChainTwin,
        origin_disrupted_nodes: set[str],
    ) -> list[RecoveryOption]:
        """Builds candidate recovery actions for a single impacted shipment."""
        qty = max(1, int(shipment.quantity))
        base_delay = max(0.0, float(shipment.accumulated_delay_days))
        order_val = max(0.0, float(shipment.total_value_usd))
        is_priority = shipment.predicted_delay_prob >= 0.70

        # Resolve baseline lane cost and carbon if available
        base_unit_cost = 4.50
        base_unit_carbon = 1.80
        base_transit_days = float(shipment.scheduled_days)
        if shipment.active_lane_id:
            lane = twin.get_lane(shipment.active_lane_id)
            if lane is not None:
                base_unit_cost = lane.cost_per_unit_usd
                base_unit_carbon = lane.carbon_kg_per_unit
                base_transit_days = lane.transit_time_days

        baseline_carbon = qty * base_unit_carbon
        baseline_sla = self._compute_sla_penalty(order_val, base_delay, is_priority=is_priority)

        options: list[RecoveryOption] = [
            RecoveryOption(
                option_id=f"{shipment.shipment_id}-ACCEPT",
                shipment_id=shipment.shipment_id,
                order_id=shipment.order_id,
                action_type=RecoveryActionType.ACCEPT_DELAY,
                description="Accept baseline disruption delay (no expedite spend)",
                route_nodes=list(shipment.propagation_path),
                lane_ids=[shipment.active_lane_id] if shipment.active_lane_id else [],
                expedite_cost_usd=0.0,
                sla_penalty_usd=round(baseline_sla, 2),
                total_cost_usd=round(baseline_sla, 2),
                resulting_delay_days=round(base_delay, 2),
                delay_mitigated_days=0.0,
                carbon_kg=round(baseline_carbon, 2),
                delta_carbon_kg=0.0,
                capacity_key="UNLIMITED:ACCEPT_DELAY",
                capacity_limit_units=1e9,
                quantity_units=qty,
            )
        ]

        # 1. Air Freight Expedite
        air_cfg = self.modal_rates["AIR_EXPEDITE"]
        air_unit_cost = max(base_unit_cost * air_cfg["cost_multiplier"], 28.0)
        air_expedite_cost = qty * max(0.0, air_unit_cost - base_unit_cost)
        air_resulting_delay = max(0.0, air_cfg["transit_time_days"] - base_transit_days)
        air_sla = self._compute_sla_penalty(order_val, air_resulting_delay, is_priority=is_priority)
        air_carbon = qty * air_cfg["carbon_kg_per_unit"]
        options.append(
            RecoveryOption(
                option_id=f"{shipment.shipment_id}-AIR",
                shipment_id=shipment.shipment_id,
                order_id=shipment.order_id,
                action_type=RecoveryActionType.AIR_EXPEDITE,
                description=f"Air Freight Expedite ({shipment.current_node_id} -> {shipment.destination_node_id})",
                route_nodes=[shipment.current_node_id, shipment.destination_node_id],
                lane_ids=["AIR-EXPEDITE-DIRECT"],
                expedite_cost_usd=round(air_expedite_cost, 2),
                sla_penalty_usd=round(air_sla, 2),
                total_cost_usd=round(air_expedite_cost + air_sla, 2),
                resulting_delay_days=round(air_resulting_delay, 2),
                delay_mitigated_days=round(max(0.0, base_delay - air_resulting_delay), 2),
                carbon_kg=round(air_carbon, 2),
                delta_carbon_kg=round(air_carbon - baseline_carbon, 2),
                capacity_key="MODE:AIR_EXPEDITE",
                capacity_limit_units=float(air_cfg["capacity_units_per_day"]),
                quantity_units=qty,
            )
        )

        # 2. Expedited Road / Trucking
        road_cfg = self.modal_rates["EXPEDITED_ROAD"]
        road_unit_cost = max(base_unit_cost * road_cfg["cost_multiplier"], 5.40)
        road_expedite_cost = qty * max(0.0, road_unit_cost - base_unit_cost)
        road_resulting_delay = max(0.0, base_delay * 0.45)
        road_sla = self._compute_sla_penalty(order_val, road_resulting_delay, is_priority=is_priority)
        road_carbon = qty * road_cfg["carbon_kg_per_unit"]
        options.append(
            RecoveryOption(
                option_id=f"{shipment.shipment_id}-ROAD",
                shipment_id=shipment.shipment_id,
                order_id=shipment.order_id,
                action_type=RecoveryActionType.EXPEDITED_ROAD,
                description=f"Expedited Dedicated Road ({shipment.current_node_id} -> {shipment.destination_node_id})",
                route_nodes=[shipment.current_node_id, shipment.destination_node_id],
                lane_ids=["ROAD-EXPEDITE-CORRIDOR"],
                expedite_cost_usd=round(road_expedite_cost, 2),
                sla_penalty_usd=round(road_sla, 2),
                total_cost_usd=round(road_expedite_cost + road_sla, 2),
                resulting_delay_days=round(road_resulting_delay, 2),
                delay_mitigated_days=round(max(0.0, base_delay - road_resulting_delay), 2),
                carbon_kg=round(road_carbon, 2),
                delta_carbon_kg=round(road_carbon - baseline_carbon, 2),
                capacity_key="MODE:EXPEDITED_ROAD",
                capacity_limit_units=float(road_cfg["capacity_units_per_day"]),
                quantity_units=qty,
            )
        )

        # 3. Maritime Gateway Rerouting (via alternate port)
        maritime_cfg = self.modal_rates["MARITIME_REROUTE"]
        maritime_unit_cost = max(base_unit_cost * maritime_cfg["cost_multiplier"], 5.10)
        maritime_expedite_cost = qty * max(0.0, maritime_unit_cost - base_unit_cost)
        maritime_resulting_delay = max(0.5, base_delay * 0.55)
        maritime_sla = self._compute_sla_penalty(order_val, maritime_resulting_delay, is_priority=is_priority)
        maritime_carbon = qty * maritime_cfg["carbon_kg_per_unit"]
        options.append(
            RecoveryOption(
                option_id=f"{shipment.shipment_id}-MARITIME",
                shipment_id=shipment.shipment_id,
                order_id=shipment.order_id,
                action_type=RecoveryActionType.MARITIME_REROUTE,
                description="Maritime Gateway Rerouting (bypass congested port)",
                route_nodes=[shipment.current_node_id, "PORT-US-SAV", shipment.destination_node_id],
                lane_ids=["MARITIME-ALT-GATEWAY"],
                expedite_cost_usd=round(maritime_expedite_cost, 2),
                sla_penalty_usd=round(maritime_sla, 2),
                total_cost_usd=round(maritime_expedite_cost + maritime_sla, 2),
                resulting_delay_days=round(maritime_resulting_delay, 2),
                delay_mitigated_days=round(max(0.0, base_delay - maritime_resulting_delay), 2),
                carbon_kg=round(maritime_carbon, 2),
                delta_carbon_kg=round(maritime_carbon - baseline_carbon, 2),
                capacity_key="MODE:MARITIME_REROUTE",
                capacity_limit_units=float(maritime_cfg["capacity_units_per_day"]),
                quantity_units=qty,
            )
        )

        # 4. Domestic Rail Detour (low-carbon)
        rail_cfg = self.modal_rates["RAIL_DETOUR"]
        rail_unit_cost = max(base_unit_cost * rail_cfg["cost_multiplier"], 2.60)
        rail_expedite_cost = qty * max(0.0, rail_unit_cost - base_unit_cost * 0.85)
        rail_resulting_delay = max(0.5, base_delay * 0.65)
        rail_sla = self._compute_sla_penalty(order_val, rail_resulting_delay, is_priority=is_priority)
        rail_carbon = qty * rail_cfg["carbon_kg_per_unit"]
        options.append(
            RecoveryOption(
                option_id=f"{shipment.shipment_id}-RAIL",
                shipment_id=shipment.shipment_id,
                order_id=shipment.order_id,
                action_type=RecoveryActionType.RAIL_DETOUR,
                description="Low-Carbon Rail Detour Corridor",
                route_nodes=[shipment.current_node_id, shipment.destination_node_id],
                lane_ids=["RAIL-DETOUR-CORRIDOR"],
                expedite_cost_usd=round(rail_expedite_cost, 2),
                sla_penalty_usd=round(rail_sla, 2),
                total_cost_usd=round(rail_expedite_cost + rail_sla, 2),
                resulting_delay_days=round(rail_resulting_delay, 2),
                delay_mitigated_days=round(max(0.0, base_delay - rail_resulting_delay), 2),
                carbon_kg=round(rail_carbon, 2),
                delta_carbon_kg=round(rail_carbon - baseline_carbon, 2),
                capacity_key="MODE:RAIL_DETOUR",
                capacity_limit_units=float(rail_cfg["capacity_units_per_day"]),
                quantity_units=qty,
            )
        )

        # 5. Alternative Supplier Reallocation (if operational backup supplier exists in twin)
        alt_suppliers = [
            node
            for node in twin.get_all_nodes()
            if node.node_type == NodeType.SUPPLIER
            and node.node_id not in origin_disrupted_nodes
            and node.operating_status == "OPERATIONAL"
        ]
        if alt_suppliers:
            alt_sup = sorted(alt_suppliers, key=lambda n: n.node_id)[0]
            sup_expedite_cost = qty * (base_unit_cost * self.alt_supplier_premium_ratio + 3.0)
            sup_resulting_delay = max(0.0, self.alt_supplier_lead_time_days - base_transit_days)
            sup_sla = self._compute_sla_penalty(order_val, sup_resulting_delay, is_priority=is_priority)
            sup_carbon = qty * (base_unit_carbon * 0.9)
            options.append(
                RecoveryOption(
                    option_id=f"{shipment.shipment_id}-ALTSUP",
                    shipment_id=shipment.shipment_id,
                    order_id=shipment.order_id,
                    action_type=RecoveryActionType.ALT_SUPPLIER,
                    description=f"Alternate Supplier Reallocation ({alt_sup.node_id}: {alt_sup.name})",
                    route_nodes=[alt_sup.node_id, shipment.destination_node_id],
                    lane_ids=[f"ALT-SUP-{alt_sup.node_id}"],
                    expedite_cost_usd=round(sup_expedite_cost, 2),
                    sla_penalty_usd=round(sup_sla, 2),
                    total_cost_usd=round(sup_expedite_cost + sup_sla, 2),
                    resulting_delay_days=round(sup_resulting_delay, 2),
                    delay_mitigated_days=round(max(0.0, base_delay - sup_resulting_delay), 2),
                    carbon_kg=round(sup_carbon, 2),
                    delta_carbon_kg=round(sup_carbon - baseline_carbon, 2),
                    capacity_key=f"SUPPLIER:{alt_sup.node_id}",
                    capacity_limit_units=min(float(alt_sup.capacity_per_day), self.alt_supplier_capacity_per_day),
                    quantity_units=qty,
                )
            )

        # 6. Inter-DC Lateral Transshipment (respecting 25% safety stock floor)
        donor_node = self._find_eligible_donor_dc(twin, shipment, origin_disrupted_nodes, qty)
        if donor_node is not None:
            dest_node = twin.get_node(shipment.destination_node_id)
            same_country = dest_node is not None and dest_node.country == donor_node.country
            trans_days = self.transship_domestic_days if same_country else self.transship_intl_days
            trans_cost = qty * self.transship_cost_per_unit
            trans_delay = max(0.0, trans_days - base_transit_days)
            trans_sla = self._compute_sla_penalty(order_val, trans_delay, is_priority=is_priority)
            trans_carbon = qty * (2.1 if same_country else 6.8)

            inv = donor_node.effective_inventory or 0.0
            safety = donor_node.safety_stock_units or (inv * 0.25)
            available_buffer = max(0.0, inv - safety * self.safety_stock_floor_ratio)

            if available_buffer >= qty:
                options.append(
                    RecoveryOption(
                        option_id=f"{shipment.shipment_id}-TRANSSHIP",
                        shipment_id=shipment.shipment_id,
                        order_id=shipment.order_id,
                        action_type=RecoveryActionType.INTER_DC_TRANSSHIP,
                        description=f"Inter-DC Transshipment from {donor_node.node_id}",
                        route_nodes=[donor_node.node_id, shipment.destination_node_id],
                        lane_ids=[f"TRANSSHIP-{donor_node.node_id}"],
                        expedite_cost_usd=round(trans_cost, 2),
                        sla_penalty_usd=round(trans_sla, 2),
                        total_cost_usd=round(trans_cost + trans_sla, 2),
                        resulting_delay_days=round(trans_delay, 2),
                        delay_mitigated_days=round(max(0.0, base_delay - trans_delay), 2),
                        carbon_kg=round(trans_carbon, 2),
                        delta_carbon_kg=round(trans_carbon - baseline_carbon, 2),
                        capacity_key=f"DONOR:{donor_node.node_id}",
                        capacity_limit_units=round(available_buffer, 2),
                        quantity_units=qty,
                        donor_node_id=donor_node.node_id,
                    )
                )

        return options

    def _find_eligible_donor_dc(
        self,
        twin: SupplyChainTwin,
        shipment: ImpactedShipment,
        origin_disrupted_nodes: set[str],
        qty: int,
    ) -> SupplyChainNode | None:
        candidates: list[SupplyChainNode] = []
        for node in twin.get_all_nodes():
            if node.node_type not in (NodeType.DISTRIBUTION_CENTER, NodeType.MANUFACTURING_PLANT):
                continue
            if node.node_id in origin_disrupted_nodes or node.node_id == shipment.destination_node_id:
                continue
            inv = node.effective_inventory
            if inv is None or inv <= 0:
                continue
            safety = node.safety_stock_units if node.safety_stock_units is not None else inv * 0.25
            if inv - (safety * self.safety_stock_floor_ratio) >= qty:
                candidates.append(node)
        if not candidates:
            return None
        return max(candidates, key=lambda n: n.effective_inventory or 0.0)

    def _solve_for_profile(
        self,
        profile: StrategyProfile,
        shipment_options: list[list[RecoveryOption]],
        baseline_carbon_kg: float,
        baseline_delay_days: float,
        force_fallback: bool = False,
    ) -> RecoveryPlan:
        start_time = time.perf_counter()

        if not shipment_options:
            return RecoveryPlan(
                plan_id=f"PLAN-{profile.name.value}-{uuid.uuid4().hex[:6].upper()}",
                profile=profile,
                solver_used="HIGHS_MILP",
                solve_time_ms=0.0,
                selected_actions=[],
                total_expedite_cost_usd=0.0,
                total_sla_penalty_usd=0.0,
                total_cost_usd=0.0,
                baseline_delay_days=0.0,
                residual_delay_days=0.0,
                delay_mitigated_days=0.0,
                baseline_carbon_kg=0.0,
                total_carbon_kg=0.0,
                delta_carbon_kg=0.0,
                carbon_change_pct=0.0,
                objective_score=0.0,
                constraints_satisfied=True,
                constraint_notes=["No impacted shipments requiring recovery."],
                staged_status="STAGED_FOR_APPROVAL",
                execution_performed=False,
            )

        flat_options: list[RecoveryOption] = []
        shipment_slices: list[tuple[int, int]] = []
        for opts in shipment_options:
            s_idx = len(flat_options)
            flat_options.extend(opts)
            shipment_slices.append((s_idx, len(flat_options)))

        cost_ref = max(1.0, max(opt.total_cost_usd for opt in flat_options))
        delay_ref = max(1.0, max(opt.resulting_delay_days for opt in flat_options))
        carbon_ref = max(1.0, max(opt.carbon_kg for opt in flat_options))

        scores = np.array(
            [
                profile.w_cost * (opt.total_cost_usd / cost_ref)
                + profile.w_delay * (opt.resulting_delay_days / delay_ref)
                + profile.w_carbon * (opt.carbon_kg / carbon_ref)
                for opt in flat_options
            ],
            dtype=float,
        )

        selected: list[RecoveryOption] | None = None
        solver_used = "HIGHS_MILP"

        if not force_fallback:
            selected = self._run_highs_milp(
                flat_options=flat_options,
                shipment_slices=shipment_slices,
                scores=scores,
                baseline_carbon_kg=baseline_carbon_kg,
            )

        if selected is None:
            solver_used = "GREEDY_PARETO_FALLBACK"
            selected = self._run_greedy_fallback(
                shipment_options=shipment_options,
                cost_ref=cost_ref,
                delay_ref=delay_ref,
                carbon_ref=carbon_ref,
                profile=profile,
                baseline_carbon_kg=baseline_carbon_kg,
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        return self._build_recovery_plan(
            profile=profile,
            selected=selected,
            solver_used=solver_used,
            solve_time_ms=elapsed_ms,
            baseline_delay_days=baseline_delay_days,
            baseline_carbon_kg=baseline_carbon_kg,
            cost_ref=cost_ref,
            delay_ref=delay_ref,
            carbon_ref=carbon_ref,
        )

    def _run_highs_milp(
        self,
        flat_options: list[RecoveryOption],
        shipment_slices: list[tuple[int, int]],
        scores: np.ndarray,
        baseline_carbon_kg: float,
    ) -> list[RecoveryOption] | None:
        n_vars = len(flat_options)
        rows: list[np.ndarray] = []
        lbs: list[float] = []
        ubs: list[float] = []

        # 1. Assignment constraints: sum_{a in A_s} x_{s,a} == 1
        for start, end in shipment_slices:
            row = np.zeros(n_vars, dtype=float)
            row[start:end] = 1.0
            rows.append(row)
            lbs.append(1.0)
            ubs.append(1.0)

        # 2. Capacity constraints per shared resource bucket
        cap_buckets: dict[str, list[int]] = defaultdict(list)
        for idx, opt in enumerate(flat_options):
            if not opt.capacity_key.startswith("UNLIMITED:"):
                cap_buckets[opt.capacity_key].append(idx)

        for bucket_indices in cap_buckets.values():
            cap_limit = flat_options[bucket_indices[0]].capacity_limit_units
            row = np.zeros(n_vars, dtype=float)
            for idx in bucket_indices:
                row[idx] = float(flat_options[idx].quantity_units)
            rows.append(row)
            lbs.append(-np.inf)
            ubs.append(cap_limit)

        # 3. Budget cap constraint: sum expedite_cost <= budget_cap_usd
        budget_row = np.array([opt.expedite_cost_usd for opt in flat_options], dtype=float)
        rows.append(budget_row)
        lbs.append(-np.inf)
        ubs.append(self.budget_cap_usd)

        # 4. Carbon ceiling constraint: sum carbon_kg <= baseline * multiplier
        carbon_ceiling = max(baseline_carbon_kg * self.carbon_ceiling_multiplier, 100.0)
        carbon_row = np.array([opt.carbon_kg for opt in flat_options], dtype=float)
        rows.append(carbon_row)
        lbs.append(-np.inf)
        ubs.append(carbon_ceiling)

        A = np.vstack(rows)
        constraints = LinearConstraint(A, lbs, ubs)
        integrality = np.ones(n_vars, dtype=int)
        bounds = Bounds(0.0, 1.0)

        try:
            res = milp(
                c=scores,
                integrality=integrality,
                bounds=bounds,
                constraints=constraints,
                options={"time_limit": self.timeout_seconds},
            )
            if not res.success or res.x is None:
                logger.warning("HiGHS MILP did not find optimal solution: %s", res.message)
                return None

            selected: list[RecoveryOption] = []
            for start, end in shipment_slices:
                slice_x = res.x[start:end]
                best_local = int(np.argmax(slice_x))
                selected.append(flat_options[start + best_local])
            return selected
        except Exception as exc:
            logger.warning("HiGHS MILP exception, falling back to greedy heuristic: %s", exc)
            return None

    def _run_greedy_fallback(
        self,
        shipment_options: list[list[RecoveryOption]],
        cost_ref: float,
        delay_ref: float,
        carbon_ref: float,
        profile: StrategyProfile,
        baseline_carbon_kg: float,
    ) -> list[RecoveryOption]:
        """Deterministic greedy Pareto heuristic respecting capacity, budget, and carbon caps."""
        used_capacity: dict[str, float] = defaultdict(float)
        spent_budget = 0.0
        total_carbon = 0.0
        carbon_ceiling = max(baseline_carbon_kg * self.carbon_ceiling_multiplier, 100.0)
        selected: list[RecoveryOption] = []

        def option_score(opt: RecoveryOption) -> float:
            return (
                profile.w_cost * (opt.total_cost_usd / cost_ref)
                + profile.w_delay * (opt.resulting_delay_days / delay_ref)
                + profile.w_carbon * (opt.carbon_kg / carbon_ref)
            )

        for opts in shipment_options:
            ranked = sorted(opts, key=option_score)
            chosen = opts[0]  # ACCEPT_DELAY is always first and unconstrained
            for candidate in ranked:
                if candidate.action_type == RecoveryActionType.ACCEPT_DELAY:
                    chosen = candidate
                    break
                cap_ok = (
                    candidate.capacity_key.startswith("UNLIMITED:")
                    or used_capacity[candidate.capacity_key] + candidate.quantity_units <= candidate.capacity_limit_units
                )
                budget_ok = spent_budget + candidate.expedite_cost_usd <= self.budget_cap_usd
                carbon_ok = total_carbon + candidate.carbon_kg <= carbon_ceiling
                if cap_ok and budget_ok and carbon_ok:
                    chosen = candidate
                    break

            if not chosen.capacity_key.startswith("UNLIMITED:"):
                used_capacity[chosen.capacity_key] += chosen.quantity_units
            spent_budget += chosen.expedite_cost_usd
            total_carbon += chosen.carbon_kg
            selected.append(chosen)

        return selected

    def _build_recovery_plan(
        self,
        profile: StrategyProfile,
        selected: list[RecoveryOption],
        solver_used: str,
        solve_time_ms: float,
        baseline_delay_days: float,
        baseline_carbon_kg: float,
        cost_ref: float,
        delay_ref: float,
        carbon_ref: float,
    ) -> RecoveryPlan:
        total_expedite = sum(a.expedite_cost_usd for a in selected)
        total_sla = sum(a.sla_penalty_usd for a in selected)
        total_cost = total_expedite + total_sla
        residual_delay = sum(a.resulting_delay_days for a in selected)
        delay_mitigated = max(0.0, baseline_delay_days - residual_delay)
        total_carbon = sum(a.carbon_kg for a in selected)
        delta_carbon = total_carbon - baseline_carbon_kg
        carbon_pct = (delta_carbon / baseline_carbon_kg * 100.0) if baseline_carbon_kg > 0 else 0.0

        obj_score = sum(
            profile.w_cost * (a.total_cost_usd / cost_ref)
            + profile.w_delay * (a.resulting_delay_days / delay_ref)
            + profile.w_carbon * (a.carbon_kg / carbon_ref)
            for a in selected
        )

        notes: list[str] = []
        constraints_ok = True
        if total_expedite > self.budget_cap_usd + 1e-6:
            constraints_ok = False
            notes.append(f"Budget cap exceeded: ${total_expedite:,.2f} > ${self.budget_cap_usd:,.2f}")
        carbon_ceiling = max(baseline_carbon_kg * self.carbon_ceiling_multiplier, 100.0)
        if total_carbon > carbon_ceiling + 1e-6:
            constraints_ok = False
            notes.append(f"Carbon ceiling exceeded: {total_carbon:,.1f} > {carbon_ceiling:,.1f} kg CO2e")
        if constraints_ok:
            notes.append("All capacity, safety-stock, budget, and carbon constraints satisfied.")

        return RecoveryPlan(
            plan_id=f"PLAN-{profile.name.value}-{uuid.uuid4().hex[:6].upper()}",
            profile=profile,
            solver_used=solver_used,
            solve_time_ms=round(solve_time_ms, 2),
            selected_actions=selected,
            total_expedite_cost_usd=round(total_expedite, 2),
            total_sla_penalty_usd=round(total_sla, 2),
            total_cost_usd=round(total_cost, 2),
            baseline_delay_days=round(baseline_delay_days, 2),
            residual_delay_days=round(residual_delay, 2),
            delay_mitigated_days=round(delay_mitigated, 2),
            baseline_carbon_kg=round(baseline_carbon_kg, 2),
            total_carbon_kg=round(total_carbon, 2),
            delta_carbon_kg=round(delta_carbon, 2),
            carbon_change_pct=round(carbon_pct, 2),
            objective_score=round(obj_score, 4),
            constraints_satisfied=constraints_ok,
            constraint_notes=notes,
            staged_status="STAGED_FOR_APPROVAL",
            execution_performed=False,
        )

    def optimize(
        self,
        twin: SupplyChainTwin,
        cascade_result: CascadeSimulationResult,
        preferred_profile: StrategyProfileName = StrategyProfileName.BALANCED,
        force_fallback: bool = False,
    ) -> OptimizationResult:
        """
        Generates a 4-profile Pareto frontier of constraint-satisfying recovery plans.
        Strictly stages all outputs with execution_performed=False.
        """
        origin_disrupted = set(cascade_result.origin_nodes)
        shipment_options = [
            self._generate_options_for_shipment(s, twin, origin_disrupted)
            for s in cascade_result.impacted_shipments
        ]

        baseline_delay_days = sum(max(0.0, s.accumulated_delay_days) for s in cascade_result.impacted_shipments)
        baseline_carbon_kg = sum(opts[0].carbon_kg for opts in shipment_options) if shipment_options else 0.0

        pareto_frontier: list[RecoveryPlan] = []
        for profile_name in (
            StrategyProfileName.BALANCED,
            StrategyProfileName.MAX_VELOCITY,
            StrategyProfileName.COST_CONSERVATION,
            StrategyProfileName.GREEN_DETOUR,
        ):
            plan = self._solve_for_profile(
                profile=self.profiles[profile_name],
                shipment_options=shipment_options,
                baseline_carbon_kg=baseline_carbon_kg,
                baseline_delay_days=baseline_delay_days,
                force_fallback=force_fallback,
            )
            pareto_frontier.append(plan)

        recommended = next(
            (p for p in pareto_frontier if p.profile.name == preferred_profile),
            pareto_frontier[0],
        )

        return OptimizationResult(
            optimization_id=f"OPT-{uuid.uuid4().hex[:8].upper()}",
            simulation_id=cascade_result.simulation_id,
            disruption_event_id=cascade_result.disruption_event_id,
            disruption_title=cascade_result.disruption_title,
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            recommended_plan=recommended,
            pareto_frontier=pareto_frontier,
            staged_status="STAGED_FOR_APPROVAL",
            execution_performed=False,
        )
