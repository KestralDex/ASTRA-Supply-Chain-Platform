# ASTRA Project Audit & Architectural Assessment
**Autonomous Supply Chain Transformation, Resilience & Adaptive Intelligence Platform**  
**Role:** Senior Software Architect & Codebase Auditor  
**Audit Date:** November 2026 (Assessment of Milestone 3 State)  
**Workspace:** `C:\Users\Sakshi\Desktop\ASTRA\astra_milestone3`  
**Git Branch:** `main` (commit `260478d`)  

---

## Executive Summary

ASTRA is a final-year B.E. AIML major project designed as a research decision-support prototype for supply chain intelligence. Its core paradigm is **human-in-the-loop decision support**: detecting risk signals, analyzing them, running what-if scenario simulations, and recording human reviews—explicitly **excluding** autonomous operational execution (it does not place orders, re-route shipments, contact suppliers, or alter enterprise databases).

The codebase currently represents the completion of **Milestones 0, 1, 2, and 3**, accompanied by a functioning **Streamlit Command Center** prototype developed for demonstration and viva defense:
- **Milestone 0 (Foundation):** Environment, logging, centralized YAML configuration, custom exceptions, folder scaffolding.
- **Milestone 1 (Data Ingestion & Validation):** Ingestion of the 180,519-row DataCo supply chain dataset, schema validation, data quality profiling, missing value and duplicate analysis.
- **Milestone 2 (Exploratory Data Analysis & Prediction Contract):** Exhaustive 53-column audit, strict prediction-time contract (order planning time), identification and proof of target leakage (`Days for shipping (real)` and `shipping date (DateOrders)`), and collinearity proof (`Shipping Mode` vs. `Days for shipment (scheduled)`).
- **Milestone 3 (Operational / Delivery Risk Intelligence):** Chronological 80/20 train/test split, 9 legitimate features (6 categorical, 3 numerical), baseline models (majority class and rule baseline), training of 4 ML algorithms (Logistic Regression, Decision Tree, Random Forest, HistGradientBoosting), ablation study, and serialization of a trained Random Forest pipeline (`models/risk_random_forest_v1.joblib`, ROC-AUC 0.741, F1 0.660).
- **Interactive UI Demonstration:** A 4-view Streamlit dashboard comprising Command Center (`app.py`), Data Explorer (`pages/1_Data_Explorer.py`), Scenario Lab (`pages/2_Scenario_Lab.py`), and Governance & Security (`pages/3_Governance.py`).

**Key Audit Findings:**
1. **Critical Test Failure & Working Tree Regression:** All 13 governance and contract markdown files in `docs/` were deleted in the working directory (though preserved in Git history), causing `tests/test_demo_contract.py::test_governance_documents_exist` to fail (61 of 62 tests passing).
2. **Defensive Path Handling Bug:** In `scripts/demo_smoke_test.py` and `dashboard/pages/1_Data_Explorer.py`, `candidate.is_file()` is called outside a `try...except OSError` block, causing an unhandled `PermissionError: [WinError 5] Access is denied` when checking candidate paths outside the workspace sandbox.
3. **Data Dependency on External Archive:** The 96MB raw dataset `DataCoSupplyChainDataset.csv` is not present within `data/raw/` in the repository and relies on an external sibling folder `../archive/` or the `ASTRA_DATACO_PATH` environment variable.
4. **Architectural Gap vs. Synopsis:** Six planned modules (`agents`, `context`, `features`, `forecasting`, `rag`, `simulation`) exist solely as empty directory stubs with empty `__init__.py` files. The project is currently a validated delivery-risk ML pipeline and dashboard, not yet a multi-agent, RAG-grounded system.

---

## 1. Project Understanding

### 1.1 Stated Purpose & Operating Boundaries
ASTRA addresses delivery disruption and operational fragility in supply chains. Traditional supply chain systems either rely on reactive manual heuristics or black-box automations that lack traceability. ASTRA formulates delivery risk as a **pre-shipment prediction problem**: at the moment an order is placed and its shipping mode is selected, what is the probability that the order will experience late delivery?

