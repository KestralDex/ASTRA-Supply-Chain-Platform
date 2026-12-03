"""LEDGER: Order-time loss-making order probability evaluation.

Checks whether order-time non-profit features predict summed Order Profit Per Order < 0
beyond overall/category baselines. Follows the rule:
'If there is no signal beyond the baseline, say so and do not ship the model.'
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data.dataco import (
    HISTORICAL_DATA_NOTICE,
    PII_COLUMNS,
    POST_ORDER_COLUMNS,
    PROJECT_ROOT,
    assert_safe_features,
    load_full_dataco,
    save_json_artifact,
)
from src.risk.sentry import SENTRY_CAT_FEATURES, SENTRY_FEATURES, SENTRY_NUM_FEATURES, build_order_level_table
from src.utils.logger import get_logger

logger = get_logger(__name__)

LEDGER_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "ledger"
assert_safe_features(SENTRY_FEATURES, extra_forbidden=set(POST_ORDER_COLUMNS) | set(PII_COLUMNS))


def _eval_prob(y_true: np.ndarray, prob: np.ndarray) -> dict[str, float]:
    return {
        "pr_auc": round(float(average_precision_score(y_true, prob)), 6),
        "roc_auc": round(float(roc_auc_score(y_true, prob)), 6),
        "brier_score": round(float(brier_score_loss(y_true, prob)), 6),
        "loss_rate": round(float(np.mean(y_true)), 6),
        "n_samples": int(len(y_true)),
    }


def run_ledger_evaluation(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Evaluate baselines vs ML for predicting loss-making orders at order time."""
    required = [
        "Order Id",
        "Order Item Id",
        "order date (DateOrders)",
        "Type",
        "Shipping Mode",
        "Market",
        "Order Region",
        "Customer Segment",
        "Category Name",
        "Department Name",
        "Order Item Quantity",
        "Order Item Product Price",
        "Order Item Total",
        "Order Item Discount Rate",
        "Order Status",
        "Order Profit Per Order",
    ]
    df, data_hash = load_full_dataco(data_path, required_columns=required)
    orders = build_order_level_table(df)

    n = len(orders)
    tr_end = int(n * 0.64)
    va_end = int(n * 0.80)
    tr_df = orders.iloc[:tr_end].copy()
    va_df = orders.iloc[tr_end:va_end].copy()
    te_df = orders.iloc[va_end:].copy()

    y_tr = tr_df["is_loss_making"].values
    y_va = va_df["is_loss_making"].values
    y_te = te_df["is_loss_making"].values

    # Baselines (fit on train only)
    overall_rate = float(np.mean(y_tr))
    cat_rates = tr_df.groupby("primary_category")["is_loss_making"].mean().to_dict()

    val_overall_prob = np.full(len(y_va), overall_rate)
    val_cat_prob = va_df["primary_category"].map(lambda c: float(cat_rates.get(c, overall_rate))).values

    test_overall_prob = np.full(len(y_te), overall_rate)
    test_cat_prob = te_df["primary_category"].map(lambda c: float(cat_rates.get(c, overall_rate))).values

    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), SENTRY_CAT_FEATURES),
        ("num", StandardScaler(), SENTRY_NUM_FEATURES),
    ])

    logreg = Pipeline([("pre", pre), ("model", LogisticRegression(max_iter=1000, random_state=42))])
    logreg.fit(tr_df[SENTRY_FEATURES], y_tr)

    hgb = Pipeline([
        ("pre", ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), SENTRY_CAT_FEATURES),
            ("num", StandardScaler(), SENTRY_NUM_FEATURES),
        ])),
        ("model", HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=200, min_samples_leaf=40, random_state=42)),
    ])
    hgb.fit(tr_df[SENTRY_FEATURES], y_tr)

    val_logreg = _eval_prob(y_va, logreg.predict_proba(va_df[SENTRY_FEATURES])[:, 1])
    val_hgb = _eval_prob(y_va, hgb.predict_proba(va_df[SENTRY_FEATURES])[:, 1])
    val_base_overall = _eval_prob(y_va, val_overall_prob)
    val_base_cat = _eval_prob(y_va, val_cat_prob)

    test_logreg = _eval_prob(y_te, logreg.predict_proba(te_df[SENTRY_FEATURES])[:, 1])
    test_hgb = _eval_prob(y_te, hgb.predict_proba(te_df[SENTRY_FEATURES])[:, 1])
    test_base_overall = _eval_prob(y_te, test_overall_prob)
    test_base_cat = _eval_prob(y_te, test_cat_prob)

    best_test = max((test_logreg, test_hgb), key=lambda m: m["roc_auc"])
    # Meaningful signal threshold: lift > 0.02 ROC-AUC and > 0.02 PR-AUC over best baseline + lower Brier
    best_base_roc = max(test_base_overall["roc_auc"], test_base_cat["roc_auc"])
    best_base_pr = max(test_base_overall["pr_auc"], test_base_cat["pr_auc"])
    best_base_brier = min(test_base_overall["brier_score"], test_base_cat["brier_score"])

    has_meaningful_signal = bool(
        (best_test["roc_auc"] - best_base_roc) >= 0.02
        and (best_test["pr_auc"] - best_base_pr) >= 0.02
        and best_test["brier_score"] < best_base_brier
    )

    verdict = (
        "SIGNAL_FOUND"
        if has_meaningful_signal
        else "NO_SIGNAL_BEYOND_BASELINE_DO_NOT_SHIP"
    )
    verdict_note = (
        "Order-time features show negligible or insufficient lift over overall/category loss-rate baselines "
        "(DataCo order profit noise is largely independent of order-time fields). Model is NOT shipped per policy."
        if not has_meaningful_signal
        else "Order-time features show meaningful lift above baselines."
    )

    report = {
        "model_name": "astra_ledger_loss_risk",
        "model_version": "v1.0-ledger-eval",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "target": "sum(Order Profit Per Order) < 0 per Order Id",
        "shipped": has_meaningful_signal,
        "verdict": verdict,
        "verdict_note": verdict_note,
        "features_evaluated": SENTRY_FEATURES,
        "splits": {
            "n_train_orders": int(len(tr_df)),
            "n_val_orders": int(len(va_df)),
            "n_test_orders": int(len(te_df)),
            "train_date_range": {"min": tr_df["order_dt"].min().isoformat(), "max": tr_df["order_dt"].max().isoformat()},
            "val_date_range": {"min": va_df["order_dt"].min().isoformat(), "max": va_df["order_dt"].max().isoformat()},
            "test_date_range": {"min": te_df["order_dt"].min().isoformat(), "max": te_df["order_dt"].max().isoformat()},
        },
        "validation_results": {
            "baseline_overall_loss_rate": val_base_overall,
            "baseline_category_loss_rate": val_base_cat,
            "logistic_regression": val_logreg,
            "hist_gradient_boosting": val_hgb,
        },
        "test_results": {
            "baseline_overall_loss_rate": test_base_overall,
            "baseline_category_loss_rate": test_base_cat,
            "logistic_regression": test_logreg,
            "hist_gradient_boosting": test_hgb,
        },
    }

    if save_artifacts:
        LEDGER_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        rows = [{"split": "test", "model": k, **v} for k, v in report["test_results"].items()]
        pd.DataFrame(rows).to_csv(LEDGER_ARTIFACTS_DIR / "ledger_metrics.csv", index=False)
        save_json_artifact(LEDGER_ARTIFACTS_DIR / "ledger_evaluation.json", report)
        save_json_artifact(LEDGER_ARTIFACTS_DIR / "ledger_model_card.json", {
            "model_name": "astra_ledger_loss_risk",
            "model_version": "v1.0-ledger-eval",
            "shipped": has_meaningful_signal,
            "verdict": verdict,
            "verdict_note": verdict_note,
            "dataset_sha256": data_hash,
            "splits": report["splits"],
            "test_results": report["test_results"],
            "limits": [
                HISTORICAL_DATA_NOTICE,
                "Profit/benefit/margin fields are strictly excluded from features.",
            ],
        })

    return report


if __name__ == "__main__":
    rep = run_ledger_evaluation()
    print("LEDGER VERDICT:", rep["verdict"], "| SHIPPED:", rep["shipped"])
    print("TEST RESULTS:", json.dumps(rep["test_results"], indent=2))
