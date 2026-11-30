"""
ASTRA Synthetic Supply Chain Demonstration Fixtures.

All entities in this fixture are explicitly stamped with DataSourceType.SYNTHETIC_DEMO.
Never to be confused with live production customer data.
"""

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


def create_demo_supply_chain() -> SupplyChainTwin:
    """
    Builds a benchmark multi-tier global supply chain:
    - Tier-1 Suppliers in Asia, LATAM, and US.
    - Assembly Plant in Mexico.
    - Major Gateway Ports (LAX, Savannah, Rotterdam).
    - Regional Distribution Centers (Chicago, Frankfurt).
    - Customer Destination Markets.
    - Multi-modal lanes (Ocean, Road, Air, Rail) with primary and detour routes.
    """
    twin = SupplyChainTwin(name="ASTRA-Benchmark-Demo-Twin")

    # 1. NODES
    nodes = [
        # Suppliers
        SupplyChainNode(
            node_id="SUP-ASIA-01",
            name="Shenzhen Precision Microelectronics",
            node_type=NodeType.SUPPLIER,
            coordinates=GeoCoordinate(lat=22.5431, lon=114.0579),
            country="China",
            city="Shenzhen",
            region="Pacific Asia",
            capacity_per_day=15000.0,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"tier": 1, "lead_time_days": 14},
        ),
        SupplyChainNode(
            node_id="SUP-LATAM-02",
            name="San Jose Polymer Materials",
            node_type=NodeType.SUPPLIER,
            coordinates=GeoCoordinate(lat=9.9281, lon=-84.0907),
            country="Costa Rica",
            city="San Jose",
            region="LATAM",
            capacity_per_day=8000.0,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"tier": 1, "lead_time_days": 7},
        ),
        SupplyChainNode(
            node_id="SUP-US-03",
            name="Austin Sensor Foundry",
            node_type=NodeType.SUPPLIER,
            coordinates=GeoCoordinate(lat=30.2672, lon=-97.7431),
            country="United States",
            city="Austin",
            region="USCA",
            capacity_per_day=12000.0,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"tier": 1, "lead_time_days": 3},
        ),
        # Manufacturing Plant
        SupplyChainNode(
            node_id="PLANT-MX-01",
            name="Monterrey High-Tech Assembly Plant",
            node_type=NodeType.MANUFACTURING_PLANT,
            coordinates=GeoCoordinate(lat=25.6866, lon=-100.3161),
            country="Mexico",
            city="Monterrey",
            region="LATAM",
            capacity_per_day=20000.0,
            current_inventory_units=20000.0,
            daily_demand_units=5000.0,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"daily_burn_rate_units": 5000},
        ),
        # Ports
        SupplyChainNode(
            node_id="PORT-US-LAX",
            name="Port of Los Angeles / Long Beach",
            node_type=NodeType.PORT,
            coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
            country="United States",
            city="Los Angeles",
            region="USCA",
            capacity_per_day=35000.0,
            current_dwell_days=3.8,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"teu_capacity": 45000},
        ),
        SupplyChainNode(
            node_id="PORT-US-SAV",
            name="Port of Savannah",
            node_type=NodeType.PORT,
            coordinates=GeoCoordinate(lat=32.0809, lon=-81.0912),
            country="United States",
            city="Savannah",
            region="USCA",
            capacity_per_day=22000.0,
            current_dwell_days=2.4,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"teu_capacity": 28000},
        ),
        SupplyChainNode(
            node_id="PORT-NL-RTM",
            name="Port of Rotterdam",
            node_type=NodeType.PORT,
            coordinates=GeoCoordinate(lat=51.9244, lon=4.4777),
            country="Netherlands",
            city="Rotterdam",
            region="Europe",
            capacity_per_day=40000.0,
            current_dwell_days=2.1,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"teu_capacity": 55000},
        ),
        # Regional Distribution Centers (DCs)
        SupplyChainNode(
            node_id="DC-US-ORD",
            name="Midwest Regional DC (Chicago)",
            node_type=NodeType.DISTRIBUTION_CENTER,
            coordinates=GeoCoordinate(lat=41.8781, lon=-87.6298),
            country="United States",
            city="Chicago",
            region="USCA",
            capacity_per_day=25000.0,
            current_inventory_units=45000.0,
            daily_demand_units=3000.0,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"safety_stock_units": 45000},
        ),
        SupplyChainNode(
            node_id="DC-EU-FRA",
            name="Continental Europe DC (Frankfurt)",
            node_type=NodeType.DISTRIBUTION_CENTER,
            coordinates=GeoCoordinate(lat=50.1109, lon=8.6821),
            country="Germany",
            city="Frankfurt",
            region="Europe",
            capacity_per_day=20000.0,
            current_inventory_units=35000.0,
            daily_demand_units=2500.0,
            data_source=DataSourceType.SYNTHETIC_DEMO,
            attributes={"safety_stock_units": 35000},
        ),
        # Customer Destination Markets
        SupplyChainNode(
            node_id="MKT-US-WEST",
            name="US West Coast Retail Market",
            node_type=NodeType.CUSTOMER_MARKET,
            coordinates=GeoCoordinate(lat=34.0522, lon=-118.2437),
            country="United States",
            city="Los Angeles",
            region="USCA",
            data_source=DataSourceType.SYNTHETIC_DEMO,
        ),
        SupplyChainNode(
            node_id="MKT-US-MIDWEST",
            name="US Midwest Retail Market",
            node_type=NodeType.CUSTOMER_MARKET,
            coordinates=GeoCoordinate(lat=41.8781, lon=-87.6298),
            country="United States",
            city="Chicago",
            region="USCA",
            data_source=DataSourceType.SYNTHETIC_DEMO,
        ),
        SupplyChainNode(
            node_id="MKT-EU-WEST",
            name="Western Europe Retail Market",
            node_type=NodeType.CUSTOMER_MARKET,
            coordinates=GeoCoordinate(lat=48.8566, lon=2.3522),
            country="France",
            city="Paris",
            region="Europe",
            data_source=DataSourceType.SYNTHETIC_DEMO,
        ),
    ]

    for n in nodes:
        twin.add_node(n)

    # 2. TRANSPORT LANES
    lanes = [
        # Inbound to Ports
        TransportLane(
            lane_id="LANE-ASIA-LAX-OCEAN",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="PORT-US-LAX",
            mode=TransportMode.OCEAN,
            transit_time_days=16.0,
            cost_per_unit_usd=4.50,
            carbon_kg_per_unit=1.8,
            distance_km=10500.0,
        ),
        TransportLane(
            lane_id="LANE-ASIA-LAX-AIR",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="PORT-US-LAX",
            mode=TransportMode.AIR,
            transit_time_days=2.0,
            cost_per_unit_usd=28.00,
            carbon_kg_per_unit=14.5,
            distance_km=10500.0,
        ),
        TransportLane(
            lane_id="LANE-ASIA-RTM-OCEAN",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="PORT-NL-RTM",
            mode=TransportMode.OCEAN,
            transit_time_days=26.0,
            cost_per_unit_usd=5.80,
            carbon_kg_per_unit=2.4,
            distance_km=18000.0,
        ),
        # Asia to Savannah Port (East Coast Alternate Gateway via Panama)
        TransportLane(
            lane_id="LANE-ASIA-SAV-OCEAN",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="PORT-US-SAV",
            mode=TransportMode.OCEAN,
            transit_time_days=22.0,
            cost_per_unit_usd=5.10,
            carbon_kg_per_unit=2.2,
            distance_km=15000.0,
        ),
        # Savannah Port to DC Chicago
        TransportLane(
            lane_id="LANE-SAV-ORD-RAIL",
            origin_node_id="PORT-US-SAV",
            destination_node_id="DC-US-ORD",
            mode=TransportMode.RAIL,
            transit_time_days=3.5,
            cost_per_unit_usd=2.80,
            carbon_kg_per_unit=1.2,
            distance_km=1550.0,
        ),
        # LATAM Supplier to Plant & Port
        TransportLane(
            lane_id="LANE-LATAM-PLANT-ROAD",
            origin_node_id="SUP-LATAM-02",
            destination_node_id="PLANT-MX-01",
            mode=TransportMode.ROAD,
            transit_time_days=5.0,
            cost_per_unit_usd=3.20,
            carbon_kg_per_unit=2.1,
            distance_km=2800.0,
        ),
        # US Supplier to Plant
        TransportLane(
            lane_id="LANE-US-PLANT-ROAD",
            origin_node_id="SUP-US-03",
            destination_node_id="PLANT-MX-01",
            mode=TransportMode.ROAD,
            transit_time_days=1.5,
            cost_per_unit_usd=1.80,
            carbon_kg_per_unit=0.9,
            distance_km=650.0,
        ),
        # Plant to US Distribution Center
        TransportLane(
            lane_id="LANE-PLANT-ORD-RAIL",
            origin_node_id="PLANT-MX-01",
            destination_node_id="DC-US-ORD",
            mode=TransportMode.RAIL,
            transit_time_days=4.0,
            cost_per_unit_usd=2.60,
            carbon_kg_per_unit=1.1,
            distance_km=2200.0,
        ),
        TransportLane(
            lane_id="LANE-PLANT-ORD-ROAD",
            origin_node_id="PLANT-MX-01",
            destination_node_id="DC-US-ORD",
            mode=TransportMode.ROAD,
            transit_time_days=2.5,
            cost_per_unit_usd=5.40,
            carbon_kg_per_unit=3.2,
            distance_km=2200.0,
        ),
        # Port LAX to DC Chicago
        TransportLane(
            lane_id="LANE-LAX-ORD-RAIL",
            origin_node_id="PORT-US-LAX",
            destination_node_id="DC-US-ORD",
            mode=TransportMode.RAIL,
            transit_time_days=4.5,
            cost_per_unit_usd=3.10,
            carbon_kg_per_unit=1.3,
            distance_km=3200.0,
        ),
        # Port LAX to West Coast Market
        TransportLane(
            lane_id="LANE-LAX-MKTWEST-ROAD",
            origin_node_id="PORT-US-LAX",
            destination_node_id="MKT-US-WEST",
            mode=TransportMode.ROAD,
            transit_time_days=0.5,
            cost_per_unit_usd=0.90,
            carbon_kg_per_unit=0.4,
            distance_km=45.0,
        ),
        # DC Chicago to Midwest Market
        TransportLane(
            lane_id="LANE-ORD-MKTMID-ROAD",
            origin_node_id="DC-US-ORD",
            destination_node_id="MKT-US-MIDWEST",
            mode=TransportMode.ROAD,
            transit_time_days=0.8,
            cost_per_unit_usd=1.10,
            carbon_kg_per_unit=0.5,
            distance_km=60.0,
        ),
        # Port Rotterdam to DC Frankfurt
        TransportLane(
            lane_id="LANE-RTM-FRA-RAIL",
            origin_node_id="PORT-NL-RTM",
            destination_node_id="DC-EU-FRA",
            mode=TransportMode.RAIL,
            transit_time_days=1.2,
            cost_per_unit_usd=1.70,
            carbon_kg_per_unit=0.6,
            distance_km=440.0,
        ),
        # DC Frankfurt to West Europe Market
        TransportLane(
            lane_id="LANE-FRA-MKTEU-ROAD",
            origin_node_id="DC-EU-FRA",
            destination_node_id="MKT-EU-WEST",
            mode=TransportMode.ROAD,
            transit_time_days=1.0,
            cost_per_unit_usd=1.90,
            carbon_kg_per_unit=0.8,
            distance_km=570.0,
        ),
    ]

    for l in lanes:
        twin.add_lane(l)

    # 3. ACTIVE SHIPMENTS
    shipments = [
        ActiveShipment(
            shipment_id="SHP-DEMO-001",
            order_id="ORD-10001",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="DC-US-ORD",
            current_node_id="PORT-US-LAX",
            active_lane_id="LANE-ASIA-LAX-OCEAN",
            item_category="Consumer Electronics",
            quantity=500,
            total_value_usd=125000.0,
            scheduled_days=21,
            predicted_delay_prob=0.35,
        ),
        ActiveShipment(
            shipment_id="SHP-DEMO-002",
            order_id="ORD-10002",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="MKT-US-WEST",
            current_node_id="PORT-US-LAX",
            active_lane_id="LANE-ASIA-LAX-OCEAN",
            item_category="Footwear",
            quantity=1200,
            total_value_usd=84000.0,
            scheduled_days=18,
            predicted_delay_prob=0.42,
        ),
        ActiveShipment(
            shipment_id="SHP-DEMO-003",
            order_id="ORD-10003",
            origin_node_id="PLANT-MX-01",
            destination_node_id="DC-US-ORD",
            current_node_id="PLANT-MX-01",
            active_lane_id="LANE-PLANT-ORD-RAIL",
            item_category="Apparel & Fitness",
            quantity=800,
            total_value_usd=62000.0,
            scheduled_days=5,
            predicted_delay_prob=0.15,
        ),
        ActiveShipment(
            shipment_id="SHP-DEMO-004",
            order_id="ORD-10004",
            origin_node_id="SUP-ASIA-01",
            destination_node_id="MKT-EU-WEST",
            current_node_id="PORT-NL-RTM",
            active_lane_id="LANE-ASIA-RTM-OCEAN",
            item_category="Consumer Electronics",
            quantity=400,
            total_value_usd=96000.0,
            scheduled_days=28,
            predicted_delay_prob=0.28,
        ),
    ]

    for s in shipments:
        twin.add_shipment(s)

    return twin
