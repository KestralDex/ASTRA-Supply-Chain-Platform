"""
ASTRA Demonstration Script: Prescriptive Recovery Strategy Optimizer (Milestone 5).

Demonstrates MILP-based multi-objective recovery planning with HiGHS,
evaluating Cost vs Speed vs CO2e trade-offs, and enforcing the Human-in-the-Loop gate.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.context.disruption import DisruptionCategory, DisruptionEvent, DisruptionSeverity
from src.network.models import GeoCoordinate
from src.optimization.models import StrategyProfileName
from src.optimization.recovery import RecoveryOptimizer
from src.simulation.cascade import CascadingEngine
from tests.fixtures.synthetic_network import create_demo_supply_chain


def main() -> None:
    print("=" * 80)
    print("ASTRA RESILIENCE PLATFORM — PRESCRIPTIVE RECOVERY STRATEGY OPTIMIZER")
    print("Milestone 5 Verified Demonstration (HiGHS Mixed-Integer Linear Program)")
    print("=" * 80)

    # 1. Build digital twin & disruption event
    twin = create_demo_supply_chain()
    disruption = DisruptionEvent(
        event_id="EVT-LAX-STRIKE-DEMO",
        title="Port of Los Angeles / Long Beach Crane Operators Work Stoppage",
        category=DisruptionCategory.LABOR_STRIKE,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
        radius_km=45.0,
        estimated_duration_hours=96.0,
        affected_node_ids=["PORT-US-LAX"],
    )

    # 2. Simulate Disruption Cascade
    print("\n[Phase 1] Simulating Disruption Cascade Propagation...")
    cascade_engine = CascadingEngine()
    cascade_result = cascade_engine.simulate(twin, disruption)

    print(f"  Disruption: {cascade_result.disruption_title}")
    print(f"  Impacted Facilities: {cascade_result.total_impacted_nodes}")
    print(f"  Impacted In-Transit Shipments: {cascade_result.total_impacted_shipments}")
    print(f"  Impacted Orders: {cascade_result.total_impacted_orders}")
    print(
        f"  Total Deterministic Exposure: ${cascade_result.financial_exposure.deterministic_scenario_exposure_usd:,.2f}"
    )

    # 3. Formulate & Solve Prescriptive Recovery
    print("\n[Phase 2] Formulating Multi-Objective MILP with HiGHS Solver...")
    optimizer = RecoveryOptimizer()
    optimization_result = optimizer.optimize(
        twin,
        cascade_result,
        preferred_profile=StrategyProfileName.BALANCED,
    )

    # 4. Display Pareto Frontier
    print("\n[Phase 3] Generated Pareto Strategy Frontier:")
    print("-" * 80)
    header = f"{'Strategy Profile':<28} | {'Expedite ($)':<12} | {'SLA Pen ($)':<11} | {'Total ($)':<11} | {'Delay Mit (d)':<13} | {'CO2e (kg)':<10} | {'Solver':<10}"
    print(header)
    print("-" * 80)

    for plan in optimization_result.pareto_frontier:
        row = (
            f"{plan.profile.label:<28} | "
            f"${plan.total_expedite_cost_usd:>10,.2f} | "
            f"${plan.total_sla_penalty_usd:>9,.2f} | "
            f"${plan.total_cost_usd:>9,.2f} | "
            f"{plan.delay_mitigated_days:>11.1f} d | "
            f"{plan.total_carbon_kg:>8.1f} kg | "
            f"{plan.solver_used:<10}"
        )
        print(row)
    print("-" * 80)

    # 5. Recommended Plan Detail
    rec = optimization_result.recommended_plan
    print(f"\n[Phase 4] Recommended Plan: {rec.profile.label}")
    print(f"  Objective Score: {rec.objective_score:.4f}")
    print(f"  Solve Runtime: {rec.solve_time_ms:.2f} ms")
    print(f"  Constraints Satisfied: {rec.constraints_satisfied}")
    print(f"  Baseline Delay: {rec.baseline_delay_days:.1f} days -> Residual Delay: {rec.residual_delay_days:.1f} days")
    print(f"  Emissions Impact: {rec.carbon_change_pct:+.1f}% vs baseline ({rec.total_carbon_kg:.1f} kg CO2e)")

    print("\n--- Shipment-Level Prescriptive Interventions ---")
    for action in rec.selected_actions:
        print(f"  * Shipment {action.shipment_id} (Order {action.order_id}):")
        print(f"      Action: {action.action_type.value} via {' -> '.join(action.route_nodes)}")
        print(f"      Cost Delta: +${action.expedite_cost_usd:,.2f} | SLA Penalty: ${action.sla_penalty_usd:,.2f}")
        print(f"      Delay Mitigated: {action.delay_mitigated_days:.1f} days (Resulting: {action.resulting_delay_days:.1f} days)")
        print(f"      Carbon Delta: {action.delta_carbon_kg:+.1f} kg CO2e")

    # 6. Safety & Human Governance Verification
    print("\n[Phase 5] Safety & Governance Boundaries:")
    print(f"  Staged Status: {optimization_result.staged_status}")
    print(f"  Execution Performed: {optimization_result.execution_performed}")
    print("  Human Approval Required: True (No automated ERP / carrier execution permitted)")
    print("=" * 80)


if __name__ == "__main__":
    main()
