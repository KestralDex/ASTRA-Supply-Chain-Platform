# ASTRA — API Integration Plan & Event-Driven Interface Specification

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Senior Backend Engineer, System Architect & Integration Specialist  
**Date:** November 2026  
**Status:** Target Interface Blueprint & Event Gateway Architecture Specification  
**Notice:** This document defines the *target OpenAPI 3.1 specification* for Milestone 6+. FastAPI endpoints described herein are architectural designs, not currently implemented in the running repository. Sample payloads contain illustrative schema values and must not be mistaken for empirical model outputs. Zero autonomous dispatch is enforced.  

---

## 1. Executive Summary & Integration Architecture

To establish ASTRA as an interoperable Supply Chain Resilience Intelligence Platform, the system exposes a high-performance **Headless REST & WebSocket API Gateway** (powered by FastAPI) and connects to external telematics, meteorological, and enterprise systems via standardized asynchronous event adapters.

```mermaid
flowchart LR
    subgraph ExternalSources ["External Feeds & ERPs"]
        NOAA["NOAA / OpenWeather"]
        AIS["Marine AIS / project44"]
        Port["Port Authorities"]
        ERP["SAP / Oracle / TMS"]
    end

    subgraph ASTRAGateway ["ASTRA API Gateway (FastAPI)"]
        Auth["JWT & API Key Auth"]
        RateLimit["Token Bucket Rate Limiter"]
        Idempotency["Idempotency Engine (Redis)"]
        Routes["REST Endpoints (/api/v1/...)"]
        WS["WebSocket Event Hub"]
    end

    subgraph EventBroker ["Event Streaming Bus"]
        RedisStreams["Redis Streams / Kafka"]
    end

    subgraph CoreEngines ["ASTRA Intelligence Engines"]
        Twin["Digital Twin Service"]
        Risk["Risk & Delay ML Engine"]
        Sim["Cascading Simulation Engine"]
        Opt["Prescriptive Recovery Solver"]
        Gov["Human Governance Ledger"]
    end

    ExternalSources --> Auth
    Auth --> RateLimit --> Idempotency --> Routes
    Routes --> EventBroker
    EventBroker <--> CoreEngines
    CoreEngines --> WS
```

---

## 2. External Integration Specifications

### 2.1. Meteorological & Severe Weather Ingestion (NOAA / OpenWeather)
- **Protocol:** Outbound HTTPS Polling (Cron: every 15 min) + Inbound Webhooks for Emergency Alerts.
- **Payload Normalization:** Converts vendor-specific weather alerts into standard GeoJSON polygons with wind speed, precipitation, and projected trajectory cone.
- **Retry Policy:** 3 retries with exponential backoff ($2^n \times 500\text{ms}$) and jitter.
- **Circuit Breaker:** Opens after 5 consecutive 5xx errors; falls back to static climatological risk tables.

```json
{
  "event_id": "WX-2026-HURR-08",
  "source": "NOAA_NHC",
  "category": "TROPICAL_CYCLONE",
  "severity": "CRITICAL",
  "name": "Hurricane Elena",
  "geometry": {
    "type": "Polygon",
    "coordinates": [[[-82.5, 27.5], [-80.1, 26.8], [-79.8, 30.2], [-82.5, 27.5]]]
  },
  "projected_speed_knots": 115,
  "estimated_impact_start": "2026-11-14T06:00:00Z",
  "estimated_impact_end": "2026-11-17T18:00:00Z"
}
```

### 2.2. Maritime AIS & Carrier Telematics (project44 / AIS Webhooks)
- **Protocol:** Inbound HTTPS Webhook (`POST /api/v1/webhooks/telematics/vessel`).
- **Signature Verification:** HMAC-SHA256 signature verified against `X-Astra-Signature` header.
- **Key Metrics Extracted:** MMSI, IMO, Vessel Lat/Long, Speed Over Ground (SOG), Current Draught, Destination Port, Reported ETA.

### 2.3. Enterprise ERP & TMS Connectivity (EDI / REST)
- **Supported Formats:**
  - **EDI 214:** Transportation Carrier Shipment Status Message.
  - **EDI 315:** Status Details (Ocean Container).
  - **EDI 850 / SAP IDoc:** Purchase Order Ingestion.
- **Staged Action Dispatch:** When a recovery plan is approved by a human planner, ASTRA generates an outbound **EDI 204** (Motor Carrier Load Tender) or REST dispatch to the customer's TMS endpoint.

---

## 3. Internal REST API Specification (OpenAPI 3.1)

Base URL: `https://api.astra.resilience.io/api/v1`  
Authentication: `Authorization: Bearer <JWT_TOKEN>` or `X-API-Key: <SECRET_KEY>`  
Idempotency: `X-Idempotency-Key: <UUIDv4>` on state-changing requests (`POST`, `PUT`, `DELETE`).

