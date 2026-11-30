"""
Tests for ASTRA Prescriptive Recovery Strategy Optimizer (Milestone 5).
"""

import time

from src.context.disruption import DisruptionCategory, DisruptionEvent, DisruptionSeverity
from src.network.models import GeoCoordinate
from src.optimization.models import (
    OptimizationResult,
    RecoveryActionType,
    StrategyProfileName,
)
from src.optimization.recovery import RecoveryOptimizer
from src.simulation.cascade import (
    CascadeSimulationResult,
    CascadingEngine,
    FinancialExposureSummary,
    ImpactedShipment,
)
from tests.fixtures.synthetic_network import create_demo_supply_chain


def _run_lax_cascade():
    twin = create_demo_supply_chain()
    evt = DisruptionEvent(
        event_id="EVT-TEST-LAX",
        title="Port of LA / Long Beach Work Stoppage",
        category=DisruptionCategory.LABOR_STRIKE,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
        radius_km=45.0,
        estimated_duration_hours=96.0,
        affected_node_ids=["PORT-US-LAX"],
    )
    cascade_res = CascadingEngine().simulate(twin, evt)
    return twin, cascade_res


def test_milp_optimizer_end_to_end_and_governance_gate():
    twin, cascade_res = _run_lax_cascade()
    optimizer = RecoveryOptimizer()
    result = optimizer.optimize(twin, cascade_res)

    assert result.simulation_id == cascade_res.simulation_id
    assert result.staged_status == "STAGED_FOR_APPROVAL"
    assert result.execution_performed is False
    assert len(result.pareto_frontier) == 4

    for plan in result.pareto_frontier:
        assert plan.solver_used == "HIGHS_MILP"
        assert plan.constraints_satisfied is True
        assert plan.staged_status == "STAGED_FOR_APPROVAL"
        assert plan.execution_performed is False
        assert len(plan.selected_actions) == len(cascade_res.impacted_shipments)
        assert plan.solve_time_ms < 3000.0


def test_pareto_profiles_reflect_tradeoffs():
    twin, cascade_res = _run_lax_cascade()
    result = RecoveryOptimizer().optimize(twin, cascade_res)

    by_profile = {p.profile.name: p for p in result.pareto_frontier}
    fast = by_profile[StrategyProfileName.MAX_VELOCITY]
    budget = by_profile[StrategyProfileName.COST_CONSERVATION]
    green = by_profile[StrategyProfileName.GREEN_DETOUR]

    assert fast.delay_mitigated_days >= budget.delay_mitigated_days
    assert green.total_carbon_kg <= fast.total_carbon_kg


def test_budget_cap_and_capacity_constraints_enforced():
    twin, cascade_res = _run_lax_cascade()
    tight_cfg = {
        "optimization": {
            "budget_cap_usd": 500.0,
            "carbon_ceiling_multiplier": 3.5,
            "modal_rates": {
                "AIR_EXPEDITE": {
                    "cost_multiplier": 6.0,
                    "transit_time_days": 2.0,
                    "carbon_kg_per_unit": 14.5,
                    "capacity_units_per_day": 100.0,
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
            },
        }
    }
    optimizer = RecoveryOptimizer(config=tight_cfg)
    result = optimizer.optimize(twin, cascade_res, preferred_profile=StrategyProfileName.MAX_VELOCITY)

    for plan in result.pareto_frontier:
        assert plan.total_expedite_cost_usd <= 500.0 + 1e-6
        air_units = sum(
            a.quantity_units for a in plan.selected_actions if a.action_type == RecoveryActionType.AIR_EXPEDITE
        )
        assert air_units <= 100.0


def test_greedy_pareto_fallback_mode():
    twin, cascade_res = _run_lax_cascade()
    result = RecoveryOptimizer().optimize(twin, cascade_res, force_fallback=True)

    for plan in result.pareto_frontier:
        assert plan.solver_used == "GREEDY_PARETO_FALLBACK"
        assert plan.constraints_satisfied is True
        assert plan.execution_performed is False
        assert len(plan.selected_actions) == len(cascade_res.impacted_shipments)


def test_empty_impacted_shipments_handled_cleanly():
    twin = create_demo_supply_chain()
    empty_cascade = CascadeSimulationResult(
        simulation_id="SIM-EMPTY",
        disruption_event_id="EVT-NONE",
        disruption_title="No-op Event",
        disruption_category="WEATHER",
        disruption_severity="LOW",
        initial_shock_days=0.0,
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
            confidence_methodology="NONE",
            unique_orders_count=0,
            unique_shipments_count=0,
        ),
        warnings=[],
        execution_timestamp="2026-11-30T00:00:00Z",
    )
    result = RecoveryOptimizer().optimize(twin, empty_cascade)
    assert result.recommended_plan.total_cost_usd == 0.0
    assert result.recommended_plan.selected_actions == []
    assert result.recommended_plan.constraints_satisfied is True
    assert result.execution_performed is False


def test_optimization_result_serialization_roundtrip():
    twin, cascade_res = _run_lax_cascade()
    result = RecoveryOptimizer().optimize(twin, cascade_res)
    payload = result.to_dict()
    restored = OptimizationResult.from_dict(payload)

    assert restored.optimization_id == result.optimization_id
    assert restored.execution_performed is False
    assert len(restored.pareto_frontier) == 4
    assert restored.recommended_plan.profile.name == result.recommended_plan.profile.name


def test_100_shipments_solves_within_3_seconds():
    twin, cascade_res = _run_lax_cascade()
    shipments = [
        ImpactedShipment(
            shipment_id=f"SHIP-PERF-{i:03d}",
            order_id=f"ORD-PERF-{i:03d}",
            item_category="Electronics",
            quantity=10 + (i % 25),
            total_value_usd=5000.0 + i * 100.0,
            scheduled_days=5,
            current_node_id="PORT-US-LAX",
            destination_node_id="DC-US-ORD",
            active_lane_id=None,
            accumulated_delay_days=4.5,
            propagation_path=["PORT-US-LAX", "DC-US-ORD"],
            predicted_delay_prob=0.65,
            delay_exposure_usd=500.0,
        )
        for i in range(100)
    ]
    cascade_res.impacted_shipments = shipments
    cascade_res.total_impacted_shipments = 100

    t0 = time.perf_counter()
    result = RecoveryOptimizer().optimize(twin, cascade_res)
    elapsed = time.perf_counter() - t0

    assert elapsed < 3.0
    assert len(result.recommended_plan.selected_actions) == 100
    assert result.recommended_plan.solver_used == "HIGHS_MILP"
