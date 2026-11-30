# ASTRA — Strategic Development Roadmap & Execution Plan

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Technical Auditor, Product Development Lead & Senior Software Architect  
**Date:** November 2026  
**Status:** Progressive Milestones M1 through M8 Execution Blueprint  

---

## 1. Executive Roadmap Overview

This roadmap defines the engineering execution trajectory to advance ASTRA from a single-node analytical ML prototype into a fully autonomous, enterprise-grade **Supply Chain Resilience Intelligence Platform**.

```mermaid
gantt
    title ASTRA Progressive Milestone Trajectory
    dateFormat  YYYY-MM-DD
    section Baseline & Topology
    M1: Stabilized Monolithic Core & UI Polish   :done,    m1, 2026-10-01, 2026-11-11
    M2: Supply Chain Digital Twin & Graph Model  :active,  m2, 2026-11-12, 2026-11-26
    section Intelligence & Simulation
    M3: Disruption Feeds & Geospatial Ingestion  :         m3, 2026-11-27, 2026-12-15
    M4: Cascading Risk Propagation Engine        :         m4, 2026-12-16, 2027-01-05
    M5: Prescriptive Recovery Optimizer (MILP)   :         m5, 2027-01-06, 2027-01-26
    section Architecture & Enterprise
    M6: Headless REST/WS Gateway & Auth (FastAPI):         m6, 2027-01-27, 2027-02-17
    M7: Event Bus, Temporal Tasks & RAG Memory   :         m7, 2027-02-18, 2027-03-12
    M8: Enterprise Resilience Suite & React SPA  :         m8, 2027-03-13, 2027-04-15
```

---

## 2. The Shortest Safe Path to a Functional Resilience Platform

To reach maximum commercial value and strategic differentiation with minimal initial engineering friction, ASTRA follows a **Resilience-First Path**:
1. **Leverage the Working ML Core (M1 Complete):** Maintain the validated 62-test scikit-learn delivery risk model and leakage-safe data validator.
2. **Build Network Topology In-Memory First (M2):** Implement a fast, Python NetworkX supply chain graph model before standing up complex Neo4j clusters.
3. **Connect Simulated Disruption Feeds (M3):** Standardize a JSON disruption event schema and connect NOAA/weather mock feeds before building paid AIS broker pipelines.
4. **Implement Cascading Impact Propagation (M4):** Propagate disruption delays across graph edges to quantify multi-tier stockouts.
5. **Add Prescriptive MILP Optimization (M5):** Solve cost vs. speed vs. carbon recovery trade-offs with Google OR-Tools while preserving strict Human-in-the-Loop review sign-offs.

---

## 3. Detailed Milestone Specifications (M1 to M8)

---

### Milestone 1: Stabilized Core & Monolithic Polish (COMPLETED)
- **Status:** **100% COMPLETE & VERIFIED**
- **Existing Implementation:**
  - 4-page Streamlit dashboard (`app.py`, `1_Data_Explorer.py`, `2_Scenario_Lab.py`, `3_Governance.py`).
  - Leakage-safe delivery risk ML pipeline (`src/models/train.py`, Random Forest, AUC 0.741).
  - Production chart styling engine (`dashboard/chart_theme.py`) and UI dock system (`dashboard/ui_theme.py`).
  - 62 automated unit and contract tests in `tests/` passing cleanly.
- **Defects Resolved:** Sub-path 404s, autocomplete warnings, flexbox dock overlap, integer parsing in Scenario Lab, markdown code block leaking.
- **Acceptance Criteria:**
  - $\checkmark$ All 62 pytest test cases pass without regressions.
  - $\checkmark$ Zero browser console errors on navigation between pages.
  - $\checkmark$ Strict `"execution_performed": False` AST assertion enforced.

---

### Milestone 2: Multi-Modal Supply Chain Digital Twin & Graph Topology
- **Priority:** **P0 (Immediate Core Enabler)**
- **Technical Complexity:** **Medium**
- **Target Timeline:** Weeks 1–2
- **Dependencies:** Milestone 1 (Working data models and DataCo loader)
- **Strategic Purpose:** Transform flat order tables into a structured directed graph representing the physical and transactional supply chain network.
- **Existing Implementation:**
  - `src/context/__init__.py` exists as a placeholder.
- **Remaining Work:**
  1. Create `src/context/twin.py`: Define `SupplyChainGraph` class backed by NetworkX.
  2. Implement node types: `SupplierNode`, `PlantNode`, `PortNode`, `DistributionCenterNode`, `CustomerNode`.
  3. Implement edge types: `TransportLaneEdge` (with modal attributes: Road, Ocean, Air, Rail; transit times; costs; emissions factors).
  4. Build graph builder mapping DataCo dataset rows into geographic nodes and multimodal route edges.
  5. Expose graph summary metrics (degree centrality, critical bottleneck lanes, single points of failure).
- **Concrete Deliverables:**
  - `src/context/models.py` (Pydantic models for nodes, edges, facilities).
  - `src/context/twin.py` (Graph construction, querying, and shortest-path calculation).
  - `tests/test_digital_twin.py` (Graph integrity, cycle detection, path traversal tests).
  - Scenario Lab UI integration: Render interactive network graph visualization.