---

### 3.1. Supply Chain Digital Twin (`/api/v1/twin`)

#### `GET /api/v1/twin/nodes`
Retrieves physical nodes within the supply chain graph matching geographic and categorical filters.
- **Query Parameters:** `type` (supplier, plant, port, dc, customer), `region`, `country`, `limit`, `offset`.
- **Response `200 OK`:**
```json
{
  "total": 1420,
  "nodes": [
    {
      "node_id": "PORT-US-LAX",
      "name": "Port of Los Angeles",
      "type": "PORT",
      "coordinates": {"lat": 33.7432, "lon": -118.2673},
      "handling_capacity_teu_per_day": 32000,
      "current_dwell_days_avg": 4.2,
      "status": "OPERATIONAL"
    }
  ]
}
```

#### `GET /api/v1/twin/topology`
Returns the directed graph topology (nodes + multi-modal edges) for visual rendering and path computation.

---

### 3.2. Real-Time Disruption Intelligence (`/api/v1/disruptions`)

#### `POST /api/v1/disruptions/events`
Registers or updates an active disruption event and initiates spatial geofence matching.
- **Request Body:**
```json
{
  "title": "Rotterdam Terminal Labor Action",
  "category": "LABOR_STRIKE",
  "severity": "HIGH",
  "affected_nodes": ["PORT-NL-RTM"],
  "radius_km": 50.0,
  "expected_duration_days": 3.5,
  "description": "Port workers union announced a 72-hour work stoppage affecting APM Terminals."
}
```
- **Response `201 Created`:**
```json
{
  "disruption_id": "DISRUPT-2026-0941",
  "impacted_shipments_count": 84,
  "impacted_active_value_usd": 12450000.0,
  "status": "ACTIVE_PROPAGATING"
}
```

#### `GET /api/v1/disruptions/impact/{disruption_id}`
Returns all affected shipments, upstream suppliers, and downstream distribution centers tagged by the spatial engine.

---

### 3.3. Predictive Delay & Risk Scoring (`/api/v1/predictions`)

#### `POST /api/v1/predictions/risk`
Executes real-time risk classification using the validated, leakage-safe machine learning model.
- **Request Body:**
```json
{
  "order_id": "ORD-98421",
  "shipping_mode": "Standard Class",
  "order_region": "Western Europe",
  "order_item_quantity": 4,
  "order_item_product_price": 149.99,
  "customer_segment": "Corporate",
  "scheduled_shipping_days": 4,
  "disruption_proximity_km": 25.0
}
```
- **Response `200 OK`:**
```json
{
  "order_id": "ORD-98421",
  "risk_score": 0.784,
  "risk_class": "HIGH_RISK",
  "confidence_interval": [0.72, 0.85],
  "model_version": "v1.0-milestone3",
  "feature_attributions": {
    "shipping_mode": 0.38,
    "scheduled_shipping_days": 0.29,
    "order_region": 0.18,
    "disruption_proximity": 0.15
  }
}
```

---

### 3.4. What-If Scenario Simulation (`/api/v1/simulations`)

#### `POST /api/v1/simulations/run`
Submits a counterfactual what-if simulation request across single orders or multi-tier networks.
- **Request Body:**
```json
{
  "scenario_name": "Panama Canal Drought Draft Restrictions",
  "base_order_ids": ["ORD-98421", "ORD-98422"],
  "counterfactual_parameters": {
    "lead_time_shock_days": 8.0,
    "transit_cost_multiplier": 1.45,
    "alternative_route_available": true
  },
  "monte_carlo_iterations": 1000
}
```
- **Response `202 Accepted`:**
```json
{
  "simulation_task_id": "SIM-TASK-87123",
  "status": "PROCESSING",
  "estimated_completion_ms": 650,
  "poll_url": "/api/v1/simulations/results/SIM-TASK-87123"
}
```

---

### 3.5. Prescriptive Recovery Optimization (`/api/v1/recovery`)

#### `POST /api/v1/recovery/optimize`
Runs the MILP optimization solver to generate ranked, multi-objective recovery alternatives balancing cost, delay, and emissions.
- **Request Body:**
```json
{
  "disruption_id": "DISRUPT-2026-0941",
  "weights": {
    "cost_weight": 0.40,
    "speed_weight": 0.45,
    "carbon_weight": 0.15
  },
  "max_allowable_cost_increase_pct": 30.0
}
```
- **Response `200 OK`:**
```json
{
  "recommendations": [
    {
      "strategy_id": "STRAT-OPT-A",
      "strategy_name": "Multi-Modal Air Expedite + Regional Transshipment",
      "affected_orders_count": 84,
      "net_cost_delta_usd": 42500.0,
      "delay_mitigated_days": 5.2,
      "carbon_penalty_kg_co2": 1420.0,
      "feasibility_score": 0.94,
      "staged_status": "STAGED_FOR_APPROVAL",
      "execution_performed": false
    }
  ]
}
```

