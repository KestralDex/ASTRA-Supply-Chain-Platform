# ASTRA — Architecture Assessment & Target Operating Model

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Senior Software Architect & Technical Lead  
**Date:** November 2026  
**Status:** Architectural Baseline, Gap Assessment & Decoupled Service Architecture Design  

---

## 1. Executive Summary & Architectural Vision

ASTRA is evolving from a localized, analytical machine-learning prototype into an enterprise-grade **Supply Chain Resilience Intelligence Platform**. The target operating model centers around the resilience lifecycle:

$$\text{CONNECT} \longrightarrow \text{UNDERSTAND} \longrightarrow \text{ANTICIPATE} \longrightarrow \text{SIMULATE} \longrightarrow \text{RECOVER}$$

To satisfy enterprise reliability, multi-tenant isolation, real-time event streaming, and strict human-in-the-loop governance, ASTRA must transition from its current monolithic, Streamlit-coupled architecture to an asynchronous, event-driven, decoupled service architecture.

```mermaid
flowchart LR
    A["CONNECT<br>(Data & Event Ingestion)"] --> B["UNDERSTAND<br>(Digital Twin Topology)"]
    B --> C["ANTICIPATE<br>(Disruption ML & Cascades)"]
    C --> D["SIMULATE<br>(Monte Carlo & Causal Labs)"]
    D --> E["RECOVER<br>(Prescriptive Optimization)"]
    E --> F["GOVERN<br>(Human Review & Audit)"]
```

---

## 2. Current Architecture vs. Target Enterprise Architecture

### 2.1. Current Architecture (Monolithic Streamlit Prototype)

The current implementation bundles the UI, state machine, data processing, model inference, and audit logging into a single Python runtime managed by the Streamlit Tornado process.

```mermaid
graph TD
    subgraph ClientBrowser ["Client Web Browser"]
        SPA["Streamlit Web Client (React + WebSocket)"]
    end

    subgraph Monolith ["ASTRA Monolithic Process (Streamlit + Python 3.12)"]
        Router["Tornado Web Server & WS Engine"]
        Pages["Page Scripts (App, Explorer, Scenario Lab, Governance)"]
        UITheme["UI & Chart Theme Engine (CSS / Plotly)"]
        Session["In-Memory st.session_state"]
        
        subgraph InlineLogic ["Coupled Business & ML Execution"]
            DataLoad["data_loader.py & validation.py"]
            RiskModel["risk_pipeline.joblib & predict_risk()"]
            MockSim["Causal Scenario Heuristics"]
        end
    end

    subgraph LocalStorage ["Local File System"]
        RawCSV["data/raw/*.csv"]
        Parquet["data/processed/*.parquet"]
        ModelJSON["models/*.json"]
        Logs["logs/session_audit.log"]
    end

    SPA <-->|"WebSocket /_stcore/stream"| Router
    Router --> Pages
    Pages --> UITheme
    Pages --> Session
    Pages --> InlineLogic
    InlineLogic --> LocalStorage
```

#### Identified Limitations of Current Architecture
1. **Thread Blocking on Heavy Inference:** Running scikit-learn models or Monte Carlo simulations in the Streamlit script execution thread blocks user interface responsiveness and WebSocket heartbeats.
2. **Ephemeral In-Memory State:** `st.session_state` is lost upon page reloads or container restarts; multi-user sessions cannot share state, preventing real-time collaborative incident triage.
3. **No External Integration Interface:** External ERP, WMS, TMS, and webhook providers cannot trigger risk predictions or ingest alerts because no headless HTTP REST or gRPC endpoints exist.
4. **Lack of Spatial & Graph Topology Engine:** Geographic and network relationships are represented as flat tabular records (DataCo columns), preventing true multi-echelon cascade modeling.
5. **Coupled Deployment Lifecycle:** Any UI tweak requires redeploying the entire ML and data ingestion runtime.

---

### 2.2. Target Architecture (Decoupled Event-Driven Resilience Architecture)

The target architecture decouples presentation, orchestration, compute-heavy intelligence engines, and data storage into dedicated tiers connected by well-defined REST APIs and asynchronous event brokers.

