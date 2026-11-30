"""
Tests for ASTRA Supply Chain Digital Twin Graph Engine.
Verifies topology construction, upstream/downstream traversals, Dijkstra routing,
bottleneck detection, and serialization.
"""

import pytest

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
from tests.fixtures.synthetic_network import create_demo_supply_chain


def test_geocoordinate_validation():
    # Valid
    coord = GeoCoordinate(lat=33.74, lon=-118.26)
    assert coord.lat == 33.74
    assert coord.lon == -118.26

    # Invalid latitude
    with pytest.raises(ValueError, match="Latitude"):
        GeoCoordinate(lat=95.0, lon=0.0)

    # Invalid longitude
    with pytest.raises(ValueError, match="Longitude"):
        GeoCoordinate(lat=0.0, lon=-185.0)


def test_graph_node_and_lane_insertion():
    twin = SupplyChainTwin(name="TestTwin")
    node_a = SupplyChainNode(
        node_id="N-A",
        name="Node A",
        node_type=NodeType.SUPPLIER,
        coordinates=GeoCoordinate(lat=10.0, lon=10.0),
        country="Country A",
        city="City A",
        region="Region A",
    )
    node_b = SupplyChainNode(
        node_id="N-B",
        name="Node B",
        node_type=NodeType.DISTRIBUTION_CENTER,
        coordinates=GeoCoordinate(lat=20.0, lon=20.0),
        country="Country B",
        city="City B",
        region="Region B",
    )
    twin.add_node(node_a)
    twin.add_node(node_b)

    lane = TransportLane(
        lane_id="L-AB",
        origin_node_id="N-A",
        destination_node_id="N-B",
        mode=TransportMode.ROAD,
        transit_time_days=2.0,
        cost_per_unit_usd=5.0,
        carbon_kg_per_unit=1.0,
    )
    twin.add_lane(lane)

    assert twin.get_node("N-A") is not None
    assert twin.get_lane("L-AB") is not None
    assert len(twin.get_all_nodes()) == 2
    assert len(twin.get_all_lanes()) == 1


def test_lane_insertion_fails_on_missing_node():
    twin = SupplyChainTwin()
    twin.add_node(
        SupplyChainNode(
            node_id="N-A",
            name="Node A",
            node_type=NodeType.SUPPLIER,
            coordinates=GeoCoordinate(lat=0.0, lon=0.0),
            country="Country",
            city="City",
            region="Region",
        )
    )
    invalid_lane = TransportLane(
        lane_id="L-INVALID",
        origin_node_id="N-A",
        destination_node_id="N-NONEXISTENT",
        mode=TransportMode.ROAD,
        transit_time_days=1.0,
        cost_per_unit_usd=1.0,
        carbon_kg_per_unit=1.0,
    )
    with pytest.raises(KeyError, match="Destination node 'N-NONEXISTENT'"):
        twin.add_lane(invalid_lane)


def test_upstream_dependency_traversal():
    twin = create_demo_supply_chain()
    # Upstream of DC Chicago (DC-US-ORD) should include suppliers, plant, and LAX port
    upstream = twin.get_upstream_dependencies("DC-US-ORD")

    assert "SUP-ASIA-01" in upstream
    assert "PORT-US-LAX" in upstream
    assert "PLANT-MX-01" in upstream
    assert "SUP-LATAM-02" in upstream
    assert "SUP-US-03" in upstream
    # Customer markets should NOT be upstream of the DC
    assert "MKT-US-WEST" not in upstream
    assert "MKT-US-MIDWEST" not in upstream


def test_downstream_impact_traversal():
    twin = create_demo_supply_chain()
    # If Port LAX is disrupted, downstream impacts include DC Chicago, West Coast Market, and Midwest Market
    downstream = twin.get_downstream_impact("PORT-US-LAX")

    assert "MKT-US-WEST" in downstream
    assert "DC-US-ORD" in downstream
    assert "MKT-US-MIDWEST" in downstream
    # European DC and Asian supplier should NOT be downstream of LAX
    assert "SUP-ASIA-01" not in downstream
    assert "DC-EU-FRA" not in downstream


