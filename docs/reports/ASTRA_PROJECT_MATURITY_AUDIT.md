# ASTRA — Project Maturity Audit & Technical Assessment
**Autonomous Supply Chain Transformation & Resilience Application**  
**Assessment Date:** November 2026  
**Auditor Roles:** Senior Software Architect, Technical Auditor, Backend Engineer, Data Engineer, Product Lead  
**Workspace:** `C:\Users\Sakshi\Desktop\ASTRA\astra_milestone3`  
**Git Branch:** `main` | **Target Model:** Python 3.12.10 | **Test Suite:** 62 passed in 4.25s  

---

## Executive Summary

ASTRA has been evaluated against its strategic mandate: **Supply Chain Resilience Intelligence** operating across the lifecycle:
$$\text{CONNECT} \longrightarrow \text{UNDERSTAND} \longrightarrow \text{ANTICIPATE} \longrightarrow \text{SIMULATE} \longrightarrow \text{RECOVER}$$

This audit is based strictly on repository evidence, executable source code, test suites, and empirical runtime behavior—not documentation claims, visual appearance, or historical aspirations.

### High-Level Assessment
ASTRA is currently an **Advanced Functional MVP for Pre-Shipment Late-Delivery Risk Prediction**, with a sophisticated Streamlit dashboard, a leak-free scikit-learn ML pipeline, and an interactive sensitivity lab. However, against its strategic objective of an enterprise **Supply Chain Resilience Intelligence Platform** (comparable to modern resilience layers like project44, FourKites, and Flexport), ASTRA is at an **Early MVP / Prototype stage for Multimodal Resilience**. It currently lacks:
1. Multi-tier relational/geospatial database persistence (PostgreSQL/PostGIS).
2. Live external risk telemetry integrations (weather, maritime AIS, port congestion, flight status).
3. A connected multi-echelon supply chain digital twin (supplier tiering, facility nodes, transport corridors).
4. Automated recovery optimization algorithms (alternative route/supplier solvers).
5. Headless REST/event-driven API service architecture decoupled from the UI runtime.

---

## 1. Repository & Architecture Audit

### 1.1 Complete Repository Topology

```
astra_milestone3/
├── .env.example                       # Environment secrets template
├── .gitignore                         # Git tracking exclusions
├── .streamlit/
│   └── config.toml                    # Streamlit server, client, and theme config
├── artifacts/
│   ├── figures/                       # 13 PNG figures from exploratory data analysis (EDA)
│   ├── metrics/                       # Confusion matrices, ROC curves, ablation JSONs
│   └── reports/                       # Validation reports, feature manifest, data audit
├── config/
│   └── settings.yaml                  # Central YAML configuration (paths, logging, seeds)
├── dashboard/
│   ├── app.py                         # Command Center (Executive Overview & Risk Baseline)
│   ├── chart_theme.py                 # Centralized Plotly theme & styling engine
│   ├── ui_theme.py                    # Industrial Intelligence design system, HUD dock, CSS
│   └── pages/
│       ├── 1_Data_Explorer.py         # Fleet Telemetry, Order Inspector, Filter Engine
│       ├── 2_Scenario_Lab.py          # What-If Simulator & Human Review Gate
│       └── 3_Governance.py            # Governance, Risk & Compliance (GRC) Matrix & Audit
├── data/                              # Data directories (raw, interim, processed, external)
├── docs/                              # Architecture status, governance, prediction contracts
├── logs/
│   └── astra.log                      # Timed rotating application log
├── models/
│   ├── risk_random_forest_v1.joblib   # Serialized trained scikit-learn Pipeline
│   └── risk_random_forest_v1.json     # Model metadata, features, performance benchmarks
├── notebooks/                         # Jupyter research notebooks (exploration, EDA, modeling)
├── scripts/
│   ├── create_demo_backup.py          # Snapshot backup creator
│   ├── demo_smoke_test.py             # 17-point runtime diagnostic script
│   └── run_demo_checks.py             # Quick validation runner
├── src/
│   ├── agents/                        # [STUB] Multi-agent orchestration (empty __init__.py)
│   ├── context/                       # [STUB] External disruption context (empty __init__.py)
│   ├── data/                          # Data loading, validation, EDA helpers
│   │   ├── eda_helpers.py             # Group rate calculators
│   │   ├── loaders.py                 # Defensive CSV ingestion with Latin-1 fallback
│   │   └── validation.py              # Schema validation, null checks, duplicate analysis
│   ├── features/                      # [STUB] Feature engineering (empty __init__.py)
│   ├── forecasting/                   # [STUB] Demand forecasting (empty __init__.py)
│   ├── rag/                           # [STUB] Document retrieval (empty __init__.py)
│   ├── risk/                          # Delivery risk prediction engine
│   │   ├── baseline.py                # Majority class & shipping rule baselines
│   │   └── train.py                   # Model pipeline, chronological split, train/predict API
│   ├── simulation/                    # [STUB] Disruption simulation (empty __init__.py)
│   └── utils/                         # Configuration, logging, exception handlers
└── tests/                             # 62 unit and integration tests (100% passing)
```