```mermaid
flowchart TD
    subgraph Tier1 ["1. EXTERNAL INGESTION LAYER"]
        P1["Carrier & AIS Feeds<br>(MarineTraffic, Project44)"]
        P2["Meteorological Feeds<br>(NOAA, OpenWeather)"]
        P3["Port Authority APIs<br>(LA/Long Beach, Rotterdam)"]
        P4["Enterprise ERP / TMS<br>(SAP, Oracle, BlueYonder)"]
    end

    subgraph Tier2 ["2. INGESTION & EVENT BROKER"]
        Gateway["API Gateway & Webhook Ingest (FastAPI)"]
        Queue["Distributed Event Bus (Apache Kafka / Redis Streams)"]
        Workers["Ingestion Workers (Celery / Temporal)"]
    end

    subgraph Tier3 ["3. DATA FOUNDATION LAYER"]
        Postgres["Primary Operational Store<br>(PostgreSQL 16)"]
        PostGIS["Geospatial Network Engine<br>(PostGIS Extension)"]
        Timescale["Time-Series Telemetry<br>(TimescaleDB)"]
        GraphDB["Supply Chain Topology<br>(Neo4j / NetworkX)"]
        ObjectStore["Artifact Store<br>(MinIO / S3 Parquet)"]
    end

    subgraph Tier4 ["4. INTELLIGENCE & RESILIENCE ENGINES"]
        RiskEngine["Delay & Risk ML Service<br>(FastAPI + Scikit/XGBoost)"]
        CascadeEngine["Disruption Propagation Engine<br>(Network Cascade Solver)"]
        SimLab["What-If Monte Carlo Engine<br>(C++ / Numba Parallel)"]
        OptEngine["Prescriptive Recovery Engine<br>(PuLP / OR-Tools MILP)"]
    end

    subgraph Tier5 ["5. RESILIENCE GOVERNANCE & DECISION HUB"]
        DecisionHub["Human-in-the-Loop Workflow Engine"]
        AuditLedger["Immutable Audit Trail & Compliance Store"]
        RAGService["Resilience Memory (ChromaDB / pgvector)"]
    end

    subgraph Tier6 ["6. PRESENTATION & INTEGRATION LAYER"]
        SPAClient["Modern React/Next.js Operational Twin"]
        ExecPortal["Streamlit Executive Sandbox (Embedded)"]
        OutboundWebhooks["Outbound ERP Dispatches (Staged)"]
    end

    Tier1 --> Gateway
    Gateway --> Queue
    Queue --> Workers
    Workers --> Tier3
    Tier3 <--> Tier4
    Tier4 --> Tier5
    Tier5 --> Tier6
    Tier6 <-->|"REST / WebSocket"| Gateway
```

---

## 3. Seven-Tier Detailed Service Breakdown

### Tier 1: External Providers & Feed Adapters
- **Marine & AIS Tracking:** Polls AIS satellite position feeds for ocean container vessels, computing speed over ground (SOG) anomalies and port anchorage wait times.
- **Meteorological & Seismic Feeds:** Ingests NOAA severe weather alerts, tropical cyclone cone projections, and USGS seismic data.
- **Port Operations & Labor Feeds:** Tracks port congestion metrics (TEU backlogs, gate turnaround times, dwell hours) from major port authorities.
- **Enterprise Integrations:** Webhook listeners for carrier EDI 214 (Transportation Carrier Shipment Status Message) and EDI 315 (Status Details - Ocean).

### Tier 2: Integration & Event Streaming Layer
- **API Gateway (FastAPI):** Enforces TLS termination, API key authentication, tenant isolation, rate limiting (Token Bucket), and JSON schema validation.
- **Distributed Event Bus:** Powered by Redis Streams (for lean/SMB deployments) or Apache Kafka (for high-throughput enterprise scale). Segregated into key event topics:
  - `telemetry.shipment.status_updated`
  - `alerts.disruption.weather_detected`
  - `alerts.disruption.port_congestion`
  - `simulations.execution.requested`
  - `governance.recovery.approved`
- **Idempotency & Deduplication Engine:** Uses SHA-256 event fingerprints cached in Redis with a 24-hour TTL to prevent duplicate shipment state recalculations.

### Tier 3: Multi-Model Data Foundation
- **PostgreSQL 16 + PostGIS:** Replaces flat Parquet files for transactional state, geographic multi-modal route geometries (LineStrings), warehouse polygons, and supplier lat/long coordinates.
- **TimescaleDB:** Hypertable storage for IoT telemetry, temperature logs, hourly transit milestones, and historical port wait times.
- **Graph Topology Store (Neo4j / In-Memory NetworkX):** Maps multi-tier supply chain dependencies:
  $$\text{Tier 3 Supplier} \longrightarrow \text{Tier 2 Component} \longrightarrow \text{Tier 1 Assembly} \longrightarrow \text{Distribution Center} \longrightarrow \text{Customer}$$
- **Parquet / S3 Cold Storage:** Preserves historical training snapshots, feature stores, and compressed simulation runs.

### Tier 4: Autonomous Intelligence Engines
- **Delay Risk Engine (`src/models/`):** Evaluates multi-modal shipment risks using the verified leakage-safe feature space. Generates calibrated probabilities and SHAP-based feature attributions.
- **Cascading Disruption Engine (`src/simulation/`):** When a disruption event impacts an infrastructure node (e.g., Port of Savannah closed for 4 days), this engine traverses the supply chain graph to identify:
  - Direct shipments currently in transit to that node.
  - Downstream factory work-centers starved of raw components.
  - Projected stockout dates across dependent regional distribution centers.
