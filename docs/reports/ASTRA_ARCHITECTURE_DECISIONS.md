# ASTRA — Architectural Decisions & Technical Standards (ADR)

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Principal Software Architect & Technical Lead  
**Date:** November 2026  
**Status:** Canonical Architectural Decisions & Design Boundaries  

---

## 1. Architectural Principles & Decision Record

This document establishes the binding architectural decisions for ASTRA's evolution into a production-oriented **Supply Chain Resilience Intelligence Platform**. It supersedes all speculative proposals found in previous draft reports.

```
                    +-----------------------------------------+
                    |             ASTRA PRINCIPLE:            |
                    |   "Modular Monolith First, Pragmatic    |
                    |    Persistence, Zero Autonomous Action, |
                    |       Evidence-Backed Engineering"      |
                    +-----------------------------------------+
```

---

## 2. Decision Matrix & Technology Selection

### ADR-01: Modular Architecture vs. Microservices
- **Decision:** **Adopt a Modular Monolith in Python 3.12.** Reject distributed microservices at this stage.
- **Context:** Previous reports proposed decomposing ASTRA into 5+ independent microservices (`astra-risk-service`, `astra-sim-service`, etc.) connected over gRPC.
- **Rationale:**
  - Microservices introduce network latency, distributed transaction overhead, serialization costs, and complex local orchestration.
  - ASTRA's current scale and team structure benefit from in-process function calls, shared memory data structures, and single-binary testing.
  - Business logic will be isolated in pure Python packages (`src/network/`, `src/simulation/`, `src/risk/`, `src/optimization/`) with zero Streamlit dependencies. FastAPI will expose these modules via REST/WebSocket interfaces.
- **Consequences:** Eliminates premature operational complexity while keeping the codebase strictly clean for future containerization if horizontal scaling becomes necessary.

---

### ADR-02: User Interface Strategy
- **Decision:** **Preserve and extend the Streamlit presentation layer.** Do not rewrite the frontend in React/Next.js at this stage.
- **Context:** Some reports suggested discarding Streamlit in favor of a custom Next.js frontend.
- **Rationale:**
  - The Streamlit dashboard (`dashboard/app.py`, `ui_theme.py`, `chart_theme.py`) is already fully functional, styled with custom enterprise glassmorphism CSS, and verified across all pages.
  - Rewriting in React/Next.js would consume months of frontend engineering without advancing ASTRA's core differentiation: supply-chain resilience intelligence.
  - Streamlit can be augmented with custom HTML/SVG/Canvas components (e.g. for interactive network graph rendering) while maintaining rapid iteration.
- **Consequences:** Focuses engineering resources on the Digital Twin, Cascading Risk, and Prescriptive Optimization engines.

---

### ADR-03: Persistence & Database Selection
- **Decision:** **Standardize on PostgreSQL 16 + PostGIS for operational and spatial storage; NetworkX for graph computation; local filesystem for artifacts.** Reject Neo4j, TimescaleDB, Kafka, Temporal, and MinIO.
- **Detailed Storage Allocations:**
  1. **PostgreSQL 16:** Primary relational store for nodes, facilities, inventory buffers, disruption events, and the governance approval ledger.
  2. **PostGIS Extension:** Geospatial indexing and spatial joins (e.g., `ST_DWithin` / `ST_Intersects` to match hurricane polygons with transport corridor LineStrings and port points).
  3. **NetworkX (In-Memory Graph):** Digital twin topology and path traversal. At our target network size ($\le 50,000$ active nodes and edges), NetworkX graph traversal runs in sub-millisecond Python memory, completely obviating the need for a heavy Neo4j cluster.
  4. **Local File Storage:** Model artifacts (`.joblib`, `.json`), cold CSV/Parquet snapshots, and log files remain stored on local disk under `models/`, `data/`, and `logs/`.
  5. **Redis (Evaluated for Phase 2):** To be introduced only when background simulation queuing (Celery) or WebSocket pub/sub broadcasting requires it.
- **Consequences:** Eliminates 5 external infrastructure dependencies, reducing infrastructure overhead and maintenance burden.

---

### ADR-04: Canonical Package Hierarchy
- **Decision:** Enforce **one canonical package structure** across the repository. Prohibit arbitrary or duplicate module locations.