```
[Customer Order Placed] 
         │
         ▼
[Prediction Moment: Shipping Mode Planned]
         │
         ▼
[Legitimate Feature Extraction (9 Features)] ─── (NO outcome/post-shipment data)
         │
         ▼
[M3 Risk Engine (Random Forest Pipeline)]
         │
         ▼
[Late Delivery Probability & Predicted Class]
         │
         ▼
[What-If Simulation (Scenario Lab)] ─────────── (Sensitivity Analysis, NOT Causal Proof)
         │
         ▼
[Human-in-the-Loop Review] ──────────────────── (Accept / Further Review / Reject)
         │
         ▼
[NO Autonomous Execution] ───────────────────── (Zero external system modifications)
```

### 1.2 Target Architecture vs. Implemented Architecture
The long-term vision spans 12 milestones:
```mermaid
flowchart TD
    subgraph Phase1["Implemented Core (Milestones 0 - 3)"]
        D1["DataCo Supply Chain Data\n(180,519 rows, 53 cols)"] --> VAL["Schema Validation & Loader\n(src/data/loaders.py, validation.py)"]
        VAL --> PREP["ColumnTransformer Pipeline\n(OneHotEncoder + StandardScaler)"]
        PREP --> RF["Random Forest Classifier\n(v1.0-milestone3)"]
        RF --> DASH["Streamlit Command Center\n(app.py, Data Explorer, Scenario Lab)"]
        DASH --> HIR["Human Review Logger\n(Session-Local)"]
    end

    subgraph Phase2["Planned Future Modules (Milestones 4 - 12)"]
        M5["M5 Demand Dataset"] -.-> DI["Demand Intelligence\n(src/forecasting/)"]
        EXT["Weather / News APIs"] -.-> DIS["Disruption Intelligence\n(src/context/)"]
        DOCS["Supply Chain SOPs / Docs"] -.-> RAG["RAG Evidence Layer\n(src/rag/)"]
        LLM["LLM Reasoning Layer"] -.-> REC["Evidence-Grounded Recommendations"]
        AGENTS["Multi-Agent Layer\n(src/agents/)"] -.-> COORD["Agent Coordination"]
        SIM["Multi-Echelon Network Sim\n(src/simulation/)"] -.-> NETSIM["Disruption Impact Simulation"]
    end
```

### 1.3 Key Architectural Decisions Verified in Code
1. **Prediction Moment Definition (`docs/prediction_contract.md`, `src/risk/train.py`):** Fixed strictly at order-planning time. Features available only after shipment (`Days for shipping (real)`, `shipping date (DateOrders)`, `Delivery Status`) are strictly banned by `FORBIDDEN_FEATURES` and raise `RiskModuleError` at import and train time.
2. **Chronological Splitting (`src/risk/train.py#L104-L140`):** Rejects random k-fold or train-test splits. The earliest 80% of orders (2015-01-01 to 2017-08-06, 144,415 rows) form the training set; the final 20% (2017-08-06 to 2018-01-31, 36,104 rows) form the holdout test set, modeling real-world temporal deployment.
3. **Collinearity Resolution (`artifacts/reports/dataco_eda_summary.md`):** `Shipping Mode` and `Days for shipment (scheduled)` are 100% collinear in DataCo (`Same Day` = 0, `First Class` = 1, `Second Class` = 2, `Standard Class` = 4). The team retained `Shipping Mode` for business interpretability and discarded `Days for shipment (scheduled)` to avoid redundant feature weighting.
4. **Privacy-Preserving Exclusions (`artifacts/reports/risk_feature_manifest.csv`):** All direct PII (`Customer Fname`, `Lname`, `Email`, `Password`, `Street`) and ambiguous store/customer geolocation columns (`Latitude`, `Longitude`, `Customer City`, `Customer State`, `Customer Zipcode`) are excluded from model training and dashboard previews.

---

## 2. Comprehensive File Inventory

