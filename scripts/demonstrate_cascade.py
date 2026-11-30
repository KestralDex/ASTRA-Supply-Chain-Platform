"""
ASTRA Milestone 4 Demonstration Script.
Demonstrates cascading disruption propagation from:
1. An upstream Supplier (SUP-ASIA-01).
2. A critical maritime Gateway Port (PORT-US-LAX).

Outputs structured, explainable impact chains, DOI stockouts, and financial exposures.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.context.disruption import (
    DisruptionCategory,
    DisruptionEvent,
    DisruptionSeverity,
)
from src.network.models import GeoCoordinate
from src.simulation.cascade import CascadingEngine
from tests.fixtures.synthetic_network import create_demo_supply_chain


def run_demonstration() -> None:
    twin = create_demo_supply_chain()
    engine = CascadingEngine()

    print("=" * 80)
    print("ASTRA RESILIENCE PLATFORM — CASCADING DISRUPTION PROPAGATION ENGINE")
    print("Milestone 4 Verified Demonstration")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # DEMO 1: Upstream Supplier Disruption
    # -------------------------------------------------------------------------
    print("\n" + "#" * 80)
    print("DEMO 1: UPSTREAM TIER-1 SUPPLIER SHUTDOWN")
    print("#" * 80)

    supplier_event = DisruptionEvent(
        event_id="DISRUPT-DEMO-SUPPLIER-SHENZHEN",
        title="Shenzhen Industrial Microelectronics Factory Fire",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(lat=22.5431, lon=114.0579),
        radius_km=30.0,
        estimated_duration_hours=120.0,  # 5 days
        affected_node_ids=["SUP-ASIA-01"],
        description="Factory electrical fire halts cleanroom component production for 5 business days.",
    )

    res_sup = engine.simulate(twin, supplier_event, max_depth=5)

    print(f"Disruption: {res_sup.disruption_title}")
    print(f"Origin Node(s): {res_sup.origin_nodes}")
    print(f"Initial Shock: {res_sup.initial_shock_days} days")
    print(f"Max Level Reached: Tier {res_sup.max_depth_reached}")
    print(f"Total Impacted Nodes: {res_sup.total_impacted_nodes}")
    print(f"Total Impacted Shipments: {res_sup.total_impacted_shipments}")
    print(f"Total Impacted Orders: {res_sup.total_impacted_orders}")

    print("\n--- Downstream Entity Impact Chain ---")
    for n in res_sup.impacted_nodes:
        path_str = " -> ".join(n.propagation_path)
        print(f"  [Tier {n.level}] {n.node_id} ({n.node_name})")
        print(f"         Path: {path_str} | Delay: +{n.accumulated_delay_days:.1f} days")

    print("\n--- Facility Inventory & DOI Stockout Projections ---")
    if res_sup.stockout_facilities:
        for fac in res_sup.stockout_facilities:
            print(f"  [!] STOCKOUT ALERT at {fac.node_id} ({fac.node_name}):")
            print(f"      Coverage (DOI): {fac.doi_days:.1f} days (Stock: {fac.current_inventory_units:,.0f} units, Demand: {fac.daily_demand_units:,.0f}/day)")
            print(f"      Replenishment Arrival: Day {fac.earliest_replenishment_day if fac.earliest_replenishment_day is not None else 'None Scheduled'}")
            print(f"      Shortage Duration: {fac.shortage_duration_days:.1f} days | Deficit: {fac.shortage_quantity_units:,.0f} units")
            print(f"      Estimated Shortage Cost: ${fac.estimated_shortage_cost_usd:,.2f}")
    else:
        print("  No operational stockouts projected within the simulation horizon.")

    print("\n--- Financial Exposure Summary (Deduplicated) ---")
    fin_sup = res_sup.financial_exposure
    print(f"  Gross Affected Order Value:   ${fin_sup.gross_affected_order_value_usd:,.2f}")
    print(f"  Delay SLA Penalty Exposure:   ${fin_sup.delay_penalty_exposure_usd:,.2f}")
    print(f"  Inventory Shortage Exposure:  ${fin_sup.inventory_shortage_exposure_usd:,.2f}")
    print(f"  Deterministic Total Exposure: ${fin_sup.deterministic_scenario_exposure_usd:,.2f}")
    print(f"  Expected Loss (ML-Weighted):  ${fin_sup.probability_weighted_expected_loss_usd:,.2f}")

    # -------------------------------------------------------------------------
    # DEMO 2: Maritime Gateway Port Disruption
    # -------------------------------------------------------------------------
    print("\n" + "#" * 80)
    print("DEMO 2: CRITICAL MARITIME GATEWAY PORT WORK STOPPAGE")
    print("#" * 80)

    port_event = DisruptionEvent(
        event_id="DISRUPT-DEMO-PORT-LAX-STRIKE",
        title="Port of Los Angeles / Long Beach Crane Operators Strike",
        category=DisruptionCategory.LABOR_STRIKE,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
        radius_km=45.0,
        estimated_duration_hours=96.0,  # 4 days
        affected_node_ids=["PORT-US-LAX"],
        description="72-96 hour terminal work stoppage halts container offloading across Berths 400-406.",
    )

    res_port = engine.simulate(twin, port_event, max_depth=4)

    print(f"Disruption: {res_port.disruption_title}")
    print(f"Origin Node(s): {res_port.origin_nodes}")
    print(f"Initial Shock: {res_port.initial_shock_days} days")
    print(f"Total Impacted Nodes: {res_port.total_impacted_nodes}")
    print(f"Total Impacted Shipments: {res_port.total_impacted_shipments}")
    print(f"Total Impacted Orders: {res_port.total_impacted_orders}")

    print("\n--- Downstream Entity Impact Chain ---")
    for n in res_port.impacted_nodes:
        path_str = " -> ".join(n.propagation_path)
        print(f"  [Tier {n.level}] {n.node_id} ({n.node_name})")
        print(f"         Path: {path_str} | Delay: +{n.accumulated_delay_days:.1f} days")

    print("\n--- Impacted Customer Orders (Deduplicated) ---")
    for o in res_port.impacted_orders:
        print(f"  Order {o.order_id}: ${o.total_order_value_usd:,.2f} | Max Delay: +{o.max_delay_days:.1f} days | Delay Penalty: ${o.delay_penalty_exposure_usd:,.2f} | Expected Loss: ${o.expected_loss_usd:,.2f}")

    fin_port = res_port.financial_exposure
    print("\n--- Financial Exposure Summary (Deduplicated) ---")
    print(f"  Gross Affected Order Value:   ${fin_port.gross_affected_order_value_usd:,.2f}")
    print(f"  Delay SLA Penalty Exposure:   ${fin_port.delay_penalty_exposure_usd:,.2f}")
    print(f"  Deterministic Total Exposure: ${fin_port.deterministic_scenario_exposure_usd:,.2f}")
    print(f"  Expected Loss (ML-Weighted):  ${fin_port.probability_weighted_expected_loss_usd:,.2f}")
    print(f"  Methodology: {fin_port.confidence_methodology}")
    print("=" * 80)


if __name__ == "__main__":
    run_demonstration()
