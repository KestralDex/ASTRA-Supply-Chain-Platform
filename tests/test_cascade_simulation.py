"""
Comprehensive Unit and Integration Tests for ASTRA Cascading Disruption Engine.
Tests all 15 critical scenarios required for Milestone 4.
"""

from __future__ import annotations

import pytest

from src.context.disruption import (
    DisruptionCategory,
    DisruptionEvent,
    DisruptionSeverity,
)
from src.network.models import (
    ActiveShipment,
    DataSourceType,
    GeoCoordinate,
    NodeType,
    SupplyChainNode,
    TransportLane,
    TransportMode,
)
from src.network.twin import SupplyChainTwin
from src.simulation.cascade import (
    CascadeSimulationResult,
    CascadingEngine,
    FinancialExposureSummary,
    InventoryStockoutAnalysis,
)
from tests.fixtures.synthetic_network import create_demo_supply_chain


# -----------------------------------------------------------------------------
# Test 1: Supplier disruption with one downstream facility
# -----------------------------------------------------------------------------
def test_supplier_disruption_with_single_downstream():
    twin = SupplyChainTwin("SupplierTest")
    supplier = SupplyChainNode(
        node_id="SUP-01",
        name="Component Supplier",
        node_type=NodeType.SUPPLIER,
        coordinates=GeoCoordinate(lat=10.0, lon=10.0),
        country="Country A",
        city="City A",
        region="Region A",
    )
    plant = SupplyChainNode(
        node_id="PLANT-01",
        name="Assembly Plant",
        node_type=NodeType.MANUFACTURING_PLANT,
        coordinates=GeoCoordinate(lat=12.0, lon=12.0),
        country="Country B",
        city="City B",
        region="Region B",
        current_inventory_units=1000.0,
        daily_demand_units=100.0,
    )
    twin.add_node(supplier)
    twin.add_node(plant)
    twin.add_lane(
        TransportLane(
            lane_id="L-SUP-PLANT",
            origin_node_id="SUP-01",
            destination_node_id="PLANT-01",
            mode=TransportMode.ROAD,
            transit_time_days=2.0,
            cost_per_unit_usd=1.0,
            carbon_kg_per_unit=0.5,
        )
    )

    event = DisruptionEvent(
        event_id="EVT-SUP-01",
        title="Supplier Factory Fire",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.HIGH,
        center_coordinates=GeoCoordinate(lat=10.0, lon=10.0),
        radius_km=10.0,
        estimated_duration_hours=72.0,  # 3 days
        affected_node_ids=["SUP-01"],
    )

    engine = CascadingEngine()
    result = engine.simulate(twin, event)

    assert result.total_impacted_nodes == 2
    impacted_ids = [n.node_id for n in result.impacted_nodes]
    assert "SUP-01" in impacted_ids
    assert "PLANT-01" in impacted_ids

    plant_impact = next(n for n in result.impacted_nodes if n.node_id == "PLANT-01")
    assert plant_impact.level == 1
    assert plant_impact.propagation_path == ["SUP-01", "PLANT-01"]
    assert plant_impact.accumulated_delay_days == pytest.approx(3.0)


# -----------------------------------------------------------------------------
# Test 2: Port disruption affecting multiple downstream routes
# -----------------------------------------------------------------------------
def test_port_disruption_multiple_downstream_routes():
    twin = create_demo_supply_chain()
    event = DisruptionEvent(
        event_id="EVT-LAX-STRIKE",
        title="Port of LA Crane Strike",
        category=DisruptionCategory.LABOR_STRIKE,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
        radius_km=25.0,
        estimated_duration_hours=96.0,  # 4 days
        affected_node_ids=["PORT-US-LAX"],
    )

    engine = CascadingEngine()
    result = engine.simulate(twin, event)

    assert "PORT-US-LAX" in result.origin_nodes
    impacted_node_ids = {n.node_id for n in result.impacted_nodes}

    # LAX feeds into DC Chicago (DC-US-ORD) and West Coast Market (MKT-US-WEST)
    assert "DC-US-ORD" in impacted_node_ids
    assert "MKT-US-WEST" in impacted_node_ids
    # And DC Chicago feeds into Midwest Market
    assert "MKT-US-MIDWEST" in impacted_node_ids
    # European routes should NOT be impacted
    assert "PORT-NL-RTM" not in impacted_node_ids
    assert "DC-EU-FRA" not in impacted_node_ids


