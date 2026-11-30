# ASTRA — Authoritative Development Roadmap & Execution Blueprint

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Development Lead & Principal Software Architect  
**Date:** November 2026  
**Status:** Canonical Priority & Milestone Execution Order  

---

## 1. Executive Roadmap Principles

This roadmap establishes the authoritative development sequence for ASTRA. It replaces all contradictory sequencing from legacy documents and prioritizes **Supply Chain Resilience Intelligence** as the primary product objective:

$$\text{CONNECT} \longrightarrow \text{UNDERSTAND} \longrightarrow \text{ANTICIPATE} \longrightarrow \text{SIMULATE} \longrightarrow \text{RECOVER}$$

Development is structured into four strict priority tiers:
- **P0:** Baseline Stabilization, Supply Chain Data Foundation & Digital Twin Topology.
- **P1:** External Disruption Ingestion, Cascading Risk Propagation & Prescriptive Recovery Optimization.
- **P2:** Headless FastAPI Gateway & Event-Driven Streaming.
- **P2/P3:** Resilience Memory (RAG) & Enterprise Hardening (RBAC, Multi-Tenancy).

```mermaid
flowchart TD
    subgraph P0 ["TIER 1 (P0): FOUNDATION & TOPOLOGY"]
        M1["M1: Baseline Stabilization & Smoke Test Fix<br>(100% Tests, Fallback Sample)"]
        M2["M2: Canonical Data Models & PostGIS Schemas<br>(SQL DDL, Entity Schemas)"]
        M3["M3: Supply Chain Digital Twin Graph<br>(NetworkX, Nodes, Lanes, Traversal)"]
    end

    subgraph P1 ["TIER 2 (P1): INTELLIGENCE & RESILIENCE"]
        M4["M4: Disruption Ingestion & Geofencing<br>(NOAA/Port Adapters, Geo Matching)"]
        M5["M5: Cascading Risk Propagation Engine<br>(Multi-Echelon Delays, Stockout VaR)"]
        M6["M6: Prescriptive Recovery Optimizer<br>(Cost vs Speed vs CO2, Human Sign-Off)"]
    end

    subgraph P2 ["TIER 3 (P2 / P3): HEADLESS & ENTERPRISE"]
        M7["M7: Headless REST & WebSocket API Gateway<br>(FastAPI, OpenAPI 3.1, JWT)"]
        M8["M8: Resilience Memory & Operational Hardening<br>(Vector Playbooks, RBAC, Multi-Tenancy)"]
    end

    M1 --> M2 --> M3
    M3 --> M4 --> M5 --> M6
    M6 --> M7 --> M8
```

---

## 2. Progressive Milestone Breakdown

---

### Priority 0 (P0) — Phase 1: Baseline Stabilization & Integrity
- **Status:** **ACTIVE / IMMEDIATE COMPLETION**
- **Objective:** Eliminate all test inconsistencies, fix pre-flight smoke test failures, track production files in git, and verify existing ML and dashboard functionality.
- **Work Package:**
  1. Create a validated, sanitized 100-row demo sample dataset (`data/raw/DataCo_sample_100.csv`) containing all required demo columns.
  2. Update `find_dataco()` in `scripts/demo_smoke_test.py` to recognize the sample dataset, advancing the smoke test to **17/17 PASS**.
  3. Ensure `dashboard/chart_theme.py` and `tests/test_chart_theme.py` are properly tracked in Git.
  4. Verify all 62 existing unit tests continue to pass without regression.
- **Acceptance Criteria:**
  - `pytest tests/ -v` passes 62/62 tests (100%).
  - `python scripts/demo_smoke_test.py` passes 17/17 checks (100%).

---

### Priority 0 (P0) — Phase 2: Supply Chain Data Foundation & Schemas
- **Status:** **SCHEDULED (IMMEDIATE IMPLEMENTATION)**
- **Objective:** Establish canonical entity models, data provenance structures, and the PostgreSQL + PostGIS schema.
- **Work Package:**
  1. Define canonical data models in `src/network/models.py`:
     - Nodes: `SupplierNode`, `PlantNode`, `PortNode`, `DistributionCenterNode`, `CustomerNode`.
     - Edges: `TransportLaneEdge` (modal transit times, costs, carbon factors, capacity limits).
     - Shipments: `ShipmentItem`, `OrderHeader`.
  2. Author PostgreSQL + PostGIS DDL schema in `sql/schema.sql`:
     - Tables: `nodes`, `lanes`, `shipments`, `disruptions`, `governance_ledger`.
     - Spatial geometries (`POINT`, `LINESTRING`, `POLYGON`) with SRID 4326.
  3. Implement data validation and serialization utilities in `src/data/schema.py`.
- **Acceptance Criteria:**
  - Schemas validate 100% of required entity attributes.
  - SQL DDL compiles and executes cleanly against PostgreSQL 16 + PostGIS syntax.

---

