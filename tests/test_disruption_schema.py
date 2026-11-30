"""
Tests for Disruption Event Schema, Haversine Spatial Matching, and Connectors.
"""

import pytest

from src.context.disruption import (
    DisruptionCategory,
    DisruptionEvent,
    DisruptionSeverity,
    haversine_distance_km,
)
from src.data.connectors.synthetic import SyntheticDisruptionConnector
from src.network.models import DataSourceType, GeoCoordinate


def test_haversine_distance_calculation():
    # Distance between Los Angeles (34.05, -118.24) and San Francisco (37.77, -122.41) is ~559 km
    la = GeoCoordinate(lat=34.0522, lon=-118.2437)
    sf = GeoCoordinate(lat=37.7749, lon=-122.4194)
    dist = haversine_distance_km(la, sf)
    assert 550.0 < dist < 570.0


def test_disruption_contains_coordinate():
    # Disruption centered at Port of LA with 50km radius
    event = DisruptionEvent(
        event_id="D-01",
        title="LA Port Strike",
        category=DisruptionCategory.LABOR_STRIKE,
        severity=DisruptionSeverity.HIGH,
        center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
        radius_km=50.0,
        estimated_duration_hours=48.0,
    )

    # Point 10km away is contained
    close_point = GeoCoordinate(lat=33.78, lon=-118.20)
    assert event.contains_coordinate(close_point) is True

    # Point in Chicago (~2800km away) is NOT contained
    chicago = GeoCoordinate(lat=41.8781, lon=-87.6298)
    assert event.contains_coordinate(chicago) is False


def test_synthetic_disruption_connector():
    connector = SyntheticDisruptionConnector()
    events = connector.fetch_disruptions()

    assert len(events) >= 2
    for event in events:
        assert isinstance(event, DisruptionEvent)
        assert event.data_source == DataSourceType.SYNTHETIC_DEMO
        assert event.radius_km > 0
        assert event.severity in {DisruptionSeverity.HIGH, DisruptionSeverity.CRITICAL}


def test_disruption_serialization_roundtrip():
    event = DisruptionEvent(
        event_id="D-02",
        title="Cyclone Alpha",
        category=DisruptionCategory.WEATHER,
        severity=DisruptionSeverity.CRITICAL,
        center_coordinates=GeoCoordinate(lat=20.0, lon=-80.0),
        radius_km=300.0,
        estimated_duration_hours=96.0,
    )
    serialized = event.to_dict()
    assert serialized["category"] == "WEATHER"
    assert serialized["severity"] == "CRITICAL"

    restored = DisruptionEvent.from_dict(serialized)
    assert restored.event_id == "D-02"
    assert restored.center_coordinates.lat == 20.0