- **Acceptance Criteria:**
  - Graph loads $\ge 5,000$ active nodes and edges in $< 1.5$ seconds.
  - Querying upstream suppliers for a given customer shipment executes in $< 10$ milliseconds.
  - 100% test pass on topology validation and graph serialization.

---

### Milestone 3: Real-Time Disruption Connectors & Ingestion Pipeline
- **Priority:** **P1 (High)**
- **Technical Complexity:** **Medium**
- **Target Timeline:** Weeks 3–4
- **Dependencies:** Milestone 2 (Digital Twin Nodes)
- **Strategic Purpose:** Ingest, standardize, and geofence real-world external shock events against active network facilities and lanes.
- **Existing Implementation:**
  - Scenario Lab manual sliders.
- **Remaining Work:**
  1. Define unified Disruption Event Schema (`DisruptionEvent`: event_id, category, severity, polygon/geofence, radius_km, estimated_duration_hours).
  2. Implement external connector adapters:
     - NOAA / OpenWeather severe storm warnings.
     - Port status & congestion tracker (wait times, strike alerts).
     - Canal / bottleneck status (Suez, Panama, Red Sea).
  3. Build spatial intersection engine: Identify all shipments, lanes, and nodes intersecting the disruption geofence.
- **Concrete Deliverables:**
  - `src/data/connectors/base.py` (Abstract connector interface with retry and rate-limiting).
  - `src/data/connectors/weather.py` (NOAA API connector + synthetic test fixtures).
  - `src/data/connectors/port_status.py` (Maritime congestion adapter).
  - `src/data/geofence.py` (Haversine & Shapely point-in-polygon matcher).
  - `tests/test_disruption_connectors.py`.
- **Acceptance Criteria:**
  - Connector handles network timeouts gracefully with exponential backoff.
  - Spatial matcher correctly tags orders transiting a 250km hurricane radius in $< 50$ms.

---

### Milestone 4: Cascading Risk Propagation & Impact Estimation Engine
- **Priority:** **P0 (Strategic Differentiator)**
- **Technical Complexity:** **High**
- **Target Timeline:** Weeks 5–7
- **Dependencies:** Milestones 2 & 3
- **Strategic Purpose:** Calculate how a disruption at a single upstream node propagates through time and space to trigger downstream stockouts, factory halts, and revenue at risk.
- **Existing Implementation:**
  - Isolated row-level Random Forest classifier (`src/models/train.py`).
- **Remaining Work:**
  1. Build `src/simulation/cascade.py`: Implement multi-echelon delay propagation algorithm.
  2. Model inventory buffer depletion: Calculate projected Days of Inventory (DOI) at downstream distribution centers.
  3. Integrate the machine-learned delay prediction as the baseline shock duration.
  4. Compute financial exposure: $\text{Total VaR} = \sum (\text{Order Value} + \text{SLA Penalty}) \times P(\text{Stockout})$.
- **Concrete Deliverables:**
  - `src/simulation/cascade.py` (Network risk propagation engine).
  - `src/simulation/exposure.py` (Value-at-risk and stockout estimation).
  - `tests/test_risk_cascade.py` (Multi-tier propagation verification).
  - Scenario Lab UI upgrade: "Cascade Impact Matrix" showing Tier-1, Tier-2, and Tier-3 affected entities.
- **Acceptance Criteria:**
  - Simulates 3-tier cascade across 10,000 orders in $< 2.0$ seconds.
  - Accurately captures bullwhip amplification on inventory stockouts.

---

### Milestone 5: Prescriptive Recovery Strategy Optimizer (MILP)
- **Priority:** **P1 (Strategic Differentiator)**
- **Technical Complexity:** **High**
- **Target Timeline:** Weeks 8–10
- **Dependencies:** Milestone 4 (Impact exposure output)
- **Strategic Purpose:** Replace static heuristic suggestions with a rigorous mathematical optimization solver balancing cost, time, and carbon.
- **Existing Implementation:**
  - Hard-coded recommendation tables in `Scenario_Lab.py`.
- **Remaining Work:**
  1. Formulate Mixed-Integer Linear Program (MILP) using Google OR-Tools or PuLP.
  2. Implement decision variables: modal shift (Air/Expedited), lane rerouting, alternative supplier allocation, inventory transshipment.
  3. Implement objective function with user-configurable weights:
     $$\min \quad w_{\text{cost}} \cdot \text{Cost} + w_{\text{delay}} \cdot \text{DelayPenalties} + w_{\text{carbon}} \cdot \text{CO}_2\text{e}$$
  4. Enforce strict enterprise constraints: Carrier capacities, flight cargo limits, maximum allowable delay.
  5. Connect to the Human-in-the-Loop staging ledger.
- **Concrete Deliverables:**
  - `src/simulation/optimizer.py` (OR-Tools solver implementation).
  - `src/simulation/pareto.py` (Efficient frontier generator for Cost vs. Speed vs. $\text{CO}_2$).
  - `tests/test_recovery_optimizer.py`.
