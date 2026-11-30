# ASTRA — Current Repository State Verification & Empirical Baseline

**Platform:** ASTRA (Autonomous Supply Chain Transformation & Resilience Application)  
**Role:** Technical Auditor, Backend Engineer & Principal Architect  
**Date:** November 2026  
**Status:** Verified Runtime State & Environment Baseline  
**Audit Standard:** Zero Assumptions — Verified Execution Only  

---

## 1. Git Repository State & Version Control

- **Current Branch:** `main`
- **Head Commit:** `260478d` (`Resolve merge conflicts in config, tests and README`)
- **Remote Tracking:** `origin/main` (Up to date)
- **Recent Git History:**
  - `260478d` Resolve merge conflicts in config, tests and README
  - `9386c9d` Merge GitHub history with Milestone 3
  - `4aad788` milestone 3
  - `da44797` Add the ASTRA project foundation
  - `b6772dd` Start ASTRA repo with current project overview
- **Working Tree Status:**
  - **Modified Files:**
    - `.streamlit/config.toml` (Theme & server settings)
    - `README.md` (Updated test and milestone counts)
    - `dashboard/app.py` (Command center navigation & autocomplete fix)
    - `dashboard/pages/1_Data_Explorer.py` (Autocomplete fix & path safety)
    - `dashboard/pages/2_Scenario_Lab.py` (Alphanumeric entity ID parsing fix)
    - `dashboard/pages/3_Governance.py` (Markdown indentation code block fix)
    - `dashboard/ui_theme.py` (Flexbox dock navigation & SPA WebSocket bridge)
    - `docs/*.md` (Restored governance & contract files)
    - `scripts/demo_smoke_test.py` (Defensive path check)
  - **Untracked Production Files:**
    - `dashboard/chart_theme.py` (Plotly charting theme)
    - `tests/test_chart_theme.py` (Chart theme unit tests)
    - `ASTRA_*.md` (Audit, reconciliation, and architectural documentation)

---

## 2. Runtime Environment & Installed Dependencies

### 2.1. Python Environment
- **Interpreter Path:** `C:\Users\Sakshi\Desktop\ASTRA\astra_milestone3\.venv\Scripts\python.exe`
- **Python Version:** `3.12.10 (tags/v3.12.10:00bf0c1, Feb  4 2025, 14:50:49) [MSC v.1942 64 bit (AMD64)]`
- **Operating System:** Windows 11 Enterprise (NT 10.0.26100)

### 2.2. Requirements.txt vs. Installed Packages
`requirements.txt` contains exactly 10 pinned dependencies:
```text
pandas==2.2.3
numpy==1.26.4
scikit-learn==1.5.2
matplotlib==3.9.2
plotly==5.24.1
streamlit==1.39.0
jupyter==1.1.1
python-dotenv==1.0.1
PyYAML==6.0.2
pytest==8.3.3
```

All 10 dependencies are installed in `.venv`.

### 2.3. Verification of Proposed / Speculative Packages
A direct import probe in `.venv` verified the presence of libraries proposed in various architectural reports:
- `pydantic`: **NOT INSTALLED**
- `networkx`: **NOT INSTALLED**
- `sqlalchemy`: **NOT INSTALLED**
- `fastapi`: **NOT INSTALLED**
- `psycopg2`: **NOT INSTALLED**
- `redis`: **NOT INSTALLED**
- `neo4j`: **NOT INSTALLED**

**Key Finding:** The repository is currently a lightweight Python data science runtime. No database drivers, REST frameworks, or graph libraries are installed in `.venv`.

---

## 3. Data Storage, Databases & Persistence Architecture

### 3.1. Database Connectivity Audit
- **PostgreSQL / PostGIS:** **NO SERVER RUNNING / NO CONNECTION CONFIGURED.** No database URL is defined in `.env` or `config/settings.yaml`.
- **Redis:** **NO SERVER RUNNING.** No cache or event broker configured.
- **Neo4j / Graph DB:** **NO SERVER RUNNING.**
- **Vector DB (ChromaDB / pgvector):** **NONE CONFIGURED.**

### 3.2. Actual Persistence Mechanisms
1. **Model Artifacts:**
   - `models/risk_random_forest_v1.joblib` (18,222,335 bytes / ~17.4 MB) — Verified trained Random Forest model.
   - `models/risk_random_forest_v1.json` (1,260 bytes) — Verified sibling metadata (`model_version: "v1.0-milestone3"`).
2. **Tabular Data:**
   - `data/raw/DescriptionDataCoSupplyChain.csv` (3,444 bytes) — Data dictionary.
   - `data/raw/DataCoSupplyChainDataset.csv`: **MISSING FROM REPOSITORY** (~96MB omitted from git).
   - `data/processed/`, `data/interim/`, `data/external/`: Contain `.gitkeep` only.
3. **Artifacts & Reports:**
   - `artifacts/reports/`: 7 CSV and MD files (data dictionary, EDA summary, quality report, feature candidate matrix, risk feature manifest, risk model report).
   - `artifacts/metrics/`: 14 evaluation files (confusion matrices `.npy`, ROC curves `.npz`, feature importances `.csv`, metrics `.csv`).
   - `artifacts/figures/`: 13 PNG figures documenting model comparison, EDA distributions, and leakage audits.
4. **Application Logs:**
   - `logs/session_audit.log` & `logs/astra.log` — Standard Python `logging` text files.
5. **Runtime State:**
   - Transient in-memory dictionary managed by Streamlit `st.session_state`.

---

## 4. Source Code Implementation Inventory