| Path | Category | Lines / Size | Role / Content |
|---|---|---|---|
| `.env.example` | Config | 6 lines | Template for optional future API keys (`LLM_API_KEY`, `WEATHER_API_KEY`). |
| `.gitignore` | Config | 37 lines | Excludes environments, `.env`, datasets in `data/*`, models, logs, and caches. |
| `.streamlit/config.toml` | Config | 13 lines | UI theme configuration (palette, headless mode, usage stats disabled). |
| `README.md` | Documentation | 63 lines | Overview of project scope, milestone status, setup guide, and safety boundary. |
| `requirements.txt` | Dependencies | 10 lines | Strict pinned dependencies: pandas 2.2.3, numpy 1.26.4, scikit-learn 1.5.2, matplotlib 3.9.2, plotly 5.24.1, streamlit 1.39.0, jupyter 1.1.1, python-dotenv 1.0.1, PyYAML 6.0.2, pytest 8.3.3. |
| `config/settings.yaml` | Config | 25 lines | Centralized configuration for project metadata, paths, logging level, random seed (42). |
| `src/__init__.py` | Source | 0 lines | Package root initializer. |
| `src/utils/config.py` | Source | 98 lines | Safe YAML loading, path resolution (`resolve_path`), schema validation (`REQUIRED_SECTIONS`). |
| `src/utils/logger.py` | Source | 76 lines | Central logging configuration (`logs/astra.log` and console stream handler). |
| `src/utils/exceptions.py` | Source | 29 lines | Custom exception hierarchy: `AstraError` -> `ConfigError`, `DataValidationError`. |
| `src/data/loaders.py` | Source | 175 lines | Defensive CSV loader (`load_csv`) with encoding fallback (`utf-8` -> `latin-1`), pre-read checks, and `file_discovery_report`. |
| `src/data/validation.py` | Source | 177 lines | Validation rules (`validate_dataco_schema`, empty dataframe, duplicate columns, shipping date before order date). |
| `src/data/eda_helpers.py` | Source | 69 lines | Observational rate table aggregator (`group_rate_table`) with sample size warning threshold. |
| `src/risk/baseline.py` | Source | 65 lines | Baseline classifiers: `MajorityClassBaseline` and `ShippingModeRuleBaseline`. |
| `src/risk/train.py` | Source | 282 lines | Complete M3 training pipeline, leakage assertions (`_assert_no_forbidden_features`), chronological split, model evaluation, `predict_risk`, model artifact load/save. |
| `src/agents/__init__.py` | Source (Stub) | 0 lines | Scaffolding for planned multi-agent decision layer. |
| `src/context/__init__.py` | Source (Stub) | 0 lines | Scaffolding for planned external disruption intelligence (weather/news). |
| `src/features/__init__.py` | Source (Stub) | 0 lines | Scaffolding for advanced feature engineering. |
| `src/forecasting/__init__.py` | Source (Stub) | 0 lines | Scaffolding for planned M5 demand forecasting. |
| `src/rag/__init__.py` | Source (Stub) | 0 lines | Scaffolding for planned RAG evidence retrieval. |
| `src/simulation/__init__.py` | Source (Stub) | 0 lines | Scaffolding for planned multi-echelon network simulation. |
| `dashboard/app.py` | Dashboard | 895 lines | Main Streamlit Command Center: system health checks, KPI cards, interactive manual risk scorer, session state handoffs. |
| `dashboard/ui_theme.py` | Dashboard | 859 lines | Enterprise CSS theme: responsive navigation, cards, alerts, typography, color constants. |
| `dashboard/chart_theme.py` | Dashboard (Untracked) | 462 lines | Plotly charting theme: Okabe-Ito colorways, direct bar styling, line styling, donut styling. |
| `dashboard/pages/1_Data_Explorer.py` | Dashboard | 1,389 lines | Interactive DataCo Explorer: global filters, 4 analytical tabs, Order Inspector with live M3 scoring. |
| `dashboard/pages/2_Scenario_Lab.py` | Dashboard | 727 lines | What-if simulation page: reruns M3 model on altered inputs, computes delta pp, human review radio & notes. |
| `dashboard/pages/3_Governance.py` | Dashboard | 121 lines | Research prototype governance matrix, security controls disclosure, human review boundary. |
| `models/risk_random_forest_v1.joblib` | Model Artifact | 18.2 MB | Serialized trained pipeline (ColumnTransformer + RandomForestClassifier). |
| `models/risk_random_forest_v1.json` | Model Artifact | 36 lines | Sibling model metadata: timestamp, training dataset, features, test metrics, known limitations. |
| `notebooks/01_data_exploration.ipynb` | Notebook | 31 cells | Milestone 1 execution: DataCo ingestion, missing values, duplicates, column classification. |
| `notebooks/02_eda.ipynb` | Notebook | 38 cells | Milestone 2 execution: Univariate/bivariate analysis, target distribution, leakage demonstration, collinearity proof. |
| `notebooks/03_risk_model.ipynb` | Notebook | 40 cells | Milestone 3 execution: Model training, evaluation, comparison table, explainability, ablation experiment. |
| `scripts/create_demo_backup.py` | Script | 103 lines | Backup generator: creates timestamped zip with SHA256 file manifest excluding raw data. |
| `scripts/demo_smoke_test.py` | Script | 325 lines | Pre-flight smoke test verifying dependencies, page syntax, model contract, and live prediction. |
| `scripts/run_demo_checks.ps1` | Script | 27 lines | Orchestration script running smoke test and pytest suite sequentially. |
| `tests/test_foundation.py` | Tests | 127 lines | 10 tests verifying config loading, path resolution, logging to file, custom exceptions, folder existence. |
| `tests/test_data_loader.py` | Tests | 111 lines | 9 tests verifying safe CSV loading, error handling for missing/empty/corrupted files, encoding fallback. |
| `tests/test_data_validation.py` | Tests | 117 lines | 11 tests verifying DataCo schema checks, missing required columns, duplicate rows, chronological dates. |
| `tests/test_eda_helpers.py` | Tests | 63 lines | 6 tests verifying `group_rate_table` aggregations, sorting, sample size flags, and error checks. |
| `tests/test_risk_module.py` | Tests | 179 lines | 13 tests verifying forbidden feature rejection, chronological split, train/eval pipeline, unseen category handling, model serialization. |
| `tests/test_demo_contract.py` | Tests | 101 lines | 7 tests verifying page syntax, M3 artifact existence, metadata contract matching, human review boundary, governance documents. |
| `tests/test_chart_theme.py` | Tests (Untracked) | 95 lines | 5 tests verifying Plotly template registration, period label formatting, bar/line/donut styling functions. |
| `artifacts/reports/*` | Artifacts | 7 files | Data dictionary, quality report, schema summary, EDA summary, candidate matrix, feature manifest, risk model report. |
| `artifacts/figures/*` | Artifacts | 13 PNGs | Figures 01 through 13 covering EDA distributions, ROC curves, confusion matrices, feature importances. |
| `artifacts/metrics/*` | Artifacts | 14 files | Confusion matrices (.npy), ROC arrays (.npz), coefficients, importances, experiment CSVs. |
| `docs/*` (In Git HEAD, Deleted in Worktree) | Documentation | 13 files | Prediction contract, error log, architecture status, demo fallback plan, viva sheet, governance notices. |