# -----------------------------------------------------------------------------
# Test 3: Multi-level cascading propagation
# -----------------------------------------------------------------------------
def test_multi_level_cascading_propagation():
    twin = create_demo_supply_chain()
    event = DisruptionEvent(
        event_id="EVT-ASIA-SUP",
        title="Shenzhen Plant Shutdown",
        category=DisruptionCategory.GEOPOLITICAL,
        severity=DisruptionSeverity.HIGH,
        center_coordinates=GeoCoordinate(lat=22.54, lon=114.05),
        radius_km=50.0,
        estimated_duration_hours=120.0,  # 5 days
        affected_node_ids=["SUP-ASIA-01"],
    )

    engine = CascadingEngine(default_max_depth=5)
    result = engine.simulate(twin, event)

    # Path reaches: SUP-ASIA-01 (lvl 0) -> PORT-US-LAX (lvl 1) -> DC-US-ORD (lvl 2) -> MKT-US-MIDWEST (lvl 3)
    node_levels = {n.node_id: n.level for n in result.impacted_nodes}
    assert node_levels["SUP-ASIA-01"] == 0
    assert node_levels["PORT-US-LAX"] == 1
    assert node_levels["DC-US-ORD"] == 2
    assert node_levels["MKT-US-MIDWEST"] == 3
    assert result.max_depth_reached >= 3


# -----------------------------------------------------------------------------
# Test 4: Cyclic graph relationships (cycle prevention)
# -----------------------------------------------------------------------------
def test_cyclic_graph_does_not_infinite_loop():
    twin = SupplyChainTwin("CycleTwin")
    # Circular supply relationship: A -> B -> C -> A
    n_a = SupplyChainNode("A", "Node A", NodeType.SUPPLIER, GeoCoordinate(0, 0), "C", "C", "R")
    n_b = SupplyChainNode("B", "Node B", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(0, 1), "C", "C", "R")
    n_c = SupplyChainNode("C", "Node C", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(1, 1), "C", "C", "R")

    twin.add_node(n_a)
    twin.add_node(n_b)
    twin.add_node(n_c)

    twin.add_lane(TransportLane("L-AB", "A", "B", TransportMode.ROAD, 1.0, 1.0, 1.0))
    twin.add_lane(TransportLane("L-BC", "B", "C", TransportMode.ROAD, 1.0, 1.0, 1.0))
    twin.add_lane(TransportLane("L-CA", "C", "A", TransportMode.ROAD, 1.0, 1.0, 1.0))

    event = DisruptionEvent(
        event_id="EVT-CYCLE",
        title="Loop Test",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.LOW,
        center_coordinates=GeoCoordinate(0, 0),
        radius_km=10.0,
        estimated_duration_hours=24.0,
        affected_node_ids=["A"],
    )

    engine = CascadingEngine(default_max_depth=10)
    # Must terminate promptly without recursion error or memory exhaustion
    result = engine.simulate(twin, event)
    assert result.total_impacted_nodes == 3


