"""MIRROR: Reproducible benchmark suite for delivery risk models (WINK gate).

Reproduces all Milestone 3 models, baselines, shipping-only ablation, and
diagnostic clean-vs-leaked comparison on the identical chronological 80/20 split,
and compares reproduced values against artifacts/metrics/risk_model_metrics.csv.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.data.dataco import (
    HISTORICAL_DATA_NOTICE,
    PROJECT_ROOT,
    assert_safe_features,
    date_range_summary,
    load_full_dataco,
    save_json_artifact,
)
from src.risk.baseline import MajorityClassBaseline, ShippingModeRuleBaseline
from src.risk.train import (
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    FORBIDDEN_FEATURES,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    chronological_split,
    evaluate as evaluate_pipeline,
    train as train_risk_pipeline,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

MIRROR_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "mirror"
V1_METRICS_CSV = PROJECT_ROOT / "artifacts" / "metrics" / "risk_model_metrics.csv"
V1_ABLATION_CSV = PROJECT_ROOT / "artifacts" / "metrics" / "shipping_only_vs_full_experiment.csv"

REQUIRED_MIRROR_COLUMNS = list(ALL_FEATURES) + [
    TARGET_COLUMN,
    "order date (DateOrders)",
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
]


def _binary_metrics(
    y_true: pd.Series | np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray | None,
) -> dict[str, Any]:
    metrics: dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 6),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 6),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 6) if y_prob is not None else None,
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 6) if y_prob is not None else None,
        "n_samples": int(len(y_true)),
    }
    return metrics


def run_mirror_benchmark(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Run the full reproducible MIRROR benchmark on DataCoSupplyChainDataset.csv."""
    assert_safe_features(ALL_FEATURES, extra_forbidden=FORBIDDEN_FEATURES)

    df, data_hash = load_full_dataco(data_path, required_columns=REQUIRED_MIRROR_COLUMNS)
    train_df, test_df = chronological_split(df, train_fraction=0.8)
    y_train = train_df[TARGET_COLUMN]
    y_test = test_df[TARGET_COLUMN]

    results: list[dict[str, Any]] = []

    # 1. Baselines
    maj = MajorityClassBaseline.fit(y_train)
    maj_pred = maj.predict(len(test_df))
    results.append({
        "model": "Baseline: Majority Class",
        "kind": "baseline",
        "diagnostic_only": False,
        **_binary_metrics(y_test, maj_pred, None),
    })

    rule = ShippingModeRuleBaseline.fit(train_df, "Shipping Mode", TARGET_COLUMN)
    rule_pred = rule.predict(test_df["Shipping Mode"])
    results.append({
        "model": "Baseline: Shipping-Mode Rule",
        "kind": "baseline",
        "diagnostic_only": False,
        **_binary_metrics(y_test, rule_pred, None),
    })

    # 2. Clean 9-feature ML models (exact M3 specifications, random_state=42)
    clean_specs = [
        ("Logistic Regression", LogisticRegression(max_iter=1000, random_state=42)),
        ("Decision Tree (max_depth=6)", DecisionTreeClassifier(max_depth=6, random_state=42)),
        (
            "Random Forest (n=200, max_depth=10)",
            RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1),
        ),
        ("HistGradientBoosting", HistGradientBoostingClassifier(max_depth=6, random_state=42)),
    ]

    for label, estimator in clean_specs:
        pipe = train_risk_pipeline(estimator, train_df)
        ev = evaluate_pipeline(pipe, test_df[ALL_FEATURES], y_test)
        y_prob = pipe.predict_proba(test_df[ALL_FEATURES])[:, 1]
        results.append({
            "model": label,
            "kind": "ml_clean",
            "diagnostic_only": False,
            "accuracy": round(float(ev.accuracy), 6),
            "precision": round(float(ev.precision), 6),
            "recall": round(float(ev.recall), 6),
            "f1": round(float(ev.f1), 6),
            "roc_auc": round(float(ev.roc_auc), 6),
            "brier_score": round(float(brier_score_loss(y_test, y_prob)), 6),
            "n_samples": int(ev.n_samples),
        })

    # 3. Shipping-only RF ablation (exact M3 comparison)
    ship_pre = ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["Shipping Mode"])
        ],
        remainder="drop",
    )
    ship_pipe = Pipeline(
        steps=[
            ("preprocessing", ship_pre),
            ("model", RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1)),
        ]
    )
    ship_pipe.fit(train_df[["Shipping Mode"]], y_train)
    ship_pred = ship_pipe.predict(test_df[["Shipping Mode"]])
    ship_prob = ship_pipe.predict_proba(test_df[["Shipping Mode"]])[:, 1]
    results.append({
        "model": "Ablation: Shipping-Mode Only (RF)",
        "kind": "ablation",
        "diagnostic_only": False,
        **_binary_metrics(y_test, ship_pred, ship_prob),
    })

    # 4. Diagnostic Leaked Comparison (NEVER for production; diagnostic audit only)
    leaked_cols = list(ALL_FEATURES) + ["Days for shipping (real)", "Days for shipment (scheduled)"]
    leaked_pre = ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
            (
                "numeric",
                StandardScaler(),
                NUMERIC_FEATURES + ["Days for shipping (real)", "Days for shipment (scheduled)"],
            ),
        ],
        remainder="drop",
    )
    leaked_pipe = Pipeline(
        steps=[
            ("preprocessing", leaked_pre),
            ("model", RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1)),
        ]
    )
    leaked_pipe.fit(train_df[leaked_cols], y_train)
    leaked_pred = leaked_pipe.predict(test_df[leaked_cols])
    leaked_prob = leaked_pipe.predict_proba(test_df[leaked_cols])[:, 1]
    results.append({
        "model": "Diagnostic: Leaked Post-Order RF (+ Actual Shipping Days)",
        "kind": "leaked_diagnostic",
        "diagnostic_only": True,
        "warning": "DIAGNOSTIC ONLY — uses post-order Days for shipping (real); prohibited in production.",
        **_binary_metrics(y_test, leaked_pred, leaked_prob),
    })

    # 5. Reproducibility diff vs saved artifacts/metrics/risk_model_metrics.csv
    ref_diffs: list[dict[str, Any]] = []
    max_abs_diff = 0.0
    if V1_METRICS_CSV.is_file():
        ref_df = pd.read_csv(V1_METRICS_CSV)
        repro_by_name = {r["model"]: r for r in results}
        for _, row in ref_df.iterrows():
            mname = str(row["model"])
            repro = repro_by_name.get(mname)
            if repro is None:
                continue
            deltas: dict[str, float] = {}
            for col in ("accuracy", "precision", "recall", "f1", "roc_auc"):
                ref_val = row.get(col)
                cur_val = repro.get(col)
                if pd.notna(ref_val) and cur_val is not None:
                    d = abs(float(cur_val) - float(ref_val))
                    deltas[col] = round(d, 8)
                    max_abs_diff = max(max_abs_diff, d)
            ref_diffs.append({"model": mname, "abs_deltas": deltas})

    ablation_diff: dict[str, float] = {}
    if V1_ABLATION_CSV.is_file():
        ab_df = pd.read_csv(V1_ABLATION_CSV)
        ship_ref = ab_df.iloc[0]
        ship_cur = next(r for r in results if r["model"] == "Ablation: Shipping-Mode Only (RF)")
        for col in ("accuracy", "precision", "recall", "f1", "roc_auc"):
            ablation_diff[col] = round(abs(float(ship_cur[col]) - float(ship_ref[col])), 8)
            max_abs_diff = max(max_abs_diff, ablation_diff[col])

    report = {
        "benchmark_name": "ASTRA_MIRROR_V1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "split": {
            "strategy": "chronological_80_20_order_date",
            "n_train": int(len(train_df)),
            "n_test": int(len(test_df)),
            "train_date_range": date_range_summary(train_df),
            "test_date_range": date_range_summary(test_df),
        },
        "features_clean": list(ALL_FEATURES),
        "leaked_diagnostic_features": leaked_cols,
        "reproducibility_check": {
            "reference_metrics_csv": str(V1_METRICS_CSV.relative_to(PROJECT_ROOT)),
            "max_abs_diff": round(max_abs_diff, 8),
            "exact_reproduction": max_abs_diff < 1e-6,
            "per_model_abs_deltas": ref_diffs,
            "shipping_only_abs_deltas": ablation_diff,
        },
        "results": results,
    }

    if save_artifacts:
        MIRROR_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(results).to_csv(MIRROR_ARTIFACTS_DIR / "mirror_benchmark.csv", index=False)
        save_json_artifact(MIRROR_ARTIFACTS_DIR / "mirror_benchmark.json", report)
        save_json_artifact(
            MIRROR_ARTIFACTS_DIR / "mirror_model_card.json",
            {
                "model_name": "mirror_benchmark_suite",
                "model_version": "v1.0",
                "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
                "dataset_sha256": data_hash,
                "split": report["split"],
                "features": list(ALL_FEATURES),
                "leaked_results_note": "Leaked row in mirror_benchmark is diagnostic only.",
                "reproducibility_max_abs_diff": report["reproducibility_check"]["max_abs_diff"],
                "limits": [
                    "Evaluates historical 2015-2018 DataCo records only.",
                    "Row-level chronological 80/20 split preserves exact compatibility with v1 (1 Order Id straddles boundary).",
                ],
            },
        )

    return report


