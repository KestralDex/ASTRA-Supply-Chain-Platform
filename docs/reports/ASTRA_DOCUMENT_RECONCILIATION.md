# ASTRA — Cross-Document Reconciliation & Truth Matrix

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Principal Software Architect, Technical Auditor & Development Lead  
**Date:** November 2026  
**Status:** Canonical Reconciliation of Assessment Reports vs. Repository Evidence  

---

## 1. Executive Summary & Reconciliation Mandate

Eight strategic and architectural assessment documents have been generated across the project's lifecycle:
1. `ASTRA_PROJECT_AUDIT.md` (Initial baseline audit)
2. `ASTRA_PROJECT_MATURITY_AUDIT.md` (15-dimension maturity assessment)
3. `ASTRA_IMPLEMENTATION_STATUS.md` (Feature status inventory)
4. `ASTRA_DEBUGGING_REPORT.md` (Prioritized defect register)
5. `ASTRA_ARCHITECTURE_ASSESSMENT.md` (Target decoupled architecture)
6. `ASTRA_STRATEGIC_GAP_ANALYSIS.md` (Competitive gap analysis vs. project44/FourKites/Flexport)
7. `ASTRA_DEVELOPMENT_ROADMAP.md` (Progressive milestones M1–M8)
8. `ASTRA_API_INTEGRATION_PLAN.md` (Interface and event gateway specification)

This document establishes the single source of truth by comparing all claims against **verified code on disk, git history, and runtime execution**. Where documents diverge, this matrix details the conflicting assertions, presents the actual code evidence, and delivers the authoritative decision.

---

## 2. Master Document Reconciliation Matrix

| Topic / Domain | Document A Claim | Document B Claim | Actual Repository Evidence | Final Authoritative Decision |
|---|---|---|---|---|
| **Test Suite Pass Rate** | `ASTRA_PROJECT_AUDIT.md`: 61/62 tests passing (1 failure in `test_governance_documents_exist`). | `ASTRA_DEBUGGING_REPORT.md`: 62/62 tests passing (100% green). | `pytest tests/ -v` executes 62 tests and passes **62/62** in 3.81s. `docs/` files were restored in worktree. | **VERIFIED: 62/62 PASSING.** The 61/62 claim reflected an earlier snapshot where `docs/` was deleted in the working directory. |
| **Demo Smoke Test Status** | `ASTRA_PROJECT_AUDIT.md` & `ASTRA_IMPLEMENTATION_STATUS.md`: 16/17 passing. | `docs/final_freeze_checklist.md`: Assumes 100% pass for freeze readiness. | `python scripts/demo_smoke_test.py` passes 16 checks and fails check 10 (`DataCo dataset not found`). | **VERIFIED: 16/17 PASSING.** Check 10 fails because the 96MB raw CSV is not in git. Fallback sample must be provided. |
| **Milestone 1 Completion & Path Handling** | `ASTRA_PROJECT_MATURITY_AUDIT.md`: M1 completed and hardened. | `ASTRA_PROJECT_AUDIT.md`: Unhandled `PermissionError` on `candidate.is_file()` outside sandbox. | `scripts/demo_smoke_test.py#L69-L74` and `1_Data_Explorer.py#L198-L203` now wrap `.is_file()` in `try...except OSError`. | **VERIFIED: RESOLVED.** Path handling defect has been fixed. M1 baseline is verified stable. |
| **Milestone Sequencing (M2 Focus)** | `ASTRA_PROJECT_AUDIT.md` / Legacy docs: M2 was Demand Forecasting / RAG. | `ASTRA_DEVELOPMENT_ROADMAP.md`: M2 is Multi-Modal Digital Twin & Graph Topology. | Core product objective is **Supply Chain Resilience Intelligence** (CONNECT $\rightarrow$ UNDERSTAND $\rightarrow$ ANTICIPATE $\rightarrow$ SIMULATE $\rightarrow$ RECOVER). | **DECISION: M2 IS DIGITAL TWIN.** Standard e-commerce demand forecasting is secondary; topology and disruption propagation are the core differentiation. |
| **FastAPI Backend Implementation** | `ASTRA_API_INTEGRATION_PLAN.md`: Describes `/api/v1/...` REST & WS endpoints with active schemas. | `ASTRA_IMPLEMENTATION_STATUS.md`: Lists Headless REST API as **MISSING (0% implemented)**. | `src/api/` does not exist on disk. `fastapi` and `pydantic` are NOT installed in `.venv`. Requirements.txt has 10 packages. | **DECISION: SPECIFICATION ONLY.** The API document is an architectural blueprint. No REST API exists in the repo yet. |
| **Graph Module Package Location** | `ASTRA_DEVELOPMENT_ROADMAP.md`: Suggested `src/context/twin.py`. | `ASTRA_ARCHITECTURE_ASSESSMENT.md`: Suggested `src/simulation/` or `src/network/`. | `src/` has empty `src/context/` and `src/simulation/` packages. No graph module exists yet. | **DECISION: CANONICAL LOCATION IS `src/network/`.** Topology belongs in `src/network/`, external disruption signals in `src/context/`. |
| **Model Outputs & Metric Claims** | `ASTRA_API_INTEGRATION_PLAN.md`: Example responses include confidence intervals, financial VaR, SHAP attributions. | `src/risk/train.py` docstring: Explicitly forbids inventing thresholds; outputs only probability and binary class. | `models/risk_random_forest_v1.joblib` returns `(probability, class)`. No SHAP, CI, or financial calculations exist in the model. | **DECISION: UNVERIFIED EXAMPLES.** Mock payload values in documentation must not be confused with verified model capabilities. |
| **Governance & Autonomous Action Boundary** | `ASTRA_API_INTEGRATION_PLAN.md`: Mentions `execution_authorized: true` and automated outbound EDI dispatch. | `tests/test_demo_contract.py` & `dashboard/pages/2_Scenario_Lab.py`: Strictly assert `"execution_performed": False`. | `test_scenario_lab_keeps_human_review_and_no_execution_boundary()` asserts `"execution_performed": False` in AST. | **DECISION: ZERO AUTONOMOUS DISPATCH.** ASTRA never autonomously executes dispatches or modifies customer ERPs. All actions remain staged. |
| **Persistence & Database Status** | `ASTRA_ARCHITECTURE_ASSESSMENT.md`: References PostgreSQL, PostGIS, TimescaleDB, Neo4j, Redis, MinIO. | Repository disk inspection: Zero database servers, zero database drivers installed. | State is held in RAM (`st.session_state`), models in `.joblib`, metadata in `.json`, data in `.csv`/`.parquet`. | **DECISION: UNVERIFIED INFRASTRUCTURE.** The repo is currently purely file- and memory-based. Target DB is PostgreSQL/PostGIS only. |
| **Git Hygiene & Untracked Files** | `ASTRA_PROJECT_AUDIT.md`: Notes `dashboard/chart_theme.py` and `tests/test_chart_theme.py` are untracked. | `git status` shows both files remain untracked (`??`). | Files exist on disk and pass tests, but are not committed to Git. | **DECISION: TRACK IN GIT.** `chart_theme.py` and its test suite must be tracked to prevent fresh clone failures. |

