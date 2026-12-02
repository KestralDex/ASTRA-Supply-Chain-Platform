# ASTRA — Phase 0 Architecture Assessment & Implementation Plan

## 1. Current Repository & Git State
- **Branch**: `main` at `ed9de0a` (`Revamp full-bleed celestial ASTRA landing page, direct workspace access, and UI theme polish`)
- **Frontend Stack**: Next.js `14.2.21` (App Router), React `18.3.1`, TypeScript `5.6.3`, Tailwind CSS `3.4.15`, `@xyflow/react`, `recharts`, `lucide-react`
- **Backend Stack**: FastAPI (`src/api/main.py`), Pydantic (`src/api/schemas.py`), scikit-learn `1.5.2`, pandas `2.2.3`, HiGHS MILP (`src/optimization/recovery.py`), `CascadingEngine` (`src/simulation/cascade.py`)

---

## 2. User Experience (UX) Navigation & Workflow Tree

```text
ASTRA Entry
├── / (Landing Page — Direct Access Workspace, 12-Node Geodesic Hero)
├── /login & /signup (Optional PBKDF2 + HMAC Session Auth)
└── Workspace Shell (Persistent Sidebar + Top Breadcrumb/Context Bar + Ctrl+K Quick Jump)
    ├── Command Center (/command-center)
    ├── 01 My Data (/my-data, preserved alias /explorer)
    │   ├── 7-Category Dataset Catalogue & Metadata Drawer
    │   ├── Geospatial Infrastructure & Hazard Map (Click-to-Stage → Scenario Lab)
    │   └── Multi-Modal Charts (Orders, Freight, GLEC CO2, Leakage)
    ├── 02 Market Discovery (/market-discovery) — External Feeds & Phase 3 ASTRA Connect
    ├── 03 Intelligence (/intelligence) — Bottlenecks, Exposure & Stage-to-Lab Handoff
    ├── 04 Scenario Lab (/simulator) — Digital Twin, Geo Map, Cascade + HiGHS MILP, Compare
    ├── 05 Decision Center (/decision-center) — Recommended Plan, Approval Gate & Ledger
    └── [Compact Shield Icon] Governance & Settings (/governance) — Compliance & Audit
```

- **Context Preservation**: `IntelligenceProvider` (`sessionStorage`) preserves `workflowContext`, `activeDatasetIds`, `stagedEntity`, and `scenarioHistory` across all 6 stages.
- **UX States**: Loading skeletons, retryable error banners, empty-state CTAs, and strict provenance labeling (`Real historical`, `Benchmark ref`, `Synthetic demo`, `Unavailable`).

---

## 3. Phased Implementation Plan

| Phase | Scope | Status / Key Deliverables |
| :--- | :--- | :--- |
| **Phase 1** | **Application Navigation Transformation** | **COMPLETED & VERIFIED (`14/14` routes)** — Persistent 6-section sidebar, compact Governance icon, breadcrumbs, `Ctrl+K` quick jump, shared workflow context, preserved `/explorer` alias, unified `#02050A` theme. |
| **Phase 2** | **My Data (Merchant Ingestion)** | Backend ingestion & validation endpoints (`/api/mydata/upload`, `/preview`, `/commit`, `/sources`, `/quality`) + frontend upload/mapping/validation/import-log workspace. |
| **Phase 3** | **Market Discovery (ASTRA Connect)** | Source connector registry, natural-language requirement parser, grounded business/market discovery search, provider profiles, saved businesses & enquiry drafts. |
| **Phase 4** | **Intelligence Engine** | Internal + external entity resolution with confidence & manual merge confirmation; deterministic supplier, inventory, logistics, market, and geographic intelligence reports. |
| **Phase 5** | **Scenario Lab Integration** | Market-aware shock inputs (price %, lead-time delta, multi-event, start date), saved reproducible scenario snapshots, Baseline vs A/B/C comparison. |
| **Phase 6** | **Decision Center** | Actionable recommendations with evidence, cost/risk, confidence, approval workflow, enquiry handoff to Market Discovery, separate approved/executed ledger. |
| **Phase 7** | **Production Hardening** | Backend RBAC & tenant isolation, persistent DB layer (`sql/schema.sql`), structured logging, full test suite, deployment readiness check. |