def check_wink_passes_mirror(
    candidate_test_metrics: dict[str, float],
    mirror_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether a candidate WINK model clears MIRROR baselines and v1 reference."""
    if mirror_report is None:
        json_path = MIRROR_ARTIFACTS_DIR / "mirror_benchmark.json"
        if json_path.is_file():
            mirror_report = json.loads(json_path.read_text(encoding="utf-8"))
        else:
            mirror_report = run_mirror_benchmark()

    rows = {r["model"]: r for r in mirror_report["results"]}
    rule_row = rows["Baseline: Shipping-Mode Rule"]
    rf_v1_row = rows["Random Forest (n=200, max_depth=10)"]
    ship_only_row = rows["Ablation: Shipping-Mode Only (RF)"]

    beats_rule_acc = candidate_test_metrics["accuracy"] > rule_row["accuracy"]
    beats_ship_auc = candidate_test_metrics["roc_auc"] > ship_only_row["roc_auc"]
    beats_v1_auc = candidate_test_metrics["roc_auc"] > rf_v1_row["roc_auc"]
    beats_v1_brier = (
        candidate_test_metrics.get("brier_score", 1.0) < rf_v1_row.get("brier_score", 1.0)
    )
    beats_v1_f1 = candidate_test_metrics["f1"] >= rf_v1_row["f1"]

    passed = beats_v1_auc and beats_ship_auc and beats_v1_brier
    return {
        "passed": bool(passed),
        "beats_shipping_mode_rule_accuracy": bool(beats_rule_acc),
        "beats_shipping_only_rf_auc": bool(beats_ship_auc),
        "beats_v1_roc_auc": bool(beats_v1_auc),
        "beats_v1_brier": bool(beats_v1_brier),
        "beats_or_ties_v1_f1": bool(beats_v1_f1),
        "v1_roc_auc": rf_v1_row["roc_auc"],
        "v1_brier": rf_v1_row["brier_score"],
        "v1_f1": rf_v1_row["f1"],
        "candidate_roc_auc": candidate_test_metrics["roc_auc"],
        "candidate_brier": candidate_test_metrics.get("brier_score"),
        "candidate_f1": candidate_test_metrics["f1"],
    }


if __name__ == "__main__":
    rep = run_mirror_benchmark()
    print(json.dumps(rep["reproducibility_check"], indent=2))
    for r in rep["results"]:
        print(
            f"{r['model']:52s} | acc={r['accuracy']:.4f} prec={r['precision']:.4f} "
            f"rec={r['recall']:.4f} f1={r['f1']:.4f} auc={r['roc_auc']}"
        )