---

## 3. Detailed Investigation of Specific Discrepancies

### 3.1. Discrepancy 1: Test Suite 62/62 vs. 61/62
- **Evidence:** `tests/test_demo_contract.py::test_governance_documents_exist` asserts the presence of 5 governance markdown files in `docs/`: `privacy_notice.md`, `prototype_terms.md`, `data_model_governance.md`, `accessibility_checklist.md`, `third_party_licensing_review.md`.
- **Finding:** In an earlier working tree state, `docs/` files were accidentally deleted, resulting in 1 test failure (61/62). In the current working tree, all 5 files exist. Re-executing `pytest tests/ -v` yields **62 passed in 3.81 seconds**.
- **Resolution:** The authoritative test pass count is **62/62 (100%)**.

### 3.2. Discrepancy 2: Smoke Test 16/17 Pass Rate
- **Evidence:** Running `.\.venv\Scripts\python.exe scripts/demo_smoke_test.py` executes 17 verification checks. Checks 1–9 and 11–17 output `[PASS]`. Check 10 outputs:
  ```text
  [FAIL] DataCo dataset — not found. Expected ASTRA_DATACO_PATH, ../archive/DataCoSupplyChainDataset.csv, or data/raw/DataCoSupplyChainDataset.csv
  ```
- **Finding:** The full raw DataCo dataset is ~96MB and is intentionally omitted from Git. Because `data/raw/` only contains `DescriptionDataCoSupplyChain.csv` and `.gitkeep`, the smoke test fails when run on fresh checkouts.
- **Resolution:** Provide a validated, sanitized 100-row sample dataset at `data/raw/DataCo_sample_100.csv` and update `find_dataco()` in `scripts/demo_smoke_test.py` to recognize it as a valid fallback, enabling 17/17 checks to pass in CI and local development.

