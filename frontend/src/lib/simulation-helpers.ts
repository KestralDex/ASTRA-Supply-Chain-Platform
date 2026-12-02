import { CascadeSimulationResponse, NetworkTwinResponse } from "@/lib/api";
import { NodeHealthState } from "@/components/astra/AstraPrimitives";

export interface ScenarioPreset {
  id: string;
  label: string;
  backendCategory:
    | "PORT_CONGESTION"
    | "WEATHER"
    | "LABOR_STRIKE"
    | "CANAL_BOTTLENECK"
    | "GEOPOLITICAL";
  defaultNodeId: string;
  defaultHours: number;
  defaultRadiusKm: number;
  defaultSeverity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  defaultCapacityLossPct: number;
  description: string;
}

export const SCENARIO_PRESETS: ScenarioPreset[] = [
  {
    id: "PORT_CLOSURE",
    label: "Port Closure",
    backendCategory: "PORT_CONGESTION",
    defaultNodeId: "PORT-US-LAX",
    defaultHours: 96,
    defaultRadiusKm: 45,
    defaultSeverity: "CRITICAL",
    defaultCapacityLossPct: 80,
    description: "Terminal berth lockout & drayage backlog at primary maritime gateway.",
  },
  {
    id: "CYCLONE",
    label: "Cyclone / Hurricane",
    backendCategory: "WEATHER",
    defaultNodeId: "PORT-US-LAX",
    defaultHours: 120,
    defaultRadiusKm: 180,
    defaultSeverity: "CRITICAL",
    defaultCapacityLossPct: 90,
    description: "Coastal storm surge & gale warnings across Pacific coastal corridors.",
  },
  {
    id: "FLOODING",
    label: "Inland Flooding",
    backendCategory: "WEATHER",
    defaultNodeId: "DC-US-CHI",
    defaultHours: 72,
    defaultRadiusKm: 110,
    defaultSeverity: "HIGH",
    defaultCapacityLossPct: 65,
    description: "Rail & highway inundation disrupting Midwest intermodal distribution.",
  },
  {
    id: "WILDFIRE",
    label: "Wildfire Corridor",
    backendCategory: "WEATHER",
    defaultNodeId: "MKT-US-WEST",
    defaultHours: 84,
    defaultRadiusKm: 140,
    defaultSeverity: "HIGH",
    defaultCapacityLossPct: 70,
    description: "Regional wildfire smoke & highway closures impacting West Coast fulfillment.",
  },
  {
    id: "SUPPLIER_FAILURE",
    label: "Supplier Failure",
    backendCategory: "LABOR_STRIKE",
    defaultNodeId: "SUP-TW-TSMC",
    defaultHours: 144,
    defaultRadiusKm: 50,
    defaultSeverity: "CRITICAL",
    defaultCapacityLossPct: 85,
    description: "Upstream Tier-2 semiconductor fab outage propagating downstream.",
  },
  {
    id: "TRANSPORT_DELAY",
    label: "Transport Delay",
    backendCategory: "CANAL_BOTTLENECK",
    defaultNodeId: "PORT-SG-SIN",
    defaultHours: 108,
    defaultRadiusKm: 90,
    defaultSeverity: "HIGH",
    defaultCapacityLossPct: 55,
    description: "Maritime choke point transit delay & vessel queue buildup.",
  },
  {
    id: "GEOPOLITICAL",
    label: "Geopolitical Disruption",
    backendCategory: "GEOPOLITICAL",
    defaultNodeId: "PORT-CN-SHA",
    defaultHours: 168,
    defaultRadiusKm: 120,
    defaultSeverity: "CRITICAL",
    defaultCapacityLossPct: 75,
    description: "Export customs hold & corridor rerouting requirement.",
  },
  {
    id: "INFRASTRUCTURE",
    label: "Infrastructure Failure",
    backendCategory: "PORT_CONGESTION",
    defaultNodeId: "PORT-NL-RTM",
    defaultHours: 64,
    defaultRadiusKm: 40,
    defaultSeverity: "MEDIUM",
    defaultCapacityLossPct: 50,
    description: "Automated crane & power grid outage at European hub.",
  },
];

export interface DerivedSimulationSummary {
  nodeStates: Record<string, NodeHealthState>;
  impactedLaneIds: Set<string>;
  recoveryLaneIds: Set<string>;
  minDoiDays: number | null;
  affectedSuppliersCount: number;
  networkCapacityLossPct: number;
  estimatedRecoveryHours: number;
  maxAddedDelayDays: number;
}