---

### 3.6. Human-in-the-Loop Governance (`/api/v1/governance`)

#### `POST /api/v1/governance/approve`
Explicitly records a human planner's authenticated review, approval, or rejection of a staged recovery plan.
- **Strict Boundary:** ASTRA never performs automated dispatch to customer enterprise systems. Decisions are recorded in the audit ledger for execution by the human planner.
- **Request Body:**
```json
{
  "strategy_id": "STRAT-OPT-A",
  "reviewer_user_id": "usr_planner_sarah_chen",
  "reviewer_role": "LOGISTICS_DIRECTOR",
  "decision": "APPROVED_BY_HUMAN",
  "override_rationale": "High-priority corporate accounts require mitigation to avoid contract SLA penalties.",
  "execution_performed": false
}
```
- **Response `200 OK`:**
```json
{
  "ledger_tx_id": "TX-GOV-20261111-99812",
  "cryptographic_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "timestamp": "2026-11-11T17:50:00Z",
  "status": "APPROVED_BY_HUMAN_STAGED_FOR_PLANNER_ACTION",
  "execution_performed": false
}
```

---

## 4. Event Processing Architecture & Topic Taxonomy

ASTRA implements an asynchronous event-driven pub/sub architecture built on Redis Streams or Kafka.

```mermaid
flowchart TD
    subgraph InboundStream ["Inbound Telemetry & Feeds"]
        T1["telemetry.shipment.status"]
        T2["telemetry.disruption.alert"]
    end

    subgraph CoreStream ["Internal Processing"]
        T3["processing.risk.calculated"]
        T4["processing.cascade.completed"]
        T5["processing.recovery.staged"]
    end

    subgraph OutboundStream ["Governance & Action"]
        T6["governance.action.approved"]
        T7["outbound.erp.dispatch"]
    end

    T1 --> T3
    T2 --> T3
    T3 --> T4
    T4 --> T5
    T5 --> T6
    T6 --> T7
```

### Event Topic Specifications

| Topic Name | Producer | Consumer | Payload Schema | Retries |
|---|---|---|---|---|
| `telemetry.shipment.status` | Carrier Webhook / Ingestion Worker | Risk Engine, Digital Twin | `ShipmentStatusEvent` | 5 |
| `alerts.disruption.created` | NOAA / AIS Poller | Spatial Geofencer, Cascade Engine | `DisruptionAlertEvent` | 3 |
| `simulations.task.queued` | Simulation REST API | Celery Simulation Worker | `SimulationJobRequest` | 1 |
| `recovery.strategy.staged` | Prescriptive Optimizer | Governance UI, Notification Hub | `StagedStrategyEvent` | 3 |
| `governance.decision.committed` | Human Review Service | Audit Ledger, Outbound Dispatcher | `GovernanceLedgerEvent` | $\infty$ (Guaranteed) |

---

## 5. Security, Rate Limiting & Enterprise Governance

### 5.1. Authentication & Scopes (OAuth 2.0 / JWT)
Tokens issued by enterprise IdP (Okta, Azure AD) or internal Auth service must contain granular scopes:
- `twin:read` / `twin:write`: Inspect or modify network topology.
- `predictions:read`: Query risk ML models.
- `simulations:execute`: Trigger compute-intensive what-if runs.
- `governance:stage`: Submit a mitigation for review.
- `governance:approve`: **Privileged Scope:** Sign off on staged dispatches (strictly restricted to `LOGISTICS_DISPATCHER` and `ADMIN` roles).

### 5.2. Rate Limiting & Quotas
- Enforced at API Gateway via Token Bucket algorithm:
  - **Standard Tier:** 120 requests / min, 5 concurrent simulation tasks.
  - **Enterprise Tier:** 1,200 requests / min, 50 concurrent simulation tasks.
- Rate-limit headers returned: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

### 5.3. Idempotency Key Engine
Every mutating request requires an `X-Idempotency-Key` header. The gateway caches the result in Redis with a 24-hour TTL:
1. When received, the gateway acquires a distributed lock: `SETNX lock:idempotency:<key>`.
2. If the key exists with a completed response, the cached response is returned immediately.
3. If an identical request is actively processing, HTTP `409 Conflict` (`"Request currently processing"`) is returned.

---

*API Integration Plan Approved by Senior Backend Engineer.*