### 3.3. Discrepancy 3: Milestone 1 Completion vs. Reported Path Bugs
- **Evidence:** `ASTRA_PROJECT_AUDIT.md` reported crashes from calling `candidate.is_file()` outside sandbox boundaries without `try...except OSError`.
- **Finding:** Code inspection of `scripts/demo_smoke_test.py` (lines 69–74) and `dashboard/pages/1_Data_Explorer.py` (lines 198–203) confirms that `.resolve()` and `.is_file()` are now wrapped in `try...except OSError: continue`.
- **Resolution:** This bug has been verified as **RESOLVED**.

### 3.4. Discrepancy 4: M2 Sequencing (Digital Twin vs. Demand Forecasting)
- **Evidence:** Early project sketches contemplated demand forecasting and RAG as early milestones. However, ASTRA's strategic mandate is **Supply Chain Resilience Intelligence**.
- **Finding:** Generic sales demand forecasting does not address disruptions, port closures, or cascading logistics failures. A resilience platform cannot calculate cascading impacts or simulate what-if scenarios without a **Supply Chain Digital Twin topology** (nodes, lanes, multimodal edges).
- **Resolution:** **Milestone 2 is canonically established as the Supply Chain Digital Twin & Graph Topology**.

### 3.5. Discrepancy 5: FastAPI Specification vs. Reality
- **Evidence:** `ASTRA_API_INTEGRATION_PLAN.md` presented detailed REST route definitions. However, `requirements.txt` contains only 10 packages (pandas, numpy, scikit-learn, matplotlib, plotly, streamlit, jupyter, python-dotenv, PyYAML, pytest).
- **Finding:** Neither `fastapi` nor `pydantic` nor `uvicorn` are installed in `.venv`. No API files exist under `src/`.
- **Resolution:** The API integration plan must be classified strictly as an **Architecture Interface Blueprint**. The implementation of REST endpoints is scheduled for Milestone 6 (or as modular backend services in Phase 5/6).

### 3.6. Discrepancy 6: Canonical Package Architecture
- **Evidence:** Previous reports referenced graph code in `src/context/twin.py`, `src/simulation/`, or `src/models/`.
- **Finding:** Arbitrary package naming causes circular dependencies and architectural confusion.
- **Resolution:** The canonical package structure is formally designated:
  - `src/network/` — Digital twin topology, nodes, edges, network algorithms.
  - `src/context/` — External disruption signals, weather, port congestion events.
  - `src/data/` — Data ingestion, loaders, schema validation, connectors.
  - `src/risk/` — Machine learning predictive risk models (maintaining `src/risk/train.py`).
  - `src/simulation/` — Cascading impact propagation and counterfactual simulation.
  - `src/optimization/` — Prescriptive recovery strategy solvers.
  - `src/governance/` — Human review ledger, audit trail, approval workflows.
  - `src/api/` — FastAPI routes and schemas.
  - `src/utils/` — Config, logging, custom exceptions.

### 3.7. Discrepancy 7: Fabricated Metrics vs. Verified Model Contract
- **Evidence:** Documentation examples contained values such as `"confidence_interval": [0.72, 0.85]`, `"impacted_active_value_usd": 12450000.0`.
- **Finding:** The trained Random Forest model (`models/risk_random_forest_v1.joblib`) strictly implements:
  ```python
  @dataclass
  class RiskPrediction:
      late_delivery_probability: float
      predicted_class: int
      model_version: str
  ```
  It has no feature attribution output, confidence intervals, or financial VaR logic.
- **Resolution:** All documentation must clearly distinguish between **verified production outputs** and **illustrative mock payloads**.

### 3.8. Discrepancy 8: Autonomous Dispatch vs. Human-in-the-Loop Boundary
- **Evidence:** `ASTRA_API_INTEGRATION_PLAN.md` mentioned automated outbound EDI 204 dispatches and `"execution_authorized": true`.
- **Finding:** ASTRA operates under a strict safety boundary: **Zero Autonomous Execution**. Unit tests (`tests/test_demo_contract.py`) enforce that `"execution_performed": False` is hardcoded into the review workflow. ASTRA never directly dispatches loads, places purchase orders, or mutates external customer ERPs.
- **Resolution:** The API specification and governance engine must enforce:
  - Recommendations are strictly `STAGED_FOR_APPROVAL`.
  - When approved by a human planner, the status becomes `APPROVED_BY_HUMAN`.
  - Any external export is an **advisory payload** downloaded or retrieved by the human operator, never an unmonitored automated write.

---

*Reconciliation Approved by Principal Software Architect & Technical Lead.*
