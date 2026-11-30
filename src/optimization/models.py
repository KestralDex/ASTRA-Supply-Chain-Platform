"""
Canonical data models for ASTRA Prescriptive Recovery Optimization (Milestone 5).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class RecoveryActionType(str, Enum):
    ACCEPT_DELAY = "ACCEPT_DELAY"
    AIR_EXPEDITE = "AIR_EXPEDITE"
    EXPEDITED_ROAD = "EXPEDITED_ROAD"
    MARITIME_REROUTE = "MARITIME_REROUTE"
    RAIL_DETOUR = "RAIL_DETOUR"
    ALT_SUPPLIER = "ALT_SUPPLIER"
    INTER_DC_TRANSSHIP = "INTER_DC_TRANSSHIP"


class StrategyProfileName(str, Enum):
    BALANCED = "BALANCED"
    MAX_VELOCITY = "MAX_VELOCITY"
    COST_CONSERVATION = "COST_CONSERVATION"
    GREEN_DETOUR = "GREEN_DETOUR"


@dataclass(frozen=True)
class StrategyProfile:
    """Multi-objective weight profile for Pareto recovery generation."""

    name: StrategyProfileName
    label: str
    description: str
    w_cost: float
    w_delay: float
    w_carbon: float

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["name"] = self.name.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StrategyProfile:
        return cls(
            name=StrategyProfileName(data["name"]),
            label=str(data["label"]),
            description=str(data.get("description", "")),
            w_cost=float(data["w_cost"]),
            w_delay=float(data["w_delay"]),
            w_carbon=float(data["w_carbon"]),
        )


DEFAULT_STRATEGY_PROFILES: dict[StrategyProfileName, StrategyProfile] = {
    StrategyProfileName.BALANCED: StrategyProfile(
        name=StrategyProfileName.BALANCED,
        label="Balanced Resilience (Default)",
        description="Optimal balance: mitigates critical stockouts at moderate expedite cost.",
        w_cost=0.45,
        w_delay=0.40,
        w_carbon=0.15,
    ),
    StrategyProfileName.MAX_VELOCITY: StrategyProfile(
        name=StrategyProfileName.MAX_VELOCITY,
        label="Maximum Velocity (Emergency)",
        description="Aggressive air freight and dedicated road; eliminates stockouts at any cost.",
        w_cost=0.15,
        w_delay=0.75,
        w_carbon=0.10,
    ),
    StrategyProfileName.COST_CONSERVATION: StrategyProfile(
        name=StrategyProfileName.COST_CONSERVATION,
        label="Cost Conservation (Budget)",
        description="Reroutes via rail and secondary ports; avoids high air-cargo premiums.",
        w_cost=0.70,
        w_delay=0.20,
        w_carbon=0.10,
    ),
    StrategyProfileName.GREEN_DETOUR: StrategyProfile(
        name=StrategyProfileName.GREEN_DETOUR,
        label="Green Detour (Low-Carbon)",
        description="Emphasizes electric rail and maritime detours; minimizes CO2e emissions.",
        w_cost=0.35,
        w_delay=0.25,
        w_carbon=0.40,
    ),
}


@dataclass
class RecoveryOption:
    """Candidate recovery action for an impacted shipment."""

    option_id: str
    shipment_id: str
    order_id: str
    action_type: RecoveryActionType
    description: str
    route_nodes: list[str]
    lane_ids: list[str]
    expedite_cost_usd: float
    sla_penalty_usd: float
    total_cost_usd: float
    resulting_delay_days: float
    delay_mitigated_days: float
    carbon_kg: float
    delta_carbon_kg: float
    capacity_key: str
    capacity_limit_units: float
    quantity_units: int
    donor_node_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["action_type"] = self.action_type.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecoveryOption:
        copy_data = dict(data)
        copy_data["action_type"] = RecoveryActionType(data["action_type"])
        return cls(**copy_data)


@dataclass
class RecoveryPlan:
    """Solved recovery strategy for a specific objective weight profile."""

    plan_id: str
    profile: StrategyProfile
    solver_used: str
    solve_time_ms: float
    selected_actions: list[RecoveryOption]
    total_expedite_cost_usd: float
    total_sla_penalty_usd: float
    total_cost_usd: float
    baseline_delay_days: float
    residual_delay_days: float
    delay_mitigated_days: float
    baseline_carbon_kg: float
    total_carbon_kg: float
    delta_carbon_kg: float
    carbon_change_pct: float
    objective_score: float
    constraints_satisfied: bool
    constraint_notes: list[str] = field(default_factory=list)
    staged_status: str = "STAGED_FOR_APPROVAL"
    execution_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "profile": self.profile.to_dict(),
            "solver_used": self.solver_used,
            "solve_time_ms": self.solve_time_ms,
            "selected_actions": [a.to_dict() for a in self.selected_actions],
            "total_expedite_cost_usd": self.total_expedite_cost_usd,
            "total_sla_penalty_usd": self.total_sla_penalty_usd,
            "total_cost_usd": self.total_cost_usd,
            "baseline_delay_days": self.baseline_delay_days,
            "residual_delay_days": self.residual_delay_days,
            "delay_mitigated_days": self.delay_mitigated_days,
            "baseline_carbon_kg": self.baseline_carbon_kg,
            "total_carbon_kg": self.total_carbon_kg,
            "delta_carbon_kg": self.delta_carbon_kg,
            "carbon_change_pct": self.carbon_change_pct,
            "objective_score": self.objective_score,
            "constraints_satisfied": self.constraints_satisfied,
            "constraint_notes": list(self.constraint_notes),
            "staged_status": self.staged_status,
            "execution_performed": self.execution_performed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecoveryPlan:
        return cls(
            plan_id=str(data["plan_id"]),
            profile=StrategyProfile.from_dict(data["profile"]),
            solver_used=str(data["solver_used"]),
            solve_time_ms=float(data["solve_time_ms"]),
            selected_actions=[RecoveryOption.from_dict(a) for a in data["selected_actions"]],
            total_expedite_cost_usd=float(data["total_expedite_cost_usd"]),
            total_sla_penalty_usd=float(data["total_sla_penalty_usd"]),
            total_cost_usd=float(data["total_cost_usd"]),
            baseline_delay_days=float(data["baseline_delay_days"]),
            residual_delay_days=float(data["residual_delay_days"]),
            delay_mitigated_days=float(data["delay_mitigated_days"]),
            baseline_carbon_kg=float(data["baseline_carbon_kg"]),
            total_carbon_kg=float(data["total_carbon_kg"]),
            delta_carbon_kg=float(data["delta_carbon_kg"]),
            carbon_change_pct=float(data["carbon_change_pct"]),
            objective_score=float(data["objective_score"]),
            constraints_satisfied=bool(data["constraints_satisfied"]),
            constraint_notes=list(data.get("constraint_notes", [])),
            staged_status=str(data.get("staged_status", "STAGED_FOR_APPROVAL")),
            execution_performed=bool(data.get("execution_performed", False)),
        )


@dataclass
class OptimizationResult:
    """Complete prescriptive optimization output with Pareto frontier."""

    optimization_id: str
    simulation_id: str
    disruption_event_id: str
    disruption_title: str
    created_at_utc: str
    recommended_plan: RecoveryPlan
    pareto_frontier: list[RecoveryPlan]
    staged_status: str = "STAGED_FOR_APPROVAL"
    execution_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "optimization_id": self.optimization_id,
            "simulation_id": self.simulation_id,
            "disruption_event_id": self.disruption_event_id,
            "disruption_title": self.disruption_title,
            "created_at_utc": self.created_at_utc,
            "recommended_plan": self.recommended_plan.to_dict(),
            "pareto_frontier": [p.to_dict() for p in self.pareto_frontier],
            "staged_status": self.staged_status,
            "execution_performed": self.execution_performed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OptimizationResult:
        return cls(
            optimization_id=str(data["optimization_id"]),
            simulation_id=str(data["simulation_id"]),
            disruption_event_id=str(data["disruption_event_id"]),
            disruption_title=str(data["disruption_title"]),
            created_at_utc=str(data["created_at_utc"]),
            recommended_plan=RecoveryPlan.from_dict(data["recommended_plan"]),
            pareto_frontier=[RecoveryPlan.from_dict(p) for p in data["pareto_frontier"]],
            staged_status=str(data.get("staged_status", "STAGED_FOR_APPROVAL")),
            execution_performed=bool(data.get("execution_performed", False)),
        )