def test_impacted_shipment_discovery():
    twin = create_demo_supply_chain()
    # Port LAX disruption
    impacted = twin.get_impacted_shipments_for_node("PORT-US-LAX")
    impacted_ids = [s.shipment_id for s in impacted]

    assert "SHP-DEMO-001" in impacted_ids  # destined for DC-US-ORD via LAX
    assert "SHP-DEMO-002" in impacted_ids  # destined for MKT-US-WEST via LAX
    assert "SHP-DEMO-004" not in impacted_ids  # routes to Europe (Rotterdam)


def test_shortest_path_routing_by_speed_vs_cost():
    twin = create_demo_supply_chain()

    # Path from Asia to LAX port minimizing transit time should choose AIR (2 days)
    air_path = twin.find_shortest_path(
        origin_id="SUP-ASIA-01",
        destination_id="PORT-US-LAX",
        weight_attribute="transit_time_days",
    )
    assert air_path is not None
    node_path, lane_path, total_time = air_path
    assert "LANE-ASIA-LAX-AIR" in lane_path
    assert total_time == pytest.approx(2.0)

    # Path from Asia to LAX port minimizing cost should choose OCEAN ($4.50)
    ocean_path = twin.find_shortest_path(
        origin_id="SUP-ASIA-01",
        destination_id="PORT-US-LAX",
        weight_attribute="cost_per_unit_usd",
    )
    assert ocean_path is not None
    _, lane_path_cost, total_cost = ocean_path
    assert "LANE-ASIA-LAX-OCEAN" in lane_path_cost
    assert total_cost == pytest.approx(4.50)


def test_detour_routing_with_node_exclusion():
    twin = create_demo_supply_chain()

    # Route from Plant to DC Chicago normally takes 2.5 days via ROAD or 4 days via RAIL
    fastest_lane = twin.find_shortest_path(
        origin_id="PLANT-MX-01",
        destination_id="DC-US-ORD",
        weight_attribute="transit_time_days",
    )
    assert fastest_lane is not None
    assert "LANE-PLANT-ORD-ROAD" in fastest_lane[1]

    # Exclude ROAD lane (e.g. border highway blockade) -> falls back to RAIL
    rail_detour = twin.find_shortest_path(
        origin_id="PLANT-MX-01",
        destination_id="DC-US-ORD",
        weight_attribute="transit_time_days",
        excluded_lanes={"LANE-PLANT-ORD-ROAD"},
    )
    assert rail_detour is not None
    assert "LANE-PLANT-ORD-RAIL" in rail_detour[1]
    assert rail_detour[2] == pytest.approx(4.0)


def test_network_metrics_and_bottleneck_detection():
    twin = create_demo_supply_chain()
    metrics = twin.compute_network_metrics()

    assert metrics.total_nodes == 12
    assert metrics.total_lanes == 14
    assert metrics.nodes_by_type["PORT"] == 3
    assert metrics.nodes_by_type["SUPPLIER"] == 3
    assert metrics.isolated_nodes == []
    assert metrics.average_degree > 0


def test_serialization_roundtrip():
    twin = create_demo_supply_chain()
    serialized = twin.to_dict()

    assert isinstance(serialized, dict)
    assert len(serialized["nodes"]) == 12
    assert len(serialized["lanes"]) == 14
    assert len(serialized["shipments"]) == 4

    restored = SupplyChainTwin.from_dict(serialized)
    assert len(restored.get_all_nodes()) == 12
    assert len(restored.get_all_lanes()) == 14
    assert len(restored.get_all_shipments()) == 4

    # Verify traversal works identically on restored twin
    assert restored.get_downstream_impact("PORT-US-LAX") == twin.get_downstream_impact("PORT-US-LAX")
