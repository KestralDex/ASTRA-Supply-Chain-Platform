"""
Freight Spot Rate & Multi-Modal Tariff Benchmark Loader.

Provides dynamic transportation cost, lead-time, carbon, and capacity benchmarks
across global freight corridors for the Milestone 5 MILP optimizer.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from src.network.models import TransportMode
from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_FREIGHT_RATES_CSV = (
    Path(__file__).resolve().parents[2] / "data" / "raw" / "freight_rate_benchmarks.csv"
)


@dataclass(frozen=True)
class FreightTariff:
    origin_region: str
    destination_region: str
    transport_mode: str
    standard_cost_per_unit_usd: float
    expedited_cost_per_unit_usd: float
    standard_transit_days: float
    expedited_transit_days: float
    co2e_kg_per_unit: float
    daily_capacity_units: float
    market_index: str
    effective_quarter: str


class FreightRateRegistry:
    """Registry of corridor-specific freight tariffs with mode lookups."""

    _instance: ClassVar[FreightRateRegistry | None] = None

    def __init__(self, csv_path: Path | None = None) -> None:
        self.csv_path = csv_path or DEFAULT_FREIGHT_RATES_CSV
        self.tariffs: dict[tuple[str, str, str], FreightTariff] = {}
        self.mode_defaults: dict[str, FreightTariff] = {}
        self._load()

    @classmethod
    def get_instance(cls, csv_path: Path | None = None) -> FreightRateRegistry:
        if cls._instance is None:
            cls._instance = cls(csv_path)
        return cls._instance

    def _load(self) -> None:
        if not self.csv_path.is_file():
            logger.warning("Freight rates CSV not found at %s. Using default tariffs.", self.csv_path)
            self._load_fallback_defaults()
            return

        try:
            with open(self.csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    tariff = FreightTariff(
                        origin_region=row["origin_region"].strip().upper(),
                        destination_region=row["destination_region"].strip().upper(),
                        transport_mode=row["transport_mode"].strip().upper(),
                        standard_cost_per_unit_usd=float(row["standard_cost_per_unit_usd"]),
                        expedited_cost_per_unit_usd=float(row["expedited_cost_per_unit_usd"]),
                        standard_transit_days=float(row["standard_transit_days"]),
                        expedited_transit_days=float(row["expedited_transit_days"]),
                        co2e_kg_per_unit=float(row["co2e_kg_per_unit"]),
                        daily_capacity_units=float(row["daily_capacity_units"]),
                        market_index=row.get("market_index", "Spot Index"),
                        effective_quarter=row.get("effective_quarter", "Current"),
                    )
                    key = (tariff.origin_region, tariff.destination_region, tariff.transport_mode)
                    self.tariffs[key] = tariff
                    self.mode_defaults[tariff.transport_mode] = tariff

            logger.info("Loaded %d freight tariffs from %s", len(self.tariffs), self.csv_path)
        except Exception as exc:
            logger.error("Failed to load freight rates CSV (%s). Using fallback defaults.", exc)
            self._load_fallback_defaults()

    def _load_fallback_defaults(self) -> None:
        defaults = [
            FreightTariff("DEFAULT", "DEFAULT", "AIR", 18.5, 26.0, 2.5, 1.5, 14.2, 3000.0, "Air Spot", "Default"),
            FreightTariff("DEFAULT", "DEFAULT", "RAIL", 3.1, 5.2, 4.0, 2.5, 0.41, 12000.0, "Rail Spot", "Default"),
            FreightTariff("DEFAULT", "DEFAULT", "ROAD", 4.5, 7.2, 2.0, 1.0, 0.42, 9000.0, "Road Spot", "Default"),
            FreightTariff("DEFAULT", "DEFAULT", "OCEAN", 4.5, 8.0, 16.0, 10.0, 0.85, 30000.0, "Ocean Spot", "Default"),
        ]
        for d in defaults:
            self.mode_defaults[d.transport_mode] = d

    def lookup_tariff(
        self,
        mode: TransportMode | str,
        origin_region: str = "DEFAULT",
        destination_region: str = "DEFAULT",
    ) -> FreightTariff:
        """Find matching tariff for corridor and mode, or fall back to general mode benchmark."""
        mode_str = mode.value.upper() if isinstance(mode, TransportMode) else str(mode).upper()
        key = (origin_region.upper(), destination_region.upper(), mode_str)
        if key in self.tariffs:
            return self.tariffs[key]
        if mode_str in self.mode_defaults:
            return self.mode_defaults[mode_str]
        return FreightTariff(
            origin_region=origin_region,
            destination_region=destination_region,
            transport_mode=mode_str,
            standard_cost_per_unit_usd=5.0,
            expedited_cost_per_unit_usd=8.5,
            standard_transit_days=5.0,
            expedited_transit_days=2.5,
            co2e_kg_per_unit=1.0,
            daily_capacity_units=5000.0,
            market_index="Generic Baseline",
            effective_quarter="Default",
        )