---

## 3. Current Implementation Status

### 3.1 Completed Features
- **Centralized Infrastructure:** Safe YAML configuration loader, custom exception hierarchy, and synchronized console/file logging.
- **Defensive Data Ingestion:** Encoding detection (`utf-8` with fallback to `latin-1`), comprehensive pre-read validation preventing pandas C-engine crashes.
- **Data Validation & Quality Profiling:** Validation of required columns, non-empty datasets, unique columns, duplicate rows, and date order consistency.
- **Target Leakage Auditing:** Mathematical demonstration of leakage in `Days for shipping (real)` (97.55% match with target) and programmatic enforcement preventing post-outcome features from entering model pipelines.
- **M3 Machine Learning Pipeline:**
  - 9 legitimate features: `Shipping Mode`, `Type`, `Market`, `Customer Segment`, `Category Name`, `Department Name` (One-Hot Encoded); `Order Item Quantity`, `Order Item Product Price`, `Order Item Discount Rate` (Standard Scaled).
  - Train/Test Split: Chronological split (80% train / 20% test).
  - Tested Algorithms: Majority Class Baseline, Shipping-Mode Rule Baseline, Logistic Regression, Decision Tree, Random Forest, HistGradientBoosting.
  - Candidate Selected: Random Forest (`n_estimators=200`, `max_depth=10`, ROC-AUC 0.7412, F1 0.6595, Accuracy 69.19%).
- **Streamlit Command Center & Pages:**
  - `app.py`: High-level operational KPIs, system readiness status, interactive manual risk scoring widget.
  - `1_Data_Explorer.py`: Multi-tab analytical breakdown (Delivery outcomes, Geography, Products, Temporal trends) and an Order Inspector with live M3 scoring.
  - `2_Scenario_Lab.py`: What-if simulation adjusting planning inputs, computing delta probability points, with mandatory human review logging.
  - `3_Governance.py`: Structured compliance status matrix, security boundaries, and research limitations disclosure.
- **Automated Test Suite:** 62 unit and contract tests across 7 test modules.

