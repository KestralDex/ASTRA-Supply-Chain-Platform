"""AURALIS: Transparent hazard-to-network exposure ranking service.

Orchestrates existing deterministic/ML modules without training on synthetic
disruptions and without fabricating disruption-prediction accuracy:
1. HALO (WeatherHazardAdapter.geofence_nodes_detailed) for directly affected nodes.
2. LATTICE (SupplyChainTwin.get_downstream_impact) for downstream reach.
3. CascadingEngine for propagation delay, DOI, SLA, and expected loss.
4. WINK probabilities for shipments ONLY where inputs match WINK's features;
   otherwise preserves the shipment's baseline value and labels provenance.
5. HELM (RecoveryOptimizer) for constrained recovery options.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from src.context.disruption import (
    DisruptionCategory,
    DisruptionEvent,
    DisruptionSeverity,
)
from src.context.weather_feed import GeofenceMatch, HazardAlert, WeatherHazardAdapter
from src.network.loader import resolve_twin_graph
from src.network.models import GeoCoordinate
from src.optimization.models import StrategyProfileName
from src.optimization.recovery import RecoveryOptimizer
from src.risk.train import ALL_FEATURES as V1_FEATURES
from src.risk.wink import load_wink_runtime, predict_wink
from src.simulation.cascade import CascadingEngine
from src.utils.logger import get_logger

logger = get_logger(__name__)


def score_hazard_exposure(
    *,
    graph_id: str = "demo_12",
    hazard_id: str | None = None,
    fallback_node_id: str | None = None,
    preferred_profile: str = "BALANCED",
    shipment_wink_inputs: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Rank exposed nodes, lanes, and shipments for a hazard fixture or node shock."""
    twin, graph_label = resolve_twin_graph(graph_id)
    adapter = WeatherHazardAdapter()
    alerts = adapter.alerts

    selected_alert: HazardAlert | None = None
    geofence_matches: list[GeofenceMatch] = []
    rule_path: list[str] = []

    if hazard_id:
        selected_alert = next((a for a in alerts if a.alert_id == hazard_id), None)
    elif alerts:
        # Pick the first alert that intersects this graph; else first alert
        for a in alerts:
            if adapter.geofence_nodes_detailed(a, twin):
                selected_alert = a
                break
        if selected_alert is None:
            selected_alert = alerts[0]

    if selected_alert is not None:
        geofence_matches = adapter.geofence_nodes_detailed(selected_alert, twin)
        direct_nodes = [twin.get_node(m.node_id) for m in geofence_matches]
        direct_nodes = [n for n in direct_nodes if n is not None]
        event = adapter.create_disruption_event(selected_alert, direct_nodes)
        rule_path.append(
            f"HALO geofenced {len(geofence_matches)} node(s) from {selected_alert.alert_id} ({selected_alert.geometry_type})"
        )
    else:
        direct_nodes = []
        event = None

    # Fallback if hazard did not intersect any node in selected graph and fallback_node_id provided
    if (event is None or not event.affected_node_ids) and fallback_node_id:
        fb_node = twin.get_node(fallback_node_id)
        if fb_node is not None:
            event = DisruptionEvent(
                event_id=f"AURALIS-NODE-{fallback_node_id}",
                title=f"Direct Node Exposure Assessment ({fb_node.name})",
                category=DisruptionCategory.PORT_CONGESTION,
                severity=DisruptionSeverity.HIGH,
                center_coordinates=fb_node.coordinates,
                radius_km=60.0,
                estimated_duration_hours=float(selected_alert.delay_hours if selected_alert else 72.0),
                affected_node_ids=[fb_node.node_id],
                description="Explicit fallback node seed when hazard polygon/radius did not intersect graph.",
            )
            rule_path.append(f"Explicit fallback seed at {fb_node.node_id}")

    if event is None:
        raise ValueError("No hazard alerts available and no valid fallback_node_id provided.")

    # Step 2: LATTICE downstream reach
    reach_by_origin: dict[str, list[str]] = {}
    all_downstream: set[str] = set()
    for nid in event.affected_node_ids:
        downstream = sorted(twin.get_downstream_impact(nid))
        reach_by_origin[nid] = downstream
        all_downstream.update(downstream)
    rule_path.append(f"LATTICE computed downstream reach across {len(all_downstream)} node(s)")

    # Step 4 (pre-cascade or post-cascade): Apply WINK only where inputs match WINK features
    wink_rt = load_wink_runtime()
    wink_inputs_map = shipment_wink_inputs or {}
    shipment_prob_provenance: dict[str, dict[str, Any]] = {}

    for shp in twin.get_all_shipments():
        override = wink_inputs_map.get(shp.shipment_id)
        if (
            wink_rt is not None
            and override is not None
            and all(feat in override for feat in V1_FEATURES)
        ):
            w_out = predict_wink(wink_rt, override)
            shp.predicted_delay_prob = float(w_out["late_delivery_probability"])
            shipment_prob_provenance[shp.shipment_id] = {
                "source": "WINK_ORDER_TIME_RISK",
                "model_version": w_out["model_version"],
                "probability": shp.predicted_delay_prob,
            }
        else:
            shipment_prob_provenance[shp.shipment_id] = {
                "source": "SYNTHETIC_TWIN_SHIPMENT_BASELINE",
                "reason": "Shipment record does not carry WINK's 9 order-time categorical/price/discount features; kept existing baseline.",
                "probability": float(shp.predicted_delay_prob),
            }
    rule_path.append("WINK evaluated shipments only where full feature contract matched; preserved baseline elsewhere")

    # Step 3: CascadingEngine
    engine = CascadingEngine()
    cascade_res = engine.simulate(twin, event)
    rule_path.append(
        f"CascadingEngine simulated {cascade_res.total_impacted_nodes} impacted node(s) and {cascade_res.total_impacted_shipments} shipment(s)"
    )

    # Step 5: HELM RecoveryOptimizer
    try:
        prof_enum = StrategyProfileName(preferred_profile)
    except ValueError:
        prof_enum = StrategyProfileName.BALANCED
    optimizer = RecoveryOptimizer()
    opt_res = optimizer.optimize(twin, cascade_res, preferred_profile=prof_enum)
    rule_path.append(
        f"HELM ({opt_res.recommended_plan.solver_used}) produced {len(opt_res.pareto_frontier)} Pareto plan(s)"
    )

    # Rank exposed nodes, lanes, and shipments transparently
    stockout_by_node = {s.node_id: s for s in cascade_res.stockout_facilities}
    direct_set = set(event.affected_node_ids)
    ranked_nodes: list[dict[str, Any]] = []
    for imp_node in cascade_res.impacted_nodes:
        so = stockout_by_node.get(imp_node.node_id)
        shortage_cost = float(so.estimated_shortage_cost_usd) if so else 0.0
        exposure_score = round(
            (50.0 if imp_node.node_id in direct_set else 20.0 / max(1, imp_node.level))
            + imp_node.accumulated_delay_days * 8.0
            + (shortage_cost / 10000.0),
            2,
        )
        ranked_nodes.append({
            "node_id": imp_node.node_id,
            "node_name": imp_node.node_name,
            "node_type": imp_node.node_type,
            "tier_level": imp_node.level,
            "directly_geofenced": imp_node.node_id in direct_set,
            "accumulated_delay_days": imp_node.accumulated_delay_days,
            "doi_days": so.doi_days if so else (imp_node.inventory_analysis.doi_days if imp_node.inventory_analysis else None),
            "shortage_cost_usd": shortage_cost,
            "exposure_score": exposure_score,
            "propagation_path": imp_node.propagation_path,
        })
    ranked_nodes.sort(key=lambda r: -r["exposure_score"])

    impacted_node_ids = {n.node_id for n in cascade_res.impacted_nodes}
    ranked_lanes: list[dict[str, Any]] = []
    for lane in twin.get_all_lanes():
        orig_hit = lane.origin_node_id in impacted_node_ids
        dest_hit = lane.destination_node_id in impacted_node_ids
        if not (orig_hit or dest_hit):
            continue
        lane_score = round(
            (2.0 if orig_hit and dest_hit else 1.0) * lane.transit_time_days * lane.congestion_factor,
            2,
        )
        ranked_lanes.append({
            "lane_id": lane.lane_id,
            "origin_node_id": lane.origin_node_id,
            "destination_node_id": lane.destination_node_id,
            "mode": lane.mode.value,
            "transit_time_days": lane.transit_time_days,
            "congestion_factor": lane.congestion_factor,
            "exposure_score": lane_score,
        })
    ranked_lanes.sort(key=lambda r: -r["exposure_score"])

    ranked_shipments: list[dict[str, Any]] = []
    for shp in cascade_res.impacted_shipments:
        prov = shipment_prob_provenance.get(shp.shipment_id, {})
        expected_loss = round(shp.delay_exposure_usd * shp.predicted_delay_prob, 2)
        ranked_shipments.append({
            "shipment_id": shp.shipment_id,
            "order_id": shp.order_id,
            "item_category": shp.item_category,
            "accumulated_delay_days": shp.accumulated_delay_days,
            "delay_exposure_usd": shp.delay_exposure_usd,
            "predicted_delay_prob": shp.predicted_delay_prob,
            "probability_provenance": prov,
            "expected_loss_usd": expected_loss,
        })
    ranked_shipments.sort(key=lambda r: -r["expected_loss_usd"])

    return {
        "service_name": "ASTRA_AURALIS_EXPOSURE_RANKING",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_label": "SYNTHETIC_DEMO",
        "graph_used": graph_label,
        "graph_id": "enterprise_21" if "21-node" in graph_label else "demo_12",
        "accuracy_reported": False,
        "inputs_used": {
            "hazard_id": selected_alert.alert_id if selected_alert else None,
            "hazard_headline": selected_alert.headline if selected_alert else event.title,
            "geofence_matches": [asdict(m) for m in geofence_matches],
            "downstream_reach_by_origin": reach_by_origin,
            "preferred_profile": prof_enum.value,
        },
        "rule_path": rule_path,
        "assumptions": [
            "No historical real-world disruption dataset exists in this environment; no disruption-prediction accuracy is claimed.",
            f"Topology sourced from {graph_label} fixture (SYNTHETIC_DEMO).",
            "CascadingEngine applies deterministic BFS propagation with congestion multipliers and 60-day DOI horizon.",
            "Recovery plans enforce execution_performed=False and require human approval.",
        ],
        "ranked_nodes": ranked_nodes,
        "ranked_lanes": ranked_lanes,
        "ranked_shipments": ranked_shipments,
        "financial_exposure": cascade_res.financial_exposure.to_dict(),
        "helm_recovery": opt_res.to_dict(),
        "execution_performed": False,
    }