- **Acceptance Criteria:**
  - Solver generates valid, constraint-satisfying recovery plans in $< 3.0$ seconds for 100 affected shipments.
  - All outputs default to `STAGED_FOR_APPROVAL` status with `"execution_performed": False`.

---

### Milestone 6: Headless REST & WebSocket API Gateway (FastAPI)
- **Priority:** **P2 (Architecture Hardening)**
- **Technical Complexity:** **Medium**
- **Target Timeline:** Weeks 11–13
- **Dependencies:** Milestones 1–5
- **Strategic Purpose:** Decouple all intelligence, simulation, and governance capabilities into independent, scalable microservices accessible by external ERPs.
- **Existing Implementation:**
  - Logic embedded directly in Streamlit scripts.
- **Remaining Work:**
  1. Create FastAPI application in `src/api/`.
  2. Implement OpenAPI standard endpoints:
     - `POST /api/v1/predict/delay`
     - `POST /api/v1/simulations/run`
     - `GET /api/v1/twin/graph`
     - `POST /api/v1/governance/approve`
  3. Implement JWT authentication and API Key middleware with rate-limiting.
  4. Add WebSocket endpoint for live disruption event broadcasts.
- **Concrete Deliverables:**
  - `src/api/main.py` (FastAPI app factory and middleware).
  - `src/api/routes/` (`predictions.py`, `twin.py`, `simulations.py`, `governance.py`).
  - `src/api/schemas.py` (Pydantic request/response schemas).
  - `tests/test_api_gateway.py` (TestClient integration tests).
- **Acceptance Criteria:**
  - Endpoints achieve sub-50ms latency on cached inference.
  - 100% OpenAPI 3.1 compliant documentation generated automatically.

---

### Milestone 7: Event Broker, Temporal Job Queue & Resilience Memory
- **Priority:** **P2 (Enterprise Infrastructure)**
- **Technical Complexity:** **High**
- **Target Timeline:** Weeks 14–17
- **Dependencies:** Milestone 6 (FastAPI services)
- **Strategic Purpose:** Enable asynchronous background processing for large-scale simulations and introduce long-term institutional memory.
- **Existing Implementation:**
  - `src/rag/__init__.py` empty placeholder.
- **Remaining Work:**
  1. Deploy Redis Streams / Celery task worker for non-blocking simulation execution.
  2. Configure PostgreSQL 16 + PostGIS for permanent spatial and transactional persistence.
  3. Implement `src/rag/resilience_memory.py`: Embed historical disruption post-mortems using ChromaDB or `pgvector`.
  4. Implement semantic search: When a new disruption occurs, retrieve the top 3 most similar past incidents and their successful mitigation strategies.
- **Concrete Deliverables:**
  - `src/rag/embeddings.py` & `src/rag/store.py`.
  - `src/tasks/worker.py` (Celery background worker configuration).
  - `docker-compose.yml` (PostgreSQL, PostGIS, Redis, ChromaDB, FastAPI).
- **Acceptance Criteria:**
  - Heavy simulations run in the background without degrading API response times.
  - Semantic query returns top-k matching historical playbooks with cosine similarity score in $< 100$ms.

---

### Milestone 8: Enterprise Production Suite & High-Performance UI
- **Priority:** **P3 (Commercial Scale)**
- **Technical Complexity:** **Very High**
- **Target Timeline:** Weeks 18–22
- **Dependencies:** Milestones 1–7
- **Strategic Purpose:** Provide a high-performance Next.js / React operational control tower with sub-second WebGL geospatial rendering, enterprise SSO, and multi-tenant isolation.
- **Remaining Work:**
  1. Build React/TypeScript frontend with Deck.gl / MapLibre for 3D globe visualization of shipping routes and disruption cones.
  2. Implement multi-user collaborative incident triage room.
  3. Deploy enterprise SAML 2.0 / Okta SSO integration.
- **Concrete Deliverables:**
  - `web/` (Next.js 14 frontend application).
  - Helm charts & Kubernetes deployment manifests.
- **Acceptance Criteria:**
  - Smooth 60 FPS rendering of 50,000 active global shipments on 3D map.
  - SOC2 Type II compliance audit readiness.

---

## 4. Resource Allocation & Risk Mitigation Strategy

| Risk Factor | Probability | Impact | Mitigation Strategy |
|---|---|---|---|
| **DataCo Dataset Realism Limits** | Medium | High | Augment with synthetic multimodal EDI datasets and open AIS/NOAA live data feeds. |
| **MILP Optimization Compute Overhead** | Medium | Medium | Implement heuristic greedy fallback algorithms if solver does not converge within 3.0s timeout. |
| **Streamlit to FastAPI Migration Drift** | Low | High | Maintain identical Pydantic input/output contracts between frontend components and backend services. |
| **Regulatory AI Compliance Scrutiny** | Low | Critical | Preserve the immutable Human-in-the-Loop review gate; never allow autonomous action dispatch. |

---

*Roadmap Approved by Product Development Lead & Software Architect.*
