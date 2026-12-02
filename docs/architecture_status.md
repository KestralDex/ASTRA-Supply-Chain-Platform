# ASTRA Architecture Status

Tracks every major module against the ASTRA production architecture. Statuses here reflect what has actually been built and verified in this repository.

| Module | ASTRA Role | Status | Notes |
|---|---|---|---|
| **Application Shell & Navigation** | Persistent 6-section sidebar + compact Governance icon | **IMPLEMENTED (Phase 1)** | `AppShell.tsx` + `DrawerContext.tsx` + `IntelligenceProvider`: Command Center, My Data (`/my-data`, alias `/explorer`), Market Discovery, Intelligence, Scenario Lab, Decision Center, compact Governance icon (`/governance`), `Ctrl+K` quick-jump, and `sessionStorage` workflow context. |
| **Operational / Delivery Risk Intelligence** | Predicts pre-dispatch late-delivery risk | **IMPLEMENTED** | RandomForest (`models/risk_random_forest_v1.joblib`) via `src/risk/train.py` and `POST /api/risk/predict`. |
| **My Data & Data Explorer** | Dataset catalog, quality, geospatial & cohort analytics | **PARTIALLY IMPLEMENTED** | `GET /api/eda/summary` and `GET /api/intelligence/catalog` expose 10 cataloged datasets across 7 categories with provenance/quality badges. Merchant CSV/Excel/JSON upload, column mapping, and duplicate checks are **PLANNED (Phase 2)**. |
| **Market Discovery (ASTRA Connect)** | External sources, business & market discovery | **PARTIALLY IMPLEMENTED** | Route `/market-discovery` displays connected benchmark/hazard feeds and offline external connectors honestly. Extensible connector framework, NL search, and enquiry drafts are **PLANNED (Phase 3)**. |
| **Intelligence Engine** | Combined internal + external entity & risk analysis | **PARTIALLY IMPLEMENTED** | Route `/intelligence` surfaces network bottlenecks, hazard alerts, and baseline risk with 1-click staging to Scenario Lab. Confidence-scored entity resolution (`ABC Metals Pvt Ltd` vs `Private Limited`) is **PLANNED (Phase 4)**. |
| **Digital Twin & Scenario Lab** | Multi-tier cascade simulation & HiGHS MILP recovery | **IMPLEMENTED / EVOLVING** | `SupplyChainTwin`, `CascadingEngine`, `RecoveryOptimizer` (`POST /api/simulation/cascade`), ReactFlow twin graph, GeoJSON hazard map, and scenario comparison. Market-aware commodity/lead-time shocks and DB persistence are **PLANNED (Phase 5)**. |
| **Decision Center** | Actionable recommendations & human approval gate | **PARTIALLY IMPLEMENTED** | Route `/decision-center` connects Scenario Lab recommendations to `POST /api/governance/approve` and `GET /api/governance/ledger` (`execution_performed=False`). Market Discovery enquiry handoff is **PLANNED (Phase 6)**. |
| **Security, Governance & Persistence** | Auth, RBAC, compliance matrix, audit ledger | **PARTIALLY IMPLEMENTED** | PBKDF2-HMAC-SHA256 + HMAC session cookies (`src/api/auth.py`), 20-control compliance matrix, EU AI Act & NIST RMF mappings. `sql/schema.sql` (PostgreSQL + PostGIS) is defined; runtime DB persistence & backend RBAC enforcement are **PLANNED (Phase 7)**. |

---

## User Experience (UX) Navigation & Workflow Tree

```text
ASTRA Entry
├── / (Landing Page — Direct Access Workspace, 12-Node Geodesic Hero)
├── /login & /signup (Optional PBKDF2 + HMAC Session Auth)
└── Workspace Shell (Persistent Sidebar + Top Breadcrumb/Context Bar + Ctrl+K Quick Jump)
    ├── Command Center (/command-center)
    │   ├── Delivery Risk Gauge & Pre-Dispatch Feature Explanations
    │   └── Risk Driver Detail Drawer
    ├── 01 My Data (/my-data, preserved alias /explorer)
    │   ├── 7-Category Dataset Catalogue & Provenance/Quality Badges
    │   ├── Geospatial Infrastructure & Hazard Map (Click-to-Filter & Stage)
    │   ├── Multi-Modal Analytics (Orders, Freight Benchmarks, GLEC CO2, Leakage)
    │   └── Dataset Metadata Slide-Over Drawer
    ├── 02 Market Discovery (/market-discovery)
    │   ├── External Market & Hazard Source Provenance Table
    │   └── ASTRA Connect Discovery Workspace (Phase 3)
    ├── 03 Intelligence (/intelligence)
    │   ├── Bottleneck & Hazard Exposure Diagnostics
    │   └── One-Click Entity Handoff → Scenario Lab
    ├── 04 Scenario Lab (/simulator)
    │   ├── Disruption Parameter Rail (8 Presets, Severity, Duration, Radius, Capacity, Buffer)
    │   ├── Interactive Digital Twin Graph (@xyflow/react) & Geospatial Map Toggle
    │   ├── Cascade Propagation, Before/After Table & HiGHS MILP Pareto Frontier
    │   └── Side-by-Side Scenario History Comparison
    ├── 05 Decision Center (/decision-center)
    │   ├── Latest Recommended Recovery Plan & Cost/Mitigation/Carbon Summary
    │   └── Human Approval Gate (execution_performed=False) & Audit Ledger
    └── [Compact Shield Icon] Governance & Settings (/governance)
        ├── Compliance Matrix (20 Controls), EU AI Act Annex III, NIST AI RMF
        └── Persistent Human Approval Audit Ledger
```

### Cross-Stage UX Flows
- **Primary Workflow**: `My Data → Market Discovery → Intelligence → Scenario Lab → Decision Center → Action & Monitoring`
- **Context Preservation**: `IntelligenceProvider` persists `workflowContext` (`selectedBusiness`, `selectedLocation`, `selectedProduct`, `selectedSupplierId`, `timeRange`), `activeDatasetIds`, `stagedEntity`, and `scenarioHistory` in `sessionStorage` across route transitions.
- **Non-Blocking States**: Every workspace provides explicit loading skeletons, retryable error banners, and empty-state CTAs, and never fabricates live external data when connectors are offline.