### 3.2 Partially Completed Features
- **Chart Theming Standardization:** `dashboard/chart_theme.py` was introduced and wired into `1_Data_Explorer.py`, but `app.py` and `2_Scenario_Lab.py` still use legacy `style_figure()` implementations.
- **DataCo Access Architecture:** `find_dataco()` and `resolve_dataset_path()` look for environment variables and fallback paths, but fail defensively when checking parent paths under permission restrictions.
- **Governance Audit Logging:** Human review decisions are captured in memory via `st.session_state["astra_review_record"]`, but are not persisted across browser refreshes or sessions.

### 3.3 Unimplemented Features (Stubs / Planned Only)
- **M5 Demand Intelligence (`src/forecasting/`):** No dataset ingested; no forecasting models (ARIMA, Prophet, LightGBM) built.
- **Disruption Intelligence (`src/context/`):** No weather or supply chain news API integrations.
- **Supplier Risk Intelligence:** Stated as data-dependent; no supplier dataset identified.
- **RAG Evidence Layer (`src/rag/`):** No vector database, document chunking, or embedding pipeline.
- **LLM Reasoning & Recommendation:** No natural language explanation or decision-grounding layer.
- **Multi-Agent Decision Layer (`src/agents/`):** Scaffolding exists, but no agent coordinator or specialized worker agents are implemented.
- **Multi-Echelon Simulation (`src/simulation/`):** Scenario Lab performs single-record input sensitivity reruns, not dynamic multi-echelon network supply-chain simulations.

---

## 4. Requirements Gap Analysis

| Stated Objective / Target Capability | Documented Requirement / Synopsis Specification | Actual Codebase State | Gap Classification | Impact |
|---|---|---|---|---|
| **Delivery Risk Prediction** | Predict late delivery at order-planning time without data leakage | Fully implemented in `src/risk/train.py` using 9 features; Random Forest model saved with metadata | **Fully Met** | Solid foundational ML layer |
| **Data Ingestion & Integrity** | Validate DataCo schema and prevent invalid data entry | Fully implemented in `src/data/loaders.py` and `validation.py` | **Fully Met** | Robust defensive loading |
| **Decision Support Dashboard** | Interactive exploration, risk prediction, what-if simulation, governance | Implemented in `dashboard/` with 4 multi-page Streamlit views | **Fully Met (for M3)** | Excellent demo interface |
| **Documentation & Compliance** | Maintain contract, governance, privacy, and error logs | Documented in `docs/` and tracked in Git, but deleted from worktree | **Regressed in Worktree** | Breaks 1 test; easily restored |
| **Dataset Portability** | Standalone repo operation without manual external setup | `DataCoSupplyChainDataset.csv` missing from `data/raw/`; relies on `../archive/` | **Partially Met** | Portability barrier on fresh clones |
| **Audit Trail Persistence** | Record human reviewer decisions for traceability | Stored only in Streamlit `session_state`; lost on reload | **Partially Met** | Incomplete auditability |
| **Demand Forecasting** | Forecast demand using M5 dataset | `src/forecasting/` is an empty package | **Unimplemented** | Major future milestone |
| **Disruption Intelligence** | Weather & external event context integration | `src/context/` is an empty package | **Unimplemented** | Major future milestone |
| **RAG Knowledge Retrieval** | Ground recommendations in supply chain SOPs / policies | `src/rag/` is an empty package | **Unimplemented** | Major future milestone |
| **Multi-Agent Coordination** | Autonomous agents debating/coordinating supply decisions | `src/agents/` is an empty package | **Unimplemented** | Major future milestone |
| **Network Simulation** | Simulate inventory propagation across echelons | Single-record input sensitivity only (`2_Scenario_Lab.py`) | **Partially Met (Re-scoped)** | Expected for M3; clearly disclosed |

---

## 5. Issues, Bugs, and Technical Debt

### 5.1 High-Severity Issues

#### Bug 1: Deletion of `docs/` Directory in Git Working Tree
- **Location:** `docs/` (affecting 13 files: `accessibility_checklist.md`, `architecture_status.md`, `data_model_governance.md`, `demo_fallback_plan.md`, `demo_regression_checklist.md`, `error_log.md`, `final_freeze_checklist.md`, `october1_demo_script.md`, `prediction_contract.md`, `privacy_notice.md`, `prototype_terms.md`, `third_party_licensing_review.md`, `viva_quick_sheet.md`).
- **Symptom:** Running pytest yields `FAILED tests/test_demo_contract.py::test_governance_documents_exist - AssertionError: Missing governance doc: privacy_notice.md`.
- **Root Cause:** Files were tracked in commit `4aad788` and deleted locally without committing.
- **Remediation:** Restore tracked files from Git HEAD (`git checkout HEAD -- docs/`).