- **Prescriptive Recovery Optimizer:** Models the recovery decision as a Mixed-Integer Linear Program (MILP) using Google OR-Tools:
  $$\min \quad Z = C_{\text{expedite}} + C_{\text{reroute}} + C_{\text{inventory}} + \lambda_{\text{delay}} \cdot \text{DelayPenalties} + \lambda_{\text{carbon}} \cdot \text{Emissions}$$
  Subject to:
  - Carrier lane capacity constraints.
  - Air freight weight/volume limits.
  - Destination service-level agreements (SLAs).

### Tier 5: Human-in-the-Loop Governance & Resilience Memory
- **Staged Execution Gateway:** All optimization recommendations are assigned a status of `STAGED_FOR_REVIEW`. Direct autonomous dispatch to external ERP/TMS systems is strictly blocked until an authorized human planner signs off.
- **Cryptographic Audit Ledger:** Records decision timestamp, planner ID, override rationale, model confidence score, and expected vs. actual recovery outcomes.
- **Resilience Memory (RAG Vector Store):** Vectorizes historical disruption post-mortems (using `pgvector` or ChromaDB) to retrieve past successful recovery playbooks when similar crises emerge.

### Tier 6: Dual Presentation Layer
- **Streamlit Executive Sandbox:** Retained for rapid executive scenario experimentation, prototype visualization, and data exploration.
- **Modern React / TypeScript SPA:** Target production user interface delivering sub-second interactive graph rendering (React Flow / Deck.gl), real-time WebSocket alerts, and multi-user incident rooms.

---

## 4. Decoupling & Migration Plan

The migration from the monolithic prototype to the target decoupled architecture follows a 4-phase strangler-fig pattern, ensuring continuous system availability and test verification at every step:

```mermaid
gantt
    title ASTRA Architectural Evolution Timeline
    dateFormat  YYYY-MM
    section Phase 1: Hardened Monolith
    UI Hardening & Fixes            :done, 2026-10, 2026-11
    Baseline Contract Verification   :done, 2026-11, 2026-11
    section Phase 2: Service Decoupling
    FastAPI Core Service Extraction  :active, 2026-11, 2026-12
    PostgreSQL & PostGIS Migration   :2026-12, 2027-01
    section Phase 3: Graph & Event Bus
    Redis Event Bus & Background Jobs:2027-01, 2027-02
    NetworkX Digital Twin Topologies :2027-02, 2027-03
    section Phase 4: Production Enterprise
    Recovery Solver (MILP OR-Tools)  :2027-03, 2027-04
    React Next.js SPA & ERP Connectors:2027-04, 2027-06
```

### Component Decoupling Mapping Matrix

| Current Monolithic Component | Target Decoupled Service | Protocol | Target Datastore |
|---|---|---|---|
| `dashboard/app.py` Executive Flow | Streamlit Frontend / Next.js SPA | HTTPS / WSS | Session Cache (Redis) |
| `src/models/predict_risk()` | `astra-risk-service` (FastAPI) | gRPC / REST | Model Registry (MLflow/S3) |
| `dashboard/pages/2_Scenario_Lab.py` | `astra-simulation-service` (Celery) | REST Async | PostgreSQL / S3 |
| `data/processed/*.parquet` | Data Access Layer (SQLAlchemy) | SQL | PostgreSQL 16 + PostGIS |
| `dashboard/pages/3_Governance.py` | `astra-governance-service` | REST | Immutable Audit Table |
| `logs/session_audit.log` | Centralized Log Engine (OpenTelemetry) | OTLP | Loki / TimescaleDB |

---

## 5. Security, Tenancy & Compliance Boundaries

1. **Role-Based Access Control (RBAC):**
   - `VIEWER`: Read-only access to maps, charts, and public alert summaries.
   - `ANALYST`: Authorization to run what-if simulations, adjust scenario parameters, and generate recovery drafts.
   - `LOGISTICS_DISPATCHER`: Authorization to approve, modify, and sign off on staged recovery actions.
   - `AUDITOR`: Access to export cryptographic governance ledgers and compliance certificates.
2. **Network Isolation:** Intelligence engines and database instances operate within private VPC subnets. The Streamlit dashboard and API Gateway are exposed via TLS 1.3 reverse proxy (NGINX / Envoy).
3. **Data Protection:** All PII in customer shipment records (customer names, email addresses, street addresses) is pseudonymized or masked during ingestion using SHA-256 salting before entering the analytics feature store.

---

*Architectural Plan Approved by Lead System Architect.*