```
astra_milestone3/
├── config/
│   └── settings.yaml             # Central application configuration
├── dashboard/
│   ├── app.py                    # Streamlit main entrypoint & command center
│   ├── ui_theme.py               # Enterprise glassmorphism & floating dock
│   ├── chart_theme.py            # Okabe-Ito colorblind-safe Plotly styling
│   └── pages/
│       ├── 1_Data_Explorer.py    # Exploratory data analysis & order lookups
│       ├── 2_Scenario_Lab.py     # What-if counterfactual scenario simulation
│       └── 3_Governance.py       # Model cards & compliance audit viewer
├── data/
│   ├── raw/                      # Raw datasets (DataCo sample & data dictionary)
│   ├── processed/                # Preprocessed parquets & feature matrices
│   └── external/                 # External geo/weather reference tables
├── models/
│   ├── risk_random_forest_v1.joblib # Serialized M3 model artifact
│   └── risk_random_forest_v1.json   # Sibling metadata & feature contract
├── sql/
│   └── schema.sql                # Canonical PostgreSQL + PostGIS DDL schema
├── src/
│   ├── api/                      # FastAPI application, routes, schemas
│   ├── context/                  # External disruption context & weather signals
│   ├── data/                     # Loaders, validation, schema, DB adapters
│   ├── governance/               # Human review, audit ledger, approvals
│   ├── network/                  # Supply chain digital twin, graph models & algorithms
│   ├── optimization/             # Prescriptive recovery strategy solvers (MILP)
│   ├── risk/                     # Predictive risk ML models (train.py, baseline.py)
│   ├── simulation/               # Disruption propagation & what-if cascade engines
│   └── utils/                    # Config, exceptions, logging helpers
└── tests/                        # Comprehensive automated test suite
```

#### Package Responsibilities & Boundaries:
- `src/network/`: Owns the Supply Chain Digital Twin. Defines nodes (suppliers, plants, ports, DCs, customers), multi-modal edges (lanes), capacity limits, and NetworkX graph traversal.
- `src/context/`: Owns external disruption signals. Defines disruption schemas (hurricanes, port strikes, canal restrictions) and spatial geofencing matching.
- `src/data/`: Owns data loading, schema validation, database access layers, and external API connectors.
- `src/risk/`: Owns ML delay prediction models, training scripts, feature definitions, and inference wrappers. Maintains existing verified `src/risk/train.py`.
- `src/simulation/`: Owns cascading risk propagation algorithms and counterfactual scenario modeling.
- `src/optimization/`: Owns prescriptive recovery strategy solvers (cost vs. speed vs. carbon trade-offs).
- `src/governance/`: Owns human review workflows, immutable audit ledgers, and approval state machines.
- `src/api/`: Owns headless FastAPI routes and Pydantic request/response schemas.

---

### ADR-05: Machine Learning & Prediction Contracts
- **Decision:** **Strictly preserve the 9-feature leakage-safe model contract.** Never introduce post-order leaky features or unsupported prediction fields.
- **Feature Contract:**
  - Categorical: `Shipping Mode`, `Type`, `Market`, `Customer Segment`, `Category Name`, `Department Name`.
  - Numerical: `Order Item Quantity`, `Order Item Product Price`, `Order Item Discount Rate`.
- **Forbidden Features:** `Late_delivery_risk`, `Delivery Status`, `Days for shipping (real)`, `shipping date (DateOrders)`.
- **Output Contract:** Single-order prediction returns `late_delivery_probability` (float) and `predicted_class` (0 or 1). No unsupported confidence intervals or fabricated SHAP attributions may be claimed until a validated model module is formally trained and tested.

---

### ADR-06: Enterprise Safety & Governance Boundary
- **Decision:** **Zero Autonomous Execution.** ASTRA shall never autonomously execute dispatches, place purchase orders, or alter third-party customer enterprise systems.
- **Workflow Boundary:**
  $$\text{Disruption Detected} \longrightarrow \text{Cascade Calculated} \longrightarrow \text{Recovery Staged} \longrightarrow \mathbf{\text{HUMAN APPROVAL GATE}} \longrightarrow \text{Advisory Export}$$
- **Verification Rule:** All recommendations must carry `staged_status: "STAGED_FOR_APPROVAL"` and `execution_performed: False`. Automated tests must assert this invariant.

---

*Architectural Decisions Approved by Principal Software Architect.*
