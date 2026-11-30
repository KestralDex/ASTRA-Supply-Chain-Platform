"""
Integration and validation tests for ASTRA Enterprise Datasets & External Adapters:
1. GLEC Framework v3.0 & ISO 14083 Carbon Emissions Factors
2. NOAA / USGS Weather & Natural Hazard Geofencing Adapter
3. Enterprise Multi-Tier Digital Twin Topology (50-node Benchmark)
4. Freight Spot Rate & Tariff Benchmarks
"""

from pathlib import Path
import pytest

from src.context.disruption import DisruptionCategory, DisruptionSeverity
from src.context.weather_feed import (
    HazardAlert,
    WeatherHazardAdapter,
    haversine_distance_km,
    point_in_polygon,
)
from src.data.carbon_loader import CarbonEmissionsRegistry
from src.data.freight_loader import FreightRateRegistry
from src.network.loader import load_enterprise_twin
from src.network.models import GeoCoordinate, NodeType, TransportMode
from src.simulation.cascade import CascadingEngine
from tests.fixtures.synthetic_network import create_demo_supply_chain


def test_glec_carbon_emissions_registry():
    registry = CarbonEmissionsRegistry.get_instance()
    assert "OCEAN" in registry.factors
    assert "AIR" in registry.factors
    assert "RAIL" in registry.factors
    assert "ROAD" in registry.factors

    ocean_intensity = registry.get_emission_intensity(TransportMode.OCEAN)
    air_intensity = registry.get_emission_intensity(TransportMode.AIR)
    road_intensity = registry.get_emission_intensity(TransportMode.ROAD)

    # Air freight is significantly more carbon intensive than ocean
    assert air_intensity > road_intensity > ocean_intensity

    # Calculate actual route emissions
    ocean_co2 = registry.calculate_lane_carbon(TransportMode.OCEAN, distance_km=10000, quantity_units=500)
    air_co2 = registry.calculate_lane_carbon(TransportMode.AIR, distance_km=10000, quantity_units=500)
    assert air_co2 > ocean_co2 > 0


def test_weather_hazard_geofencing_and_cascade():
    twin = create_demo_supply_chain()
    adapter = WeatherHazardAdapter()
    alerts = adapter.load_alerts()
    assert len(alerts) >= 1

    # Find the hurricane alert targeting SoCal / US West Coast
    hurricane = next(a for a in alerts if "HURRICANE" in a.alert_id)
    impacted_nodes = adapter.geofence_nodes(hurricane, twin)

    # PORT-US-LAX (33.74, -118.27) must be accurately geofenced inside the alert polygon
    impacted_ids = [n.node_id for n in impacted_nodes]
    assert "PORT-US-LAX" in impacted_ids

    # Construct disruption event and run simulation
    event = adapter.create_disruption_event(hurricane, impacted_nodes)
    assert event.category == DisruptionCategory.WEATHER
    assert event.severity == DisruptionSeverity.CRITICAL
    assert event.estimated_duration_hours == 96.0
    assert "PORT-US-LAX" in event.affected_node_ids

    # Cascade simulation must propagate through geofenced disruption
    engine = CascadingEngine()
    cascade_res = engine.simulate(twin, event)
    assert cascade_res.total_impacted_nodes >= 1


def test_haversine_and_point_in_polygon_geometry():
    p1 = GeoCoordinate(lat=34.05, lon=-118.25)  # Los Angeles
    p2 = GeoCoordinate(lat=41.88, lon=-87.63)   # Chicago
    dist = haversine_distance_km(p1, p2)
    assert 2700.0 < dist < 3000.0  # Approx 2,800 km

    poly = [[-120.0, 30.0], [-115.0, 30.0], [-115.0, 36.0], [-120.0, 36.0], [-120.0, 30.0]]
    assert point_in_polygon(p1, poly) is True
    assert point_in_polygon(p2, poly) is False


def test_enterprise_multi_tier_digital_twin_loader():
    twin = load_enterprise_twin()
    assert len(twin.get_all_nodes()) >= 20
    assert len(twin.get_all_lanes()) >= 15

    # Verify multi-tier hierarchy
    tsmc = twin.get_node("SUP-TW-TSMC")
    foxconn = twin.get_node("MFG-CN-FOX")
    lax = twin.get_node("PORT-US-LAX")
    chi_dc = twin.get_node("DC-US-CHI")
    midwest = twin.get_node("MKT-US-MIDW")

    assert tsmc is not None and tsmc.node_type == NodeType.SUPPLIER
    assert foxconn is not None
    assert lax is not None and lax.node_type == NodeType.PORT
    assert chi_dc is not None and chi_dc.node_type == NodeType.DISTRIBUTION_CENTER
    assert midwest is not None and midwest.node_type == NodeType.CUSTOMER_MARKET

    # Test end-to-end Dijkstra routing from Asian port to US Retail Market
    path_res = twin.find_shortest_path("PORT-CN-SHA", "MKT-US-MIDW", weight_attribute="transit_time_days")
    assert path_res is not None
    node_path, lane_path, total_transit = path_res
    assert total_transit > 0
    assert node_path[0] == "PORT-CN-SHA"
    assert node_path[-1] == "MKT-US-MIDW"
    assert len(lane_path) >= 2


def test_freight_rate_benchmarks():
    registry = FreightRateRegistry.get_instance()
    assert len(registry.tariffs) >= 10

    # Test corridor-specific tariff lookup
    air_tariff = registry.lookup_tariff("AIR", "EAST_ASIA", "US_WEST_COAST")
    ocean_tariff = registry.lookup_tariff("OCEAN", "EAST_ASIA", "US_WEST_COAST")

    assert air_tariff.expedited_transit_days < ocean_tariff.standard_transit_days
    assert air_tariff.expedited_cost_per_unit_usd > ocean_tariff.standard_cost_per_unit_usd
    assert air_tariff.co2e_kg_per_unit > ocean_tariff.co2e_kg_per_unit