#### Bug 2: Unhandled `PermissionError` During Dataset Path Discovery
- **Location:** `scripts/demo_smoke_test.py#L68-L76` and `dashboard/pages/1_Data_Explorer.py#L192-L201`.
- **Code Snippet:**
  ```python
  for candidate in candidates:
      try:
          resolved = candidate.resolve()
      except OSError:
          continue

      if resolved.is_file() and resolved.suffix.lower() == ".csv":  # <--- CRASHES HERE
          return resolved
  ```
- **Symptom:** Running `demo_smoke_test.py` terminates with:
  `PermissionError: [WinError 5] Access is denied: 'C:\\Users\\Sakshi\\Desktop\\ASTRA\\archive\\DataCoSupplyChainDataset.csv'`.
- **Root Cause:** When `candidate` points to a path outside the permitted sandbox or accessible OS folder, `candidate.resolve()` does not fail, but `resolved.is_file()` performs an `os.stat()` call that raises `PermissionError` (a subclass of `OSError`). Because lines 73-74 / 198-199 are outside the `try...except OSError` block, the exception is unhandled and halts execution instead of falling back to `data/raw/DataCoSupplyChainDataset.csv`.
- **Remediation:** Enclose both `resolve()` and `is_file()` within the `try...except OSError:` block:
  ```python
  for candidate in candidates:
      try:
          resolved = candidate.resolve()
          if resolved.is_file() and resolved.suffix.lower() == ".csv":
              return resolved
      except OSError:
          continue
  ```

### 5.2 Medium-Severity Issues & Technical Debt

#### Issue 3: Untracked Production Code in Git
- **Location:** `dashboard/chart_theme.py` and `tests/test_chart_theme.py`.
- **Risk:** `dashboard/pages/1_Data_Explorer.py` imports from `dashboard.chart_theme`. If another team member pulls the repository, `1_Data_Explorer.py` will crash with `ModuleNotFoundError: No module named 'dashboard.chart_theme'`.
- **Remediation:** Stage and commit `dashboard/chart_theme.py` and `tests/test_chart_theme.py`.

#### Issue 4: Inconsistent Chart Theming Architecture
- **Location:** `dashboard/pages/2_Scenario_Lab.py` and `dashboard/app.py`.
- **Details:** `dashboard/chart_theme.py` was introduced as a centralized visual system, but `Scenario_Lab.py` and `app.py` still define local `style_figure()` methods and manual Plotly layouts.
- **Remediation:** Migrate `Scenario_Lab.py` and `app.py` to use `dashboard.chart_theme`.

#### Issue 5: Ephemeral Human Review Records
- **Location:** `dashboard/pages/2_Scenario_Lab.py#L673-L691`.
- **Details:** When a reviewer clicks "Record Human Review", the data is stored in `st.session_state["astra_review_record"]`. If the browser tab is refreshed or reopened, all review records are lost.
- **Remediation:** Append reviews to a local audit log file (e.g. `logs/human_reviews.jsonl`) with ISO timestamps, order ID, baseline, scenario delta, and reviewer notes.

#### Issue 6: Memory Overhead in Preprocessing Pipeline
- **Location:** `src/risk/train.py#L97`.
- **Details:** `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` outputs a dense NumPy array (~80 columns x 180,519 rows = ~115 MB). While necessary for `HistGradientBoostingClassifier`, for Random Forest and Logistic Regression it increases training memory pressure.

### 5.3 Low-Severity / Documentation Issues
- **`README.md` Stale Progress Reference:** Line 43 states "The Milestone 2 review confirmed 36/36 tests passing," whereas Milestone 3 now has 62 tests.
- **Collinearity & Signal Concentration:** Feature importance analysis (`artifacts/metrics/rf_feature_importance.csv`) reveals that `Shipping Mode` features account for **>92% of model importance**. The ablation study confirms the full 9-feature model improves ROC-AUC over Shipping Mode alone by only **0.014** (0.741 vs 0.727). This is a known dataset limitation that must be transparently communicated in reports and defense presentations.

---

## 6. Recommended Improvements