### 1.2 Technology Stack & Dependency Assessment

| Category | Technology | Version | Purpose in ASTRA | Audit Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Runtime** | Python | 3.12.10 | Core platform runtime | Modern runtime; high performance. |
| **Data Processing** | pandas | 2.2.3 | In-memory data manipulation | Pinned; stable memory footprint. |
| **Numerical Math** | numpy | 1.26.4 | Array processing & metrics | Pinned; compatible with C-extensions. |
| **Machine Learning** | scikit-learn | 1.5.2 | Pipelines, transformers, RF | Preprocessing + RandomForestClassifier. |
| **Frontend UI** | Streamlit | 1.39.0 | Multipage web application | Rapid dashboard; monolithic execution. |
| **Visualization** | Plotly | 5.24.1 | Interactive charts | Customized via `chart_theme.py`. |
| **Configuration** | PyYAML | 6.0.2 | Settings parsing | Schema validated via `settings.yaml`. |
| **Testing** | pytest | 8.3.3 | Automated testing | 62 passing test cases. |
| **Environment** | python-dotenv | 1.0.1 | `.env` secrets isolation | Tested in `test_foundation.py`. |
| **Persistence** | joblib | (scikit-learn dep) | Model artifact serialization | Strictly loads from trusted `models/`. |

---

## 2. Comprehensive Maturity Evaluation (15 Strategic Dimensions)

| Dimension | Current Implementation Evidence | Rating | Maturity Level |
| :--- | :--- | :--- | :--- |
| **1. Frontend & UX** | Streamlit 1.39.0 multi-page app (`app.py`, `1_Data_Explorer.py`, `2_Scenario_Lab.py`, `3_Governance.py`). Custom Industrial Intelligence design tokens in `ui_theme.py`, floating HUD command dock with client-side SPA routing (`astraSpaNav`), Plotly theme (`chart_theme.py`), accessible contrast, zero sidebar clutter. | **Strong** | **Functional MVP** |
| **2. Backend Architecture** | Monolithic execution within Streamlit process. Core logic organized into `src/data/`, `src/risk/`, and `src/utils/`. No headless application server (e.g. FastAPI), background task queues (Celery/RQ), or event bus. 6 package stubs (`agents`, `context`, `features`, `forecasting`, `rag`, `simulation`) exist only as empty `__init__.py` files. | **Moderate** | **Early MVP** |
| **3. Database & Data Models** | Pure in-memory DataFrame processing from flat CSV files. Zero relational databases, zero ORM/schemas (SQLAlchemy/Prisma), zero document stores, zero vector stores. Local JSONL file (`logs/human_reviews.jsonl`) used as an audit append-log. | **Critical Weakness** | **Prototype** |
| **4. API Design & Connectivity** | No REST or GraphQL endpoints exposed. UI communicates with Python backend solely via Streamlit internal WebSockets. Zero external inbound/outbound API clients implemented. | **Critical Weakness** | **Prototype** |
| **5. Authentication & Security** | Single-tenant local access. Zero authentication (no login, OAuth2, SAML, or API keys). Zero RBAC. Environment variables isolated via `.env`. Model loading strictly enforces path boundaries (`models/` folder only). User-facing tracebacks suppressed. | **Moderate** | **Early MVP** |
| **6. Ingestion & Validation** | `src/data/loaders.py` provides defensive CSV loading with encoding fallback (`utf-8` to `latin-1`). `src/data/validation.py` implements 3-tier checks (`ERROR`, `WARNING`, `INFO`), detecting required columns, empty sets, duplicate column names, and date chronology. No automated polling or streaming ingestion. | **Strong** | **Functional MVP** |
| **7. Geospatial Intelligence** | Choropleth map in Data Explorer using Plotly (`px.choropleth`) mapping order count to destination country names. No latitude/longitude route tracing, no GIS distance calculations, no spatial indexing, no PostGIS support. Raw coordinates in DataCo are deliberately excluded due to data quality ambiguity. | **Weak** | **Prototype** |
| **8. Supply-Chain Digital Twin** | No graph representation of supply chain entities. Nodes (suppliers, tier-2 vendors, manufacturing plants, distribution hubs, transport lanes) are not modeled as relational or network graph entities. Records represent flat transactional order items. | **Missing** | **Prototype** |
| **9. Disruption Intelligence** | `src/context/` is an empty package. Zero live external feeds for weather (NOAA/OpenWeather), maritime transit (AIS), flight tracking, seismic activity, or port congestion. Risk is strictly inferred from historical transactional attributes. | **Missing** | **Prototype** |
| **10. Predictive Capabilities** | `src/risk/train.py` implements a leak-free Random Forest classifier (`v1.0-milestone3`) on 9 planning-time features. Chronological 80/20 train/test split (144,415 train rows, 36,104 test rows). ROC-AUC = 0.741, F1 = 0.660. Ablation studies prove `Shipping Mode` contributes ~90% of model discriminative power. Strictly forbids leaky features (`Days for shipping (real)`, `Delivery Status`). | **Strong** | **Functional MVP** |
| **11. Scenario Simulation** | `dashboard/pages/2_Scenario_Lab.py` enables interactive parameter tuning (`Shipping Mode`, `Quantity`, `Price`, `Discount Rate`, `Market`). Runs real-time inference via `predict_risk()` and calculates delta percentage points against baseline. Clearly labelled as model sensitivity, avoiding invalid causal claims. | **Moderate** | **Early MVP** |
| **12. Recovery Optimization** | No prescriptive solver or optimization engine. ASTRA displays historical shipping mode late-rates (e.g. Standard Class: 38.1%, Second Class: 76.6%, First Class: 95.3%), but does not solve for multi-criteria recovery (balancing freight cost, air capacity, transit time, and customer SLA). | **Missing** | **Prototype** |
| **13. Decision Intelligence** | Explicit human review gate in Scenario Lab (`Accept Alternative Plan`, `Reject / Retain Baseline`, `Escalate for Senior Review`). Captures decision, reviewer note, timestamp, and probability deltas. Immutably appends records to `logs/human_reviews.jsonl` with CSV download capability. Enforces zero autonomous execution. | **Strong** | **Functional MVP** |
| **14. Testing & Reliability** | 62 passing unit and integration tests in `tests/` covering configuration, loaders, schema validation, chronological splits, model serialization, baseline rules, chart theme, and demo contracts. `scripts/demo_smoke_test.py` validates 17 operational runtime requirements. | **Strong** | **Advanced MVP** |
| **15. Deployment & Scalability** | Single-node execution via `streamlit run`. Session state held in memory. State is ephemeral per browser session (except JSONL audit log). Not containerized (no Dockerfile), no Kubernetes manifests, no CI/CD pipeline, no horizontal scaling architecture. | **Weak** | **Early MVP** |

