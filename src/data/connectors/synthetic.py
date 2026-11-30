"""
ASTRA Synthetic Disruption Demonstration Connector.

Provides standardized, repeatable disruption feeds for testing and local demos.
All events are marked with DataSourceType.SYNTHETIC_DEMO.
"""

from __future__ import annotations

from src.context.disruption import (
    DisruptionCategory,
    DisruptionEvent,
    DisruptionSeverity,
)
from src.data.connectors.base import BaseDisruptionConnector
from src.network.models import DataSourceType, GeoCoordinate


class SyntheticDisruptionConnector(BaseDisruptionConnector):
    """Generates synthetic disruption events for testing and demonstration."""

    def __init__(self) -> None:
        super().__init__(name="SyntheticDemoDisruptionFeed")

    def fetch_disruptions(self) -> list[DisruptionEvent]:
        """Returns standard benchmark test disruptions."""
        return [
            DisruptionEvent(
                event_id="DISRUPT-DEMO-HURR-01",
                title="Tropical Cyclone Maya (Gulf/Caribbean Corridor)",
                category=DisruptionCategory.WEATHER,
                severity=DisruptionSeverity.CRITICAL,
                center_coordinates=GeoCoordinate(lat=24.5, lon=-85.5),
                radius_km=350.0,
                estimated_duration_hours=72.0,
                description="Category 3 tropical system impacting Gulf of Mexico maritime lanes and Yucatan shipping corridors.",
                data_source=DataSourceType.SYNTHETIC_DEMO,
            ),
            DisruptionEvent(
                event_id="DISRUPT-DEMO-STRIKE-02",
                title="Port of Los Angeles APM Terminal Work Stoppage",
                category=DisruptionCategory.LABOR_STRIKE,
                severity=DisruptionSeverity.HIGH,
                center_coordinates=GeoCoordinate(lat=33.7432, lon=-118.2673),
                radius_km=45.0,
                estimated_duration_hours=48.0,
                description="72-hour crane operators union wildcat strike causing berth and gate operations halt.",
                affected_node_ids=["PORT-US-LAX"],
                data_source=DataSourceType.SYNTHETIC_DEMO,
            ),
        ]