| Priority | Area | Recommendation | Rationale | Expected Outcome |
|---|---|---|---|---|
| **P0 (Immediate)** | Repository Integrity | Restore deleted `docs/` from Git HEAD | Fixes failing `test_governance_documents_exist` | 100% test pass rate (62/62) |
| **P0 (Immediate)** | Robustness | Wrap `.is_file()` in `try...except OSError` in `demo_smoke_test.py` and `1_Data_Explorer.py` | Prevents crashes on inaccessible candidate paths | Bulletproof dataset discovery |
| **P0 (Immediate)** | Git Hygiene | Track `dashboard/chart_theme.py` and `tests/test_chart_theme.py` in Git | Prevents `ModuleNotFoundError` on fresh clones | Clean Git status |
| **P1 (Short-Term)** | UI Consistency | Refactor `app.py` and `2_Scenario_Lab.py` to use `dashboard.chart_theme` | Eliminates duplicated styling logic | Consistent enterprise UI styling across all 4 pages |
| **P1 (Short-Term)** | Auditability | Persist human review records to `logs/human_reviews.jsonl` | Closes the gap between stated governance and implementation | Session-persistent review audit trail |
| **P1 (Short-Term)** | Developer Experience | Generate a synthetic sample dataset (`data/raw/DataCo_sample_100.csv`) | Allows immediate local testing without needing the 96MB file | Instant cold-start capability |
| **P2 (Medium-Term)** | Documentation | Update `README.md` test counts (62 tests) and update viva notes | Reflects actual M3 state | Eliminates documentation drift |
| **P2 (Medium-Term)** | Performance | Provide model threshold tuning (e.g. optimal F1 threshold) alongside default 0.5 | Balances recall (currently 0.546) vs precision (0.833) | Configurable operational risk posture |
| **P3 (Future Milestones)** | Architecture | Implement Milestone 4 (M5 Demand Intelligence in `src/forecasting/`) | Advances project along the synopsis roadmap | Time-series forecasting capability |
| **P3 (Future Milestones)** | Architecture | Implement Milestone 7/8 (Context & RAG in `src/context/` and `src/rag/`) | Grounds decisions in domain policies | Evidence-backed recommendations |

---

## 7. Immediate Capabilities (Safe Immediate Implementation)

The following modifications can be executed safely immediately without adding new third-party dependencies, breaking contracts, or disrupting existing functionality:

1. **Restore `docs/` from Git:**
   Command: `git checkout HEAD -- docs/`  
   *Result:* Instantly resolves the test failure in `test_governance_documents_exist`.
2. **Patch Path Discovery in `scripts/demo_smoke_test.py` and `dashboard/pages/1_Data_Explorer.py`:**
   Enclose `candidate.resolve()` and `candidate.is_file()` in the existing `try...except OSError` block.  
   *Result:* Resolves the `PermissionError` crash in `demo_smoke_test.py`.
3. **Stage Untracked Chart Theme Files:**
   Command: `git add dashboard/chart_theme.py tests/test_chart_theme.py`  
   *Result:* Ensures all working imports are committed to Git.
4. **Wire Chart Theme into `2_Scenario_Lab.py`:**
   Replace the local `style_figure()` helper with `dashboard.chart_theme.style_bar()`.  
   *Result:* Visual alignment across all dashboard pages.
5. **Add JSONL Review Persistence:**
   Add a 6-line file append in `dashboard/pages/2_Scenario_Lab.py` writing `review_record` to `logs/human_reviews.jsonl`.  
   *Result:* Audit trail persistence without requiring external database dependencies.

---

## 8. Implementation Roadmap

```mermaid
timeline
    title ASTRA Development Roadmap
    Phase 1 (Immediate / Freeze) : Restore docs/ : Fix candidate.is_file() : Commit chart_theme.py : 100% Tests Passing
    Phase 2 (Short-Term Hardening) : Human review JSONL persistence : Standardize Plotly themes : Create synthetic demo CSV sample : Update README metrics
    Phase 3 (Milestones 4 & 5) : Ingest M5 dataset : Time-series feature engineering : Demand forecasting models (ARIMA / LightGBM)
    Phase 4 (Milestones 7 & 8) : Weather & disruption connectors : Vector DB setup : SOP knowledge ingestion & RAG
    Phase 5 (Milestones 9 & 10) : LLM evidence reasoning : Multi-agent supervisor & worker agents : Human review escalation
```

### Phase 1: Stabilization & Demo Hardening (Immediate)
- **Task 1.1:** Restore `docs/` files from Git HEAD. *(Dependency: None)*
- **Task 1.2:** Defensive `OSError`/`PermissionError` handling in dataset discovery. *(Dependency: None)*
- **Task 1.3:** Git track `dashboard/chart_theme.py` and `tests/test_chart_theme.py`. *(Dependency: None)*
- **Task 1.4:** Re-run automated smoke test and full pytest suite to confirm **62/62 passing**. *(Dependency: 1.1, 1.2)*