---

## 3. Overall Maturity Rating

$$\mathbf{ASTRA\ Maturity:\ Functional\ MVP\ (Stage\ 2.5\ /\ 6.0)}$$

### Assessment Justification
- **Why it is above "Prototype":** ASTRA has moved far beyond a throwaway proof-of-concept. It possesses an audited, leak-free ML training pipeline, chronological validation on 180,519 records, 62 automated regression tests, robust defensive data ingestion, an interactive 4-page enterprise UI, and strict ethical governance boundaries preventing autonomous execution.
- **Why it is below "Production-Ready":** It lacks enterprise infrastructure: no database, no multi-user authentication/RBAC, no headless REST APIs, no external disruption data feeds, no multi-echelon network graph, and no automated recovery optimization.

---

## 4. Key Strengths & Technical Weaknesses

### Top 3 Strongest Components
1. **Target-Leakage & Prediction Contract Integrity (`src/risk/train.py`, `docs/prediction_contract.md`):**
   Exemplary ML engineering practice. Banned post-outcome fields (`Days for shipping (real)`, `shipping date (DateOrders)`, `Delivery Status`) are hard-coded into `FORBIDDEN_FEATURES` and raise loud runtime errors if introduced. The chronological split (80/20 by date) guarantees real-world temporal validity.
2. **Transparent, Evidence-Grounded Decision Governance (`dashboard/pages/2_Scenario_Lab.py`, `3_Governance.py`):**
   The platform strictly enforces the **Human-in-the-Loop** boundary. What-if parameter shifts are explicitly documented as mathematical model sensitivity rather than unsupported causal claims. Reviews are captured with immutable timestamps into an audit ledger.
3. **Rigorous Test & Ingestion Harness (`tests/`, `src/data/`):**
   100% test pass rate across 62 tests. Defensive CSV loading with encoding detection, comprehensive schema validation reporting errors, warnings, and info without unhandled exceptions.

### Top 3 Critical Technical Weaknesses
1. **Lack of Relational & Geospatial Persistence Layer:**
   Currently, every page reload and session relies on reading flat CSVs or keeping in-memory DataFrames. The application has no database (PostgreSQL/PostGIS) to manage multi-echelon supply chain entities, carrier contracts, inventory levels, or historical disruption logs.
2. **Absence of Headless API & Event Processing Architecture:**
   The entire backend is coupled directly to Streamlit’s execution loop. External systems (TMS, WMS, ERP) cannot query ASTRA’s risk predictions via REST/gRPC, nor can ASTRA receive real-time disruption webhooks from external providers.
3. **Missing Resilience Engine (Disruption Feeds & Recovery Solvers):**
   ASTRA currently predicts delivery risk based purely on internal order attributes (shipping mode, price, market, category). It does not ingest external disruption telemetry (port strikes, hurricanes, canal blockages) and cannot automatically optimize alternative recovery options.