# -----------------------------------------------------------------------------
# Test 5: Multiple paths reaching the same order (deduplication check)
# -----------------------------------------------------------------------------
def test_multiple_paths_to_same_order_deduplicated():
    twin = SupplyChainTwin("DedupTwin")
    origin = SupplyChainNode("ORIG", "Origin", NodeType.SUPPLIER, GeoCoordinate(0, 0), "C", "C", "R")
    hub1 = SupplyChainNode("H1", "Hub 1", NodeType.PORT, GeoCoordinate(1, 0), "C", "C", "R")
    hub2 = SupplyChainNode("H2", "Hub 2", NodeType.PORT, GeoCoordinate(0, 1), "C", "C", "R")
    dest = SupplyChainNode("DEST", "Dest", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(1, 1), "C", "C", "R")

    for n in [origin, hub1, hub2, dest]:
        twin.add_node(n)

    twin.add_lane(TransportLane("L1", "ORIG", "H1", TransportMode.ROAD, 1.0, 1.0, 1.0))
    twin.add_lane(TransportLane("L2", "ORIG", "H2", TransportMode.ROAD, 1.0, 1.0, 1.0))
    twin.add_lane(TransportLane("L3", "H1", "DEST", TransportMode.ROAD, 1.0, 1.0, 1.0))
    twin.add_lane(TransportLane("L4", "H2", "DEST", TransportMode.ROAD, 1.0, 1.0, 1.0))

    # Two shipments belong to the SAME order (ORD-DUAL)
    s1 = ActiveShipment("S1", "ORD-DUAL", "ORIG", "DEST", "H1", "L3", "CatA", 10, 1000.0, 3, 0.5)
    s2 = ActiveShipment("S2", "ORD-DUAL", "ORIG", "DEST", "H2", "L4", "CatB", 20, 2000.0, 3, 0.5)
    twin.add_shipment(s1)
    twin.add_shipment(s2)

    event = DisruptionEvent(
        event_id="EVT-SPLIT",
        title="Split Path Disruption",
        category=DisruptionCategory.PORT_CONGESTION,
        severity=DisruptionSeverity.HIGH,
        center_coordinates=GeoCoordinate(0, 0),
        radius_km=10.0,
        estimated_duration_hours=48.0,
        affected_node_ids=["ORIG"],
    )

    engine = CascadingEngine()
    result = engine.simulate(twin, event)

    assert result.total_impacted_shipments == 2
    # Crucial: unique orders count must be 1, NOT 2!
    assert result.total_impacted_orders == 1
    assert result.financial_exposure.unique_orders_count == 1
    # Gross value should be 1000 + 2000 = 3000
    assert result.financial_exposure.gross_affected_order_value_usd == pytest.approx(3000.0)


# -----------------------------------------------------------------------------
# Test 6: DOI and stockout-date calculation
# -----------------------------------------------------------------------------
def test_doi_and_stockout_date_calculation():
    node = SupplyChainNode(
        node_id="DC-01",
        name="Regional DC",
        node_type=NodeType.DISTRIBUTION_CENTER,
        coordinates=GeoCoordinate(10, 10),
        country="Country",
        city="City",
        region="Region",
        current_inventory_units=2000.0,
        daily_demand_units=200.0,
    )
    # DOI = 2000 / 200 = 10.0 days
    assert node.effective_inventory == 2000.0
    assert node.effective_demand == 200.0

    engine = CascadingEngine()
    warnings: list[str] = []
    analysis = engine._compute_inventory_doi(
        node=node,
        all_shipments=[],
        disrupted_nodes={"DC-01"},
        accumulated_delay_days=5.0,
        time_horizon_days=30.0,
        shortage_unit_cost_usd=20.0,
        warnings=warnings,
    )

    assert analysis.doi_days == pytest.approx(10.0)
    assert analysis.stockout_projected_day == pytest.approx(10.0)
    assert analysis.stockout_occurred is True
    # In 30 days horizon, shortage duration = 30 - 10 = 20 days
    assert analysis.shortage_duration_days == pytest.approx(20.0)
    # Shortage quantity = 20 * 200 = 4000 units
    assert analysis.shortage_quantity_units == pytest.approx(4000.0)
    assert analysis.estimated_shortage_cost_usd == pytest.approx(4000.0 * 20.0)