export function deriveSimulationState(
  twin: NetworkTwinResponse | null,
  simResult: CascadeSimulationResponse | null,
  selectedNodeId: string,
  affectedCapacityPct: number,
  inventoryBufferPct: number,
  recoveryPreview: boolean
): DerivedSimulationSummary {
  const nodeStates: Record<string, NodeHealthState> = {};
  const impactedLaneIds = new Set<string>();
  const recoveryLaneIds = new Set<string>();

  if (!twin) {
    return {
      nodeStates,
      impactedLaneIds,
      recoveryLaneIds,
      minDoiDays: null,
      affectedSuppliersCount: 0,
      networkCapacityLossPct: 0,
      estimatedRecoveryHours: 0,
      maxAddedDelayDays: 0,
    };
  }

  twin.nodes.forEach((n) => {
    nodeStates[n.node_id] = "HEALTHY";
  });

  if (!simResult) {
    if (selectedNodeId && nodeStates[selectedNodeId]) {
      nodeStates[selectedNodeId] = "AT_RISK";
    }
    return {
      nodeStates,
      impactedLaneIds,
      recoveryLaneIds,
      minDoiDays: null,
      affectedSuppliersCount: 0,
      networkCapacityLossPct: 0,
      estimatedRecoveryHours: 0,
      maxAddedDelayDays: 0,
    };
  }

  const geofencedSet = new Set(simResult.geofenced_node_ids || []);
  const stockoutMap = new Map(
    simResult.cascade_result.stockout_facilities.map((s) => [s.node_id, s])
  );

  let affectedSuppliersCount = 0;
  let maxAddedDelayDays = 0;
  let minDoiDays: number | null = null;
  let impactedCapacity = 0;
  const totalNetworkCapacity = twin.nodes.reduce(
    (acc, n) => acc + Math.max(0, n.capacity_per_day),
    0
  );

  simResult.cascade_result.impacted_nodes.forEach((imp) => {
    maxAddedDelayDays = Math.max(maxAddedDelayDays, imp.accumulated_delay_days);
    if (imp.node_type === "SUPPLIER" || imp.node_type === "MANUFACTURING_PLANT") {
      affectedSuppliersCount += 1;
    }

    const twinNode = twin.nodes.find((n) => n.node_id === imp.node_id);
    if (twinNode) {
      impactedCapacity += twinNode.capacity_per_day * (affectedCapacityPct / 100);
    }

    const isOrigin = imp.node_id === selectedNodeId || geofencedSet.has(imp.node_id);
    const stockout = stockoutMap.get(imp.node_id);

    if (recoveryPreview) {
      if (isOrigin) {
        nodeStates[imp.node_id] = "RECOVERING";
      } else {
        nodeStates[imp.node_id] = "RECOVERED";
      }
    } else if (isOrigin || (stockout && stockout.shortage_quantity_units > 0)) {
      nodeStates[imp.node_id] = imp.level === 0 ? "CRITICAL" : "DISRUPTED";
    } else {
      nodeStates[imp.node_id] = "AT_RISK";
    }
  });

  // Compute minimum DOI adjusted for analyst inventory buffer assumption
  const bufferMultiplier = 1 + inventoryBufferPct / 100;
  simResult.cascade_result.stockout_facilities.forEach((f) => {
    if (f.doi_days != null) {
      const adjustedDoi = Number((f.doi_days * bufferMultiplier).toFixed(1));
      minDoiDays = minDoiDays == null ? adjustedDoi : Math.min(minDoiDays, adjustedDoi);
    }
  });

  // Mark impacted lanes
  const impactedNodeSet = new Set(
    simResult.cascade_result.impacted_nodes.map((n) => n.node_id)
  );
  twin.lanes.forEach((l) => {
    if (impactedNodeSet.has(l.origin_node_id) && impactedNodeSet.has(l.destination_node_id)) {
      impactedLaneIds.add(l.lane_id);
    }
  });

  // Mark recovery reroute lanes from recommended plan
  if (recoveryPreview) {
    simResult.optimization_result.recommended_plan.selected_actions.forEach((act) => {
      for (let i = 0; i < act.route_nodes.length - 1; i++) {
        const u = act.route_nodes[i];
        const v = act.route_nodes[i + 1];
        const matchingLane = twin.lanes.find(
          (l) => l.origin_node_id === u && l.destination_node_id === v
        );
        if (matchingLane) {
          recoveryLaneIds.add(matchingLane.lane_id);
        }
      }
    });
  }

  const networkCapacityLossPct =
    totalNetworkCapacity > 0
      ? Number(Math.min(100, (impactedCapacity / totalNetworkCapacity) * 100).toFixed(1))
      : 0;

  const mitigatedDays =
    simResult.optimization_result.recommended_plan.delay_mitigated_days || 0;
  const residualDays =
    simResult.optimization_result.recommended_plan.residual_delay_days ||
    maxAddedDelayDays;
  const estimatedRecoveryHours = Math.max(
    12,
    Math.round(Math.max(residualDays, maxAddedDelayDays - mitigatedDays * 0.5) * 24)
  );

  return {
    nodeStates,
    impactedLaneIds,
    recoveryLaneIds,
    minDoiDays,
    affectedSuppliersCount,
    networkCapacityLossPct,
    estimatedRecoveryHours,
    maxAddedDelayDays,
  };
}