### Phase 2: Usability & Audit Hardening (Short-Term: 1–2 Weeks)
- **Task 2.1:** Implement file-based JSONL audit trail for human reviews in Scenario Lab. *(Dependency: Phase 1)*
- **Task 2.2:** Unify charting in `app.py` and `Scenario_Lab.py` using `dashboard.chart_theme`. *(Dependency: Phase 1)*
- **Task 2.3:** Provide synthetic 100-row sample DataCo CSV in `data/raw/` for portable execution. *(Dependency: None)*
- **Task 2.4:** Synchronize documentation (`README.md`, `error_log.md`). *(Dependency: Phase 1)*

### Phase 3: Demand Intelligence (Milestones 4–5: 3–5 Weeks)
- **Task 3.1:** Ingest M5 Walmart hierarchical sales data into `data/raw/m5/`. *(Dependency: None)*
- **Task 3.2:** Build preprocessing and lag-feature extraction in `src/forecasting/`. *(Dependency: 3.1)*
- **Task 3.3:** Train baseline and gradient-boosted forecasting models; evaluate on holdout periods. *(Dependency: 3.2)*
- **Task 3.4:** Add "Demand Intelligence" tab to Streamlit Command Center. *(Dependency: 3.3)*

### Phase 4: Disruption & Knowledge RAG (Milestones 7–8: 4–6 Weeks)
- **Task 4.1:** Build weather and news signal client in `src/context/` with caching. *(Dependency: Phase 1)*
- **Task 4.2:** Create document ingestion pipeline for supply chain playbooks in `src/rag/`. *(Dependency: None)*
- **Task 4.3:** Implement local embeddings and vector retrieval for evidence generation. *(Dependency: 4.2)*

### Phase 5: Multi-Agent Decision Layer (Milestones 9–10: 4–6 Weeks)
- **Task 5.1:** Implement agent personas (Risk Agent, Inventory Agent, Procurement Agent) in `src/agents/`. *(Dependency: Phases 2, 3, 4)*
- **Task 5.2:** Build prompt orchestration grounding agent deliberations in RAG evidence and M3/M5 predictions. *(Dependency: 5.1)*
- **Task 5.3:** Connect multi-agent outputs to Command Center with explicit human approval checkpoints. *(Dependency: 5.2)*

---

## 9. Consolidated Clarifications & Questions for the User

1. **Working Tree Documentation Deletion:**
   - *Observation:* The entire `docs/` folder (13 files) was deleted in the uncommitted working directory, but exists in Git commit `260478d`.
   - *Question:* Was this deletion intentional (e.g. an attempted reorganization), or an accidental deletion during file cleanup? Should we restore `docs/` immediately to restore full test compliance?
2. **Raw Dataset Location & Packaging:**
   - *Observation:* `DataCoSupplyChainDataset.csv` is not in `data/raw/` and is being fetched from `C:\Users\Sakshi\Desktop\ASTRA\archive\DataCoSupplyChainDataset.csv`.
   - *Question:* Should we create a small, sanitized, 100-row synthetic sample inside `data/raw/` so the repository can run tests and render the dashboard out-of-the-box without requiring the external archive?
3. **Chart Theme Scope:**
   - *Observation:* `dashboard/chart_theme.py` has been applied to `1_Data_Explorer.py` with passing unit tests, but remains untracked in Git.
   - *Question:* Do you want `dashboard/chart_theme.py` staged and committed, and would you like us to apply this theme across `app.py` and `2_Scenario_Lab.py` for visual uniformity?
4. **Audit Trail Persistence:**
   - *Observation:* Human review decisions in Scenario Lab are session-local and reset on page reload.
   - *Question:* Would you like review decisions persisted to a local append-only JSONL file (`logs/human_reviews.jsonl`), or should it remain in-memory for academic presentation purposes?
5. **Next Milestone Priority:**
   - *Observation:* Milestones 0 to 3 are complete and stable.
   - *Question:* Following this audit and stabilization freeze, which milestone should be tackled next: Milestone 4 (M5 Demand Intelligence) or Milestone 7 (External Disruption Intelligence)?

---
*Report generated and validated by Senior Software Architect & Codebase Auditor against live workspace state.*