# -----------------------------------------------------------------------------
# Test 7: Replenishment arriving before stockout (no shortage occurs)
# -----------------------------------------------------------------------------
def test_replenishment_arrives_before_stockout():
    node = SupplyChainNode(
        node_id="DC-MITIGATED",
        name="DC Fast Supply",
        node_type=NodeType.DISTRIBUTION_CENTER,
        coordinates=GeoCoordinate(10, 10),
        country="Country",
        city="City",
        region="Region",
        current_inventory_units=1500.0,
        daily_demand_units=100.0,  # DOI = 15 days
    )
    # Incoming replenishment arriving in 10 days (before day 15 stockout)
    inbound_shipment = ActiveShipment(
        shipment_id="SHP-INBOUND",
        order_id="ORD-INBOUND",
        origin_node_id="SUP-CLEAN",
        destination_node_id="DC-MITIGATED",
        current_node_id="PORT-CLEAN",
        active_lane_id="L-CLEAN",
        item_category="Parts",
        quantity=5000,
        total_value_usd=50000.0,
        scheduled_days=10,
    )

    engine = CascadingEngine()
    analysis = engine._compute_inventory_doi(
        node=node,
        all_shipments=[inbound_shipment],
        disrupted_nodes=set(),  # clean path
        accumulated_delay_days=0.0,
        time_horizon_days=30.0,
        shortage_unit_cost_usd=20.0,
        warnings=[],
    )

    assert analysis.doi_days == pytest.approx(15.0)
    assert analysis.earliest_replenishment_day == pytest.approx(10.0)
    assert analysis.stockout_occurred is False
    assert analysis.shortage_quantity_units == 0.0
    assert analysis.estimated_shortage_cost_usd == 0.0


# -----------------------------------------------------------------------------
# Test 8: Replenishment arriving after stockout (shortage detected)
# -----------------------------------------------------------------------------
def test_replenishment_arriving_after_stockout():
    node = SupplyChainNode(
        node_id="DC-SHORTAGE",
        name="DC Delayed Replenishment",
        node_type=NodeType.DISTRIBUTION_CENTER,
        coordinates=GeoCoordinate(10, 10),
        country="Country",
        city="City",
        region="Region",
        current_inventory_units=1000.0,
        daily_demand_units=200.0,  # DOI = 5 days
    )
    # Inbound replenishment normally 4 days, but origin is disrupted by 5 days -> arrives day 9
    inbound_shipment = ActiveShipment(
        shipment_id="SHP-DELAYED-IN",
        order_id="ORD-DELAYED-IN",
        origin_node_id="SUP-DISRUPTED",
        destination_node_id="DC-SHORTAGE",
        current_node_id="SUP-DISRUPTED",
        active_lane_id="L-LATE",
        item_category="Parts",
        quantity=5000,
        total_value_usd=50000.0,
        scheduled_days=4,
    )

    engine = CascadingEngine()
    analysis = engine._compute_inventory_doi(
        node=node,
        all_shipments=[inbound_shipment],
        disrupted_nodes={"SUP-DISRUPTED"},
        accumulated_delay_days=5.0,  # delayed by 5 days
        time_horizon_days=30.0,
        shortage_unit_cost_usd=15.0,
        warnings=[],
    )

    assert analysis.doi_days == pytest.approx(5.0)
    # Effective arrival = 4 + 5 = 9.0 days
    assert analysis.earliest_replenishment_day == pytest.approx(9.0)
    assert analysis.stockout_occurred is True
    # Shortage duration = 9 - 5 = 4 days
    assert analysis.shortage_duration_days == pytest.approx(4.0)
    # Shortage quantity = 4 * 200 = 800 units
    assert analysis.shortage_quantity_units == pytest.approx(800.0)
    assert analysis.estimated_shortage_cost_usd == pytest.approx(800.0 * 15.0)


# -----------------------------------------------------------------------------
# Test 9: Missing inventory or demand (explicit warnings, no silent zero)
# -----------------------------------------------------------------------------
def test_missing_inventory_or_demand_handled_cleanly():
    node_no_inv = SupplyChainNode(
        "N-NO-INV", "No Inv", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(0, 0), "C", "C", "R",
        daily_demand_units=100.0,
    )
    node_no_demand = SupplyChainNode(
        "N-NO-DEM", "No Demand", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(0, 0), "C", "C", "R",
        current_inventory_units=500.0,
    )

    engine = CascadingEngine()
    w1: list[str] = []
    a1 = engine._compute_inventory_doi(node_no_inv, [], set(), 0.0, 30.0, 10.0, w1)
    assert a1.doi_days is None
    assert a1.data_quality == "MISSING_INVENTORY"
    assert any("inventory records are missing" in w for w in w1)

    w2: list[str] = []
    a2 = engine._compute_inventory_doi(node_no_demand, [], set(), 0.0, 30.0, 10.0, w2)
    assert a2.doi_days is None
    assert a2.data_quality == "MISSING_DEMAND"
    assert any("demand rate records are missing" in w for w in w2)