### Priority 0 (P0) — Phase 3: Supply Chain Digital Twin Graph
- **Status:** **SCHEDULED (IMMEDIATE IMPLEMENTATION)**
- **Objective:** Construct the multi-modal directed supply chain network graph and traversal algorithms.
- **Work Package:**
  1. Implement `SupplyChainTwin` in `src/network/twin.py`:
     - NetworkX-backed directed multigraph (`MultiDiGraph`).
     - Node and edge insertion with geographic coordinates and modal attributes.
     - Upstream dependency queries: trace all suppliers supporting a specific product or distribution center.
     - Downstream path traversal: trace all customer orders flowing through a specific port or transport lane.
     - Network topology metrics: degree centrality, critical bottleneck lanes, single points of failure.
  2. Add clearly labeled synthetic demonstration fixtures in `tests/fixtures/synthetic_network.py`.
  3. Add comprehensive automated tests in `tests/test_digital_twin.py`.
  4. Connect digital twin metrics into the Streamlit dashboard without breaking existing page contracts.
- **Acceptance Criteria:**
  - Traversal of a 5,000-node supply chain network completes in $< 15$ms.
  - Identifies single-points-of-failure and upstream dependencies with 100% test pass rate.

---

### Priority 1 (P1) — Phase 4: External Disruption Ingestion & Geofencing
- **Objective:** Ingest, standardize, and spatially match external disruption events against active network entities.
- **Work Package:**
  1. Define `DisruptionEvent` schema in `src/context/disruption.py`:
     - Event attributes: ID, category (weather, strike, canal, geopolitical), severity, spatial geofence (Point/Polygon), expected duration.
  2. Create abstract connector interface in `src/data/connectors/base.py` with retry, rate limiting, and circuit breaker patterns.
  3. Implement spatial intersection matching in `src/context/geofence.py`:
     - Match disruption polygons against facility points and transport corridor LineStrings using Haversine and bounding-box algorithms.
- **Acceptance Criteria:**
  - Spatial matcher correctly tags orders transiting a 250km storm radius in $< 50$ms.

---

### Priority 1 (P1) — Phase 5: Cascading Risk Propagation Engine
- **Objective:** Calculate how disruptions at upstream nodes propagate through time and space to trigger downstream factory stockouts and customer order delays.
- **Work Package:**
  1. Implement `src/simulation/cascade.py`:
     - Multi-echelon delay propagation across graph edges.
     - Calculate projected Days of Inventory (DOI) depletion at downstream distribution centers.
     - Combine machine-learned shipment delay predictions with physical infrastructure shock durations.
     - Compute systemic exposure: Value-at-Risk ($\text{VaR} = \sum \text{Order Value} \times P(\text{Delay})$).
- **Acceptance Criteria:**
  - Cascading calculation across 10,000 orders finishes in $< 1.5$ seconds.

---

### Priority 1 (P1) — Phase 6: Prescriptive Recovery Optimizer
- **Objective:** Generate Pareto-optimal recovery strategies balancing cost, delay mitigation, and carbon emissions under human planner governance.
- **Work Package:**
  1. Implement `src/optimization/recovery.py`:
     - Formulate recovery decision as a constrained optimization problem (air expedite, port reroute, safety stock transshipment, alternative supplier allocation).
     - Multi-objective scoring: $Z = w_{\text{cost}} \cdot \Delta C + w_{\text{speed}} \cdot \Delta T + w_{\text{carbon}} \cdot \Delta E$.
  2. Connect solver outputs to `src/governance/ledger.py`:
     - Strictly enforce `staged_status: "STAGED_FOR_APPROVAL"` and `execution_performed: False`.
- **Acceptance Criteria:**
  - Generates ranked, constraint-satisfying recovery alternatives in $< 3.0$ seconds.
  - Zero autonomous execution: no actions dispatched without explicit human sign-off.

---

### Priority 2 (P2) — Phase 7: Headless REST & WebSocket API Gateway
- **Objective:** Expose all data, digital twin, simulation, and governance services via standard OpenAPI 3.1 endpoints.
- **Work Package:**
  1. Implement FastAPI service in `src/api/`:
     - `GET /api/v1/twin/nodes`, `GET /api/v1/twin/topology`.
     - `POST /api/v1/disruptions/events`, `GET /api/v1/disruptions/impact/{id}`.
     - `POST /api/v1/predictions/risk`.
     - `POST /api/v1/simulations/cascade`.
     - `POST /api/v1/governance/stage`, `POST /api/v1/governance/approve`.
  2. Implement JWT bearer authentication, API key validation, and Token Bucket rate limiting.
- **Acceptance Criteria:**
  - Sub-50ms latency on cached inference; 100% OpenAPI 3.1 compliance.

---

### Priority 2/3 (P2/P3) — Phase 8: Resilience Memory & Operational Hardening
- **Objective:** Provide long-term institutional memory of recovery decisions and enterprise operational controls.
- **Work Package:**
  1. Implement vector RAG playbook retrieval in `src/context/memory.py`:
     - Embed historical disruption post-mortems to surface top-3 matching past playbooks when new crises occur.
  2. Implement granular Role-Based Access Control (RBAC: `VIEWER`, `ANALYST`, `LOGISTICS_DISPATCHER`, `AUDITOR`).
  3. Multi-tenant database schema isolation.
- **Acceptance Criteria:**
  - Semantic similarity search returns matching historical playbooks in $< 100$ms.

---

*Authoritative Roadmap Approved by Development Lead & Principal Architect.*