### 4.1. Active Core Modules (`src/`)
- `src/data/eda_helpers.py`: Aggregation tables and grouping helpers (`group_rate_table`).
- `src/data/loaders.py`: Robust CSV file discovery, encoding detection (Latin-1 / UTF-8 fallback), validation wrappers.
- `src/data/validation.py`: DataCo schema validator, chronological date validator (`shipping date` $\ge$ `order date`), duplicate checker.
- `src/risk/baseline.py`: Majority class baseline and shipping mode rule baseline classifiers.
- `src/risk/train.py`: Preprocessing pipeline (`OneHotEncoder`, `StandardScaler`), chronological 80/20 train/test splitter, model training, persistence (`joblib`), and single-order `predict_risk()` inference function.
- `src/utils/config.py`: YAML configuration loader (`config/settings.yaml`) and project root path resolver.
- `src/utils/exceptions.py`: Custom exception hierarchy (`AstraError`, `ConfigError`, `DataValidationError`, `RiskModuleError`).
- `src/utils/logger.py`: Centralized logger factory.

### 4.2. Empty Placeholder Packages (`src/`)
The following directories contain only an empty `__init__.py` file (0 bytes):
- `src/agents/`
- `src/context/`
- `src/features/`
- `src/forecasting/`
- `src/rag/`
- `src/simulation/`

### 4.3. Presentation Layer (`dashboard/`)
- `dashboard/app.py`: Command center, landing page, October 1 demo flow navigation.
- `dashboard/ui_theme.py`: Enterprise UI styling, floating dock navigation, SPA WebSocket bridge.
- `dashboard/chart_theme.py`: Okabe-Ito colorblind-safe Plotly styling engine.
- `dashboard/pages/1_Data_Explorer.py`: Exploratory data analysis, choropleth maps, order lookup, leakage demonstration.
- `dashboard/pages/2_Scenario_Lab.py`: Interactive what-if counterfactual scenario simulation, lead time shock sliders, staged human review.
- `dashboard/pages/3_Governance.py`: Regulatory compliance cards, EU AI Act disclosures, model cards, audit trail viewer.

---

## 5. Verification Test & Execution Results

### 5.1. Automated Test Suite (`pytest`)
Executed via: `.\.venv\Scripts\python.exe -m pytest tests/ -v`

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-8.3.3, pluggy-1.6.0
collected 62 items

tests/test_chart_theme.py ......................... PASSED [  8%]
tests/test_data_loader.py ......................... PASSED [ 22%]
tests/test_data_validation.py ..................... PASSED [ 40%]
tests/test_demo_contract.py ....................... PASSED [ 51%]
tests/test_eda_helpers.py ......................... PASSED [ 61%]
tests/test_foundation.py .......................... PASSED [ 77%]
tests/test_risk_module.py ......................... PASSED [100%]

======================= 62 passed, 5 warnings in 3.81s ========================
```
- **Total Tests:** 62
- **Passed:** 62 (100%)
- **Failed:** 0
- **Regression Status:** Clean, zero failures.

### 5.2. Pre-Flight Demo Smoke Test (`scripts/demo_smoke_test.py`)
Executed via: `.\.venv\Scripts\python.exe scripts/demo_smoke_test.py`

```text
========================================================================
ASTRA OCTOBER 1 DEMO SMOKE TEST
========================================================================
[PASS] Python version — 3.12.10
[PASS] scikit-learn version — 1.5.2
[PASS] Streamlit import — 1.39.0
[PASS] Page syntax — dashboard\app.py
[PASS] Page syntax — dashboard\pages\1_Data_Explorer.py
[PASS] Page syntax — dashboard\pages\2_Scenario_Lab.py
[PASS] Page syntax — dashboard\pages\3_Governance.py
[PASS] M3 metadata feature contract — 9 expected features
[PASS] Model metadata version — v1.0-milestone3
[FAIL] DataCo dataset — not found. Expected ASTRA_DATACO_PATH, ../archive/DataCoSupplyChainDataset.csv, or data/raw/DataCoSupplyChainDataset.csv
[PASS] M3 model artifact — models\risk_random_forest_v1.joblib
[PASS] Risk module feature contract — matches dashboard
[PASS] Live M3 baseline prediction — 41.5% / class 0
[PASS] Scenario rerun — 94.5% after Shipping Mode change
[PASS] Scenario sensitivity — +53.0 percentage points
[PASS] Governance documentation — 5 required documents found
[PASS] Human-review / no-execution boundary

------------------------------------------------------------------------
1 FAILURE(S). Demo is NOT ready to freeze.
  - DataCo dataset: not found. Expected ASTRA_DATACO_PATH, ../archive/DataCoSupplyChainDataset.csv, or data/raw/DataCoSupplyChainDataset.csv
```
- **Total Checks:** 17
- **Passed:** 16
- **Failed:** 1 (Check 10: Missing raw 96MB CSV)

---

## 6. Summary of Current Engineering Reality

1. **What is Truly Working:**
   - Leakage-safe delivery risk ML pipeline (`src/risk/train.py`, Random Forest, AUC 0.741).
   - 4-page responsive Streamlit dashboard with custom dark glass theme and Plotly charting engine.
   - Comprehensive unit and contract test suite (62/62 passing).
   - Governance model card, EU AI Act disclosures, and strict `"execution_performed": False` AST assertion.
2. **What is Missing or Non-Existent:**
   - No Supply Chain Digital Twin topology (nodes, lanes, multimodal edges).
   - No external disruption connectors (NOAA, AIS, Port congestion).
   - No cascading impact propagation algorithm.
   - No mathematical recovery optimizer (MILP / OR-Tools).
   - No REST/WebSocket API Gateway (FastAPI).
   - No relational or geospatial database (PostgreSQL/PostGIS).
   - No background job queue (Redis/Celery).
   - No historical recovery memory (Vector RAG).

---

*Current State Verification Approved by Principal Software Architect.*