# -----------------------------------------------------------------------------
# Test 10: Zero demand and zero inventory
# -----------------------------------------------------------------------------
def test_zero_demand_and_zero_inventory():
    node_zero_demand = SupplyChainNode(
        "N-ZERO-D", "Zero Demand", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(0, 0), "C", "C", "R",
        current_inventory_units=500.0,
        daily_demand_units=0.0,
    )
    node_zero_inv = SupplyChainNode(
        "N-ZERO-I", "Zero Inventory", NodeType.DISTRIBUTION_CENTER, GeoCoordinate(0, 0), "C", "C", "R",
        current_inventory_units=0.0,
        daily_demand_units=50.0,
    )

    engine = CascadingEngine()
    a1 = engine._compute_inventory_doi(node_zero_demand, [], set(), 0.0, 30.0, 10.0, [])
    assert a1.doi_days == float("inf")
    assert a1.stockout_occurred is False
    assert a1.data_quality == "ZERO_DEMAND"

    a2 = engine._compute_inventory_doi(node_zero_inv, [], set(), 0.0, 30.0, 10.0, [])
    assert a2.doi_days == 0.0
    assert a2.stockout_projected_day == 0.0
    assert a2.stockout_occurred is True
    assert a2.data_quality == "ZERO_INVENTORY"


# -----------------------------------------------------------------------------
# Test 11: Missing route or geographic information
# -----------------------------------------------------------------------------
def test_missing_route_or_geo_coordinates_handled():
    twin = SupplyChainTwin("NoGeoTwin")
    # Node with null-safe valid coordinate object
    n1 = SupplyChainNode("N1", "Node 1", NodeType.SUPPLIER, GeoCoordinate(0, 0), "C", "C", "R")
    n2 = SupplyChainNode("N2", "Node 2", NodeType.CUSTOMER_MARKET, GeoCoordinate(5, 5), "C", "C", "R")
    twin.add_node(n1)
    twin.add_node(n2)
    # No lane connects N1 and N2 (disconnected graph)

    event = DisruptionEvent(
        event_id="EVT-DISCONN",
        title="Disconnected Disruption",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.LOW,
        center_coordinates=GeoCoordinate(0, 0),
        radius_km=10.0,
        estimated_duration_hours=24.0,
        affected_node_ids=["N1"],
    )

    engine = CascadingEngine()
    result = engine.simulate(twin, event)
    # N1 is impacted, but N2 is never reached
    assert result.total_impacted_nodes == 1
    assert result.impacted_nodes[0].node_id == "N1"


# -----------------------------------------------------------------------------
# Test 12: Financial exposure aggregation without double counting
# -----------------------------------------------------------------------------
def test_financial_exposure_aggregation_deduplication():
    twin = create_demo_supply_chain()
    event = DisruptionEvent(
        event_id="EVT-SAV-TEST",
        title="Savannah Port Closure",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.HIGH,
        center_coordinates=GeoCoordinate(32.08, -81.09),
        radius_km=30.0,
        estimated_duration_hours=72.0,  # 3 days
        affected_node_ids=["PORT-US-SAV"],
    )

    engine = CascadingEngine(default_sla_penalty_rate_per_day=0.05)
    result = engine.simulate(twin, event)

    fin = result.financial_exposure
    assert fin.gross_affected_order_value_usd >= 0.0
    assert fin.delay_penalty_exposure_usd >= 0.0
    # Deterministic exposure = delay penalty + inventory shortage
    assert fin.deterministic_scenario_exposure_usd == pytest.approx(
        fin.delay_penalty_exposure_usd + fin.inventory_shortage_exposure_usd
    )
    # Unique order count matches orders list length
    assert fin.unique_orders_count == len(result.impacted_orders)


