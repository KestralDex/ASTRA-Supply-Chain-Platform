# ASTRA
**Autonomous Supply Chain Transformation, Resilience & Adaptive Intelligence Platform**

ASTRA is an enterprise-grade Supply Chain Resilience Intelligence Platform designed to monitor real-world disruptions, simulate cascading operational impacts across multi-modal networks, and optimize prescriptive recovery strategies with human-in-the-loop governance.

$$\text{CONNECT} \longrightarrow \text{UNDERSTAND} \longrightarrow \text{ANTICIPATE} \longrightarrow \text{SIMULATE} \longrightarrow \mathbf{\text{RECOVER}}$$

ASTRA operates strictly as an **advisory decision-support platform**: it does **not** autonomously place orders, reroute freight, or modify customer ERP systems (`execution_performed: False`).

---

## Current Progress & Verified Capabilities

- **Milestone 0 — Foundation & Configuration:** Complete (Paths, logging, defensive YAML configuration).
- **Milestone 1 — Data Ingestion & Memory Optimization:** Complete (DataCo ingestion, temporal validation, memory downcasting, missing file fallbacks).
- **Milestone 2 — Supply Chain Digital Twin & Spatial Data Foundation:** Complete (`src/network/models.py`, `src/network/twin.py`, PostGIS DDL `sql/schema.sql`, multi-modal Dijkstra shortest path with memoization).
- **Milestone 3 — Operational / Delivery Risk ML Engine:** Complete (Zero-leakage Random Forest pipeline, ROC-AUC 0.741, calibrated probabilities, single-order inference).
- **Milestone 4 — Cascading Disruption Propagation Engine:** Complete (`src/simulation/cascade.py`, multi-echelon delay propagation, days-of-inventory stockout forecasting, deduplicated financial exposure).
- **Milestone 5 — Prescriptive Recovery Strategy Optimizer (HiGHS MILP):** Complete (`src/optimization/`, multi-objective Cost vs. Speed vs. CO2e optimization, 4 Pareto strategy profiles, carrier capacity & safety-stock floor constraints, greedy fallback).
- **Interactive Command Center & Scenario Lab:** Complete (Clean Onverre-inspired SaaS UI, native `st.page_link` navigation, Okabe-Ito colorblind-safe charting, human review staging gate).

**Automated Verification:** **103 / 103 Unit Tests Passing (100%, 0 Warnings)**  
**Pre-Flight Demo Smoke Test:** **20 / 20 Critical Checks Passing (100%)**

---

## Repository Structure

```text
astra_milestone3/
├── config/                  # Enterprise settings, modal rates, and strategy profiles
│   └── settings.yaml
├── dashboard/               # Streamlit Command Center and Scenario Lab
│   ├── app.py               # Executive Command Center
│   ├── chart_theme.py       # Okabe-Ito colorblind-safe Plotly styling
│   ├── ui_theme.py          # Onverre-style minimalist SaaS visual theme
│   └── pages/
│       ├── 1_Data_Explorer.py
│       ├── 2_Scenario_Lab.py # Cascading Disruption Simulation & MILP Optimizer
│       └── 3_Governance.py   # Regulatory compliance, model cards, audit trail
├── data/
│   └── raw/                 # Local data store (includes DataCo_sample_100.csv fallback)
├── models/                  # Trained ML artifacts and zero-leakage feature contracts
│   ├── risk_random_forest_v1.joblib
│   └── risk_random_forest_v1.json
├── scripts/                 # Operational smoke tests and verifiable CLI demos
│   ├── demo_smoke_test.py   # 20-point pre-flight validation suite
│   ├── demonstrate_cascade.py  # Standalone CLI cascade simulation demo
│   └── demonstrate_recovery.py # Standalone CLI MILP recovery optimizer demo
├── sql/
│   └── schema.sql           # PostgreSQL + PostGIS spatial schema
├── src/
│   ├── context/             # External disruption event models and geofencing
│   ├── data/                # Loaders, memory optimization, schema contracts
│   ├── network/             # Multi-modal Supply Chain Digital Twin graph engine
│   ├── optimization/        # HiGHS MILP multi-objective recovery solver
│   ├── risk/                # Delivery risk machine learning pipeline
│   ├── simulation/          # Cascading disruption propagation engine
│   └── utils/               # Path resolvers, formatting, and common helpers
└── tests/                   # 103 automated pytest unit and integration tests
```

---

## Local Setup & Quick Start

Python 3.11+ is recommended (developed and tested on Python 3.12).

### 1. Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Run Test Suite
```powershell
pytest tests/ -v
```
*(All 103 tests pass with 0 warnings).*

### 3. Run Pre-Flight Smoke Test
```powershell
python scripts/demo_smoke_test.py
```
*(20/20 critical checks pass).*

### 4. Run Standalone Feature Demos
```powershell
# Run Cascading Disruption Propagation Demo
python scripts/demonstrate_cascade.py

# Run Prescriptive Recovery Strategy Optimizer Demo
python scripts/demonstrate_recovery.py
```

### 5. Launch Interactive Dashboard
```powershell
streamlit run dashboard/app.py
```

---

## Safety & Governance Boundary

ASTRA is strictly an advisory decision-support platform. All prescriptive recovery plans generated by the MILP solver are marked:
- `staged_status = "STAGED_FOR_APPROVAL"`
- `execution_performed = False`

No automated procurement, shipment rerouting, payments, or ERP modifications will ever occur without explicit, authenticated human-in-the-loop review and sign-off.
