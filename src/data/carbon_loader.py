"""
GLEC Framework v3.0 & ISO 14083 Carbon Emissions Factor Loader for ASTRA.

Provides standardized emissions intensity factors (g CO2e / tonne-km and kg CO2e / unit)
across transport modes (Ocean, Rail, Road, Air, Inland Waterway) to power
Milestone 5 Prescriptive Recovery Optimization and ESG carbon constraint evaluation.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from src.network.models import TransportMode
from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_GLEC_CSV = Path(__file__).resolve().parents[2] / "data" / "raw" / "emissions_factors_glec.csv"


@dataclass(frozen=True)
class EmissionsFactor:
    transport_mode: str
    sub_mode: str
    fuel_or_propulsion: str
    co2e_g_per_tonne_km: float
    co2e_kg_per_unit_1000km: float
    source: str
    standard: str


class CarbonEmissionsRegistry:
    """Registry of standardized GLEC emissions factors with mode lookups and distance calculations."""

    _instance: ClassVar[CarbonEmissionsRegistry | None] = None

    def __init__(self, csv_path: Path | None = None) -> None:
        self.csv_path = csv_path or DEFAULT_GLEC_CSV
        self.factors: dict[str, list[EmissionsFactor]] = {}
        self._load()

    @classmethod
    def get_instance(cls, csv_path: Path | None = None) -> CarbonEmissionsRegistry:
        if cls._instance is None:
            cls._instance = cls(csv_path)
        return cls._instance

    def _load(self) -> None:
        if not self.csv_path.is_file():
            logger.warning(
                "GLEC CSV not found at %s. Using default baseline factors.",
                self.csv_path,
            )
            self._load_fallback_defaults()
            return

        try:
            with open(self.csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    factor = EmissionsFactor(
                        transport_mode=row["transport_mode"].strip().upper(),
                        sub_mode=row["sub_mode"].strip(),
                        fuel_or_propulsion=row["fuel_or_propulsion"].strip(),
                        co2e_g_per_tonne_km=float(row["co2e_g_per_tonne_km"]),
                        co2e_kg_per_unit_1000km=float(row["co2e_kg_per_unit_1000km"]),
                        source=row.get("source", "GLEC Framework v3.0"),
                        standard=row.get("standard", "ISO 14083"),
                    )
                    mode_key = factor.transport_mode
                    if mode_key not in self.factors:
                        self.factors[mode_key] = []
                    self.factors[mode_key].append(factor)
            logger.info("Loaded GLEC carbon emissions factors from %s", self.csv_path)
        except Exception as exc:
            logger.error("Failed to load GLEC CSV (%s). Using fallback defaults.", exc)
            self._load_fallback_defaults()

    def _load_fallback_defaults(self) -> None:
        defaults = [
            EmissionsFactor("OCEAN", "Container Vessel", "VLSFO", 12.5, 0.0625, "GLEC v3.0", "ISO 14083"),
            EmissionsFactor("RAIL", "Diesel/Electric", "Hybrid", 22.0, 0.1100, "GLEC v3.0", "ISO 14083"),
            EmissionsFactor("ROAD", "Articulated Truck", "Diesel", 82.0, 0.4100, "GLEC v3.0", "ISO 14083"),
            EmissionsFactor("AIR", "Freighter Cargo", "Jet A-1", 560.0, 2.8000, "IATA/GLEC", "ISO 14083"),
        ]
        self.factors = {}
        for d in defaults:
            self.factors.setdefault(d.transport_mode, []).append(d)

    def get_factor(
        self,
        mode: TransportMode | str,
        sub_mode: str | None = None,
    ) -> EmissionsFactor:
        """Return matching EmissionsFactor from GLEC registry or raise ValueError (never guess)."""
        mode_str = mode.value.upper() if isinstance(mode, TransportMode) else str(mode).strip().upper()
        matching = self.factors.get(mode_str, [])
        if not matching:
            available = sorted(self.factors.keys())
            raise ValueError(
                f"Missing emissions factor for mode '{mode_str}'. Available modes: {available}. "
                "Refusing to guess a default factor."
            )
        if sub_mode:
            needle = sub_mode.strip().lower()
            for f in matching:
                if needle in f.sub_mode.lower():
                    return f
            raise ValueError(
                f"Missing emissions factor for mode '{mode_str}' and sub_mode '{sub_mode}'."
            )
        return matching[0]

    def get_emission_intensity(self, mode: TransportMode | str) -> float:
        """Return baseline co2e_kg_per_unit_1000km for the given transport mode."""
        return self.get_factor(mode).co2e_kg_per_unit_1000km

    def calculate_lane_carbon(
        self,
        mode: TransportMode | str,
        distance_km: float,
        quantity_units: float = 1.0,
    ) -> float:
        """
        Calculate total kg CO2e for moving a quantity of units across a distance in km.
        Formula: (distance_km / 1000.0) * co2e_kg_per_unit_1000km * quantity_units
        """
        if distance_km < 0:
            raise ValueError(f"distance_km must be >= 0, got {distance_km}")
        if quantity_units < 0:
            raise ValueError(f"quantity_units must be >= 0, got {quantity_units}")
        intensity = self.get_emission_intensity(mode)
        return round((distance_km / 1000.0) * intensity * quantity_units, 4)

    def calculate_lane_carbon_detailed(
        self,
        mode: TransportMode | str,
        distance_km: float,
        *,
        quantity_units: float = 1.0,
        weight_tonnes: float | None = None,
        sub_mode: str | None = None,
    ) -> dict[str, object]:
        """Return full VERDANT emissions calculation with factor, weight, distance, and unit."""
        if distance_km < 0:
            raise ValueError(f"distance_km must be >= 0, got {distance_km}")
        if quantity_units < 0:
            raise ValueError(f"quantity_units must be >= 0, got {quantity_units}")
        if weight_tonnes is not None and weight_tonnes < 0:
            raise ValueError(f"weight_tonnes must be >= 0, got {weight_tonnes}")

        factor = self.get_factor(mode, sub_mode=sub_mode)
        if weight_tonnes is not None:
            # g CO2e / (tonne * km) * tonnes * km / 1000 = kg CO2e
            result_kg = (factor.co2e_g_per_tonne_km * weight_tonnes * distance_km) / 1000.0
            basis = "tonne_km"
        else:
            result_kg = (distance_km / 1000.0) * factor.co2e_kg_per_unit_1000km * quantity_units
            basis = "per_unit_1000km"

        return {
            "transport_mode": factor.transport_mode,
            "sub_mode": factor.sub_mode,
            "fuel_or_propulsion": factor.fuel_or_propulsion,
            "co2e_g_per_tonne_km": factor.co2e_g_per_tonne_km,
            "co2e_kg_per_unit_1000km": factor.co2e_kg_per_unit_1000km,
            "distance_km": float(distance_km),
            "quantity_units": float(quantity_units),
            "weight_tonnes": float(weight_tonnes) if weight_tonnes is not None else None,
            "calculation_basis": basis,
            "result_kg_co2e": round(result_kg, 4),
            "unit": "kg CO2e",
            "source": factor.source,
            "standard": factor.standard,
        }