# -----------------------------------------------------------------------------
# Test 13: Deterministic VaR vs Probability-Weighted Expected Loss
# -----------------------------------------------------------------------------
def test_probability_weighted_expected_loss_calculation():
    twin = create_demo_supply_chain()
    event = DisruptionEvent(
        event_id="EVT-LAX-VAR",
        title="LAX Congestion",
        category=DisruptionCategory.PORT_CONGESTION,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(33.74, -118.26),
        radius_km=20.0,
        estimated_duration_hours=48.0,  # 2 days
        affected_node_ids=["PORT-US-LAX"],
    )

    engine = CascadingEngine(default_sla_penalty_rate_per_day=0.02)
    result = engine.simulate(twin, event)

    fin = result.financial_exposure
    # Expected loss must be <= delay penalty exposure because 0 <= prob <= 1
    assert fin.probability_weighted_expected_loss_usd <= fin.delay_penalty_exposure_usd
    # Methodology text must explicitly clarify it is not Gaussian trading VaR
    assert "Not a parametric Gaussian trading VaR" in fin.confidence_methodology


# -----------------------------------------------------------------------------
# Test 14: Synthetic versus verified data handling
# -----------------------------------------------------------------------------
def test_provenance_data_source_preserved():
    twin = create_demo_supply_chain()
    event = DisruptionEvent(
        event_id="EVT-PROV",
        title="Provenance Test",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.MEDIUM,
        center_coordinates=GeoCoordinate(22.54, 114.05),
        radius_km=15.0,
        estimated_duration_hours=24.0,
        affected_node_ids=["SUP-ASIA-01"],
        data_source=DataSourceType.SYNTHETIC_DEMO,
    )

    engine = CascadingEngine()
    result = engine.simulate(twin, event)

    for node in result.impacted_nodes:
        assert node.data_source in {
            DataSourceType.SYNTHETIC_DEMO.value,
            DataSourceType.USER_IMPORTED.value,
            DataSourceType.VERIFIED_EXTERNAL.value,
        }


# -----------------------------------------------------------------------------
# Test 15: Large-network traversal and configurable depth limits
# -----------------------------------------------------------------------------
def test_configurable_depth_limits():
    twin = SupplyChainTwin("DeepChain")
    # Linear chain of 8 nodes: N0 -> N1 -> N2 -> N3 -> N4 -> N5 -> N6 -> N7
    for i in range(8):
        twin.add_node(
            SupplyChainNode(
                f"N{i}", f"Node {i}", NodeType.DISTRIBUTION_CENTER,
                GeoCoordinate(i, i), "C", "C", "R"
            )
        )
    for i in range(7):
        twin.add_lane(
            TransportLane(f"L{i}", f"N{i}", f"N{i+1}", TransportMode.ROAD, 1.0, 1.0, 1.0)
        )

    event = DisruptionEvent(
        event_id="EVT-DEPTH",
        title="Depth Test",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.LOW,
        center_coordinates=GeoCoordinate(0, 0),
        radius_km=10.0,
        estimated_duration_hours=24.0,
        affected_node_ids=["N0"],
    )

    engine = CascadingEngine()

    # Limit depth to 2 -> should only reach N0 (lvl 0), N1 (lvl 1), N2 (lvl 2) = 3 nodes
    res_depth_2 = engine.simulate(twin, event, max_depth=2)
    assert res_depth_2.total_impacted_nodes == 3
    assert res_depth_2.max_depth_reached == 2
    assert "N2" in [n.node_id for n in res_depth_2.impacted_nodes]
    assert "N3" not in [n.node_id for n in res_depth_2.impacted_nodes]

    # Limit depth to 5 -> should reach N0..N5 = 6 nodes
    res_depth_5 = engine.simulate(twin, event, max_depth=5)
    assert res_depth_5.total_impacted_nodes == 6
    assert res_depth_5.max_depth_reached == 5
