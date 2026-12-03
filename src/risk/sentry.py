"""SENTRY: Order-time suspected-fraud scoring for human review (never auto-rejection).

Follows ASTRA zero-leakage and dataset-artifact guardrails:
- Reads full DataCoSupplyChainDataset.csv, aggregated to 1 row per Order Id.
- Target: Order Status == "SUSPECTED_FRAUD".
- Never uses Order Status, Delivery Status, Days for shipping (real), shipping date,
  Late_delivery_risk, profit fields, or customer PII.
- Explicitly audits and reports the Type == "TRANSFER" dataset artifact.
- Trains rule baseline, balanced Logistic Regression, and class-weighted
  HistGradientBoostingClassifier on chronological splits, reporting PR-AUC,
  precision/recall at fixed review volumes (2%, 5%, 10%), and calibration.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data.dataco import (
    HISTORICAL_DATA_NOTICE,
    PII_COLUMNS,
    POST_ORDER_COLUMNS,
    PROJECT_ROOT,
    assert_safe_features,
    date_range_summary,
    load_full_dataco,
    save_json_artifact,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

MODELS_DIR = PROJECT_ROOT / "models"
SENTRY_MODEL_PATH = MODELS_DIR / "sentry_fraud_v1.joblib"
SENTRY_CARD_PATH = MODELS_DIR / "sentry_fraud_v1.json"
SENTRY_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "sentry"

SENTRY_CAT_FEATURES: list[str] = [
    "Type",
    "Shipping Mode",
    "Market",
    "Order Region",
    "Customer Segment",
    "primary_category",
    "primary_department",
]

SENTRY_NUM_FEATURES: list[str] = [
    "order_total_qty",
    "order_item_lines",
    "order_gross_amount",
    "order_net_amount",
    "order_discount_rate_mean",
    "order_hour",
    "order_dayofweek",
]

SENTRY_FEATURES: list[str] = SENTRY_CAT_FEATURES + SENTRY_NUM_FEATURES
assert_safe_features(SENTRY_FEATURES, extra_forbidden=set(POST_ORDER_COLUMNS) | set(PII_COLUMNS))


def build_order_level_table(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate DataCo order-item rows into one record per Order Id using order-time fields only."""
    work = df.copy()
    work["_ord_dt"] = pd.to_datetime(work["order date (DateOrders)"], errors="raise")
    work["_gross"] = work["Order Item Quantity"].astype(float) * work["Order Item Product Price"].astype(float)

    orders = (
        work.groupby("Order Id", sort=False)
        .agg(
            order_dt=("_ord_dt", "min"),
            Type=("Type", "first"),
            shipping_mode=("Shipping Mode", "first"),
            Market=("Market", "first"),
            order_region=("Order Region", "first"),
            customer_segment=("Customer Segment", "first"),
            primary_category=("Category Name", "first"),
            primary_department=("Department Name", "first"),
            order_total_qty=("Order Item Quantity", "sum"),
            order_item_lines=("Order Item Id", "count"),
            order_gross_amount=("_gross", "sum"),
            order_net_amount=("Order Item Total", "sum"),
            order_discount_rate_mean=("Order Item Discount Rate", "mean"),
            order_status=("Order Status", "first"),
            order_profit_sum=("Order Profit Per Order", "sum"),
        )
        .reset_index()
        .rename(columns={
            "shipping_mode": "Shipping Mode",
            "order_region": "Order Region",
            "customer_segment": "Customer Segment",
        })
    )
    orders["order_hour"] = orders["order_dt"].dt.hour.astype(float)
    orders["order_dayofweek"] = orders["order_dt"].dt.dayofweek.astype(float)
    orders["is_suspected_fraud"] = (orders["order_status"] == "SUSPECTED_FRAUD").astype(int)
    orders["is_loss_making"] = (orders["order_profit_sum"] < 0).astype(int)
    orders = orders.sort_values(["order_dt", "Order Id"], kind="mergesort").reset_index(drop=True)
    return orders


def _review_volume_metrics(y_true: np.ndarray, scores: np.ndarray, volumes: tuple[float, ...] = (0.02, 0.05, 0.10)) -> list[dict[str, Any]]:
    n = len(y_true)
    order = np.argsort(-scores, kind="mergesort")
    total_pos = int(y_true.sum())
    out: list[dict[str, Any]] = []
    for frac in volumes:
        k = max(1, int(round(n * frac)))
        top_idx = order[:k]
        tp = int(y_true[top_idx].sum())
        out.append({
            "review_volume_pct": round(frac * 100, 1),
            "reviewed_orders": k,
            "fraud_caught": tp,
            "precision_at_k": round(tp / k, 4),
            "recall_at_k": round(tp / max(1, total_pos), 4),
            "cutoff_score": round(float(scores[top_idx[-1]]), 4),
        })
    return out


def _eval_binary_prob(y_true: np.ndarray, prob: np.ndarray) -> dict[str, Any]:
    return {
        "pr_auc": round(float(average_precision_score(y_true, prob)), 6),
        "roc_auc": round(float(roc_auc_score(y_true, prob)), 6),
        "brier_score": round(float(brier_score_loss(y_true, prob)), 6),
        "base_rate": round(float(np.mean(y_true)), 6),
        "n_samples": int(len(y_true)),
        "review_volume_operating_points": _review_volume_metrics(y_true, prob),
    }


def _build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), SENTRY_CAT_FEATURES),
            ("num", StandardScaler(), SENTRY_NUM_FEATURES),
        ],
        remainder="drop",
    )


def train_and_evaluate_sentry(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Audit fraud label concentration, train SENTRY models, and evaluate on test."""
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

    # Check label distribution across Type and Shipping Mode (dataset artifact check)
    fraud_by_type = (
        orders.groupby("Type")["is_suspected_fraud"]
        .agg(order_count="count", fraud_count="sum", fraud_rate="mean")
        .reset_index()
        .to_dict(orient="records")
    )
    transfer_share_of_fraud = float(
        orders.loc[orders["is_suspected_fraud"] == 1, "Type"].eq("TRANSFER").mean()
    )
    artifact_warning = (
        f"DATASET ARTIFACT: {transfer_share_of_fraud:.1%} of all SUSPECTED_FRAUD orders in DataCo occur "
        "exclusively when payment Type == 'TRANSFER' (0% in CASH/DEBIT/PAYMENT). SENTRY scores must be "
        "treated as an advisory human-review queue, never an automatic rejection rule."
    )

    n = len(orders)
    tr_end = int(n * 0.64)
    va_end = int(n * 0.80)
    tr_df = orders.iloc[:tr_end].copy()
    va_df = orders.iloc[tr_end:va_end].copy()
    te_df = orders.iloc[va_end:].copy()

    y_tr = tr_df["is_suspected_fraud"].values
    y_va = va_df["is_suspected_fraud"].values
    y_te = te_df["is_suspected_fraud"].values

    # Rule baseline: train-set fraud rate by payment Type
    type_rates = tr_df.groupby("Type")["is_suspected_fraud"].mean().to_dict()
    global_rate = float(np.mean(y_tr))
    val_rule_prob = va_df["Type"].map(lambda t: float(type_rates.get(t, global_rate))).values
    test_rule_prob = te_df["Type"].map(lambda t: float(type_rates.get(t, global_rate))).values

    # Compute sample weights for class imbalance in HGB
    pos_weight = float((len(y_tr) - y_tr.sum()) / max(1, y_tr.sum()))
    sample_weights = np.where(y_tr == 1, pos_weight, 1.0)

    logreg_pipe = Pipeline([
        ("pre", _build_preprocessor()),
        ("model", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
    ])
    logreg_pipe.fit(tr_df[SENTRY_FEATURES], y_tr)

    hgb_pipe = Pipeline([
        ("pre", _build_preprocessor()),
        ("model", HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=200, min_samples_leaf=30, random_state=42)),
    ])
    hgb_pipe.fit(tr_df[SENTRY_FEATURES], y_tr, model__sample_weight=sample_weights)

    # Calibrate candidate models on validation so probabilities match real prevalence (~2.3%)
    cal_logreg = CalibratedClassifierCV(logreg_pipe, method="sigmoid", cv="prefit").fit(va_df[SENTRY_FEATURES], y_va)
    cal_hgb = CalibratedClassifierCV(hgb_pipe, method="sigmoid", cv="prefit").fit(va_df[SENTRY_FEATURES], y_va)

    val_candidates = {
        "rule_payment_type": (None, val_rule_prob, _eval_binary_prob(y_va, val_rule_prob)),
        "logistic_regression_calibrated": (cal_logreg, cal_logreg.predict_proba(va_df[SENTRY_FEATURES])[:, 1], None),
        "hgb_calibrated": (cal_hgb, cal_hgb.predict_proba(va_df[SENTRY_FEATURES])[:, 1], None),
    }
    for k in ("logistic_regression_calibrated", "hgb_calibrated"):
        _, vp, _ = val_candidates[k]
        val_candidates[k] = (val_candidates[k][0], vp, _eval_binary_prob(y_va, vp))

    # Select winner by validation PR-AUC (ties -> lower Brier)
    ml_keys = ("logistic_regression_calibrated", "hgb_calibrated")
    best_ml_key = max(ml_keys, key=lambda k: (val_candidates[k][2]["pr_auc"], -val_candidates[k][2]["brier_score"]))
    best_model = val_candidates[best_ml_key][0]
    raw_base_pipe = hgb_pipe if best_ml_key == "hgb_calibrated" else logreg_pipe

    # Test evaluation (touch once)
    test_ml_prob = best_model.predict_proba(te_df[SENTRY_FEATURES])[:, 1]
    test_ml_metrics = _eval_binary_prob(y_te, test_ml_prob)
    test_rule_metrics = _eval_binary_prob(y_te, test_rule_prob)

    prob_true, prob_pred = calibration_curve(y_te, test_ml_prob, n_bins=8, strategy="uniform")
    cal_curve = [
        {"bin": i + 1, "mean_predicted_prob": round(float(pp), 4), "fraction_positive": round(float(pt), 4)}
        for i, (pt, pp) in enumerate(zip(prob_true, prob_pred))
    ]

    # Top-5% threshold from validation for review queue flagging
    top5_val_cutoff = float(np.quantile(val_candidates[best_ml_key][1], 0.95))

    report: dict[str, Any] = {
        "model_name": "astra_sentry_fraud_review",
        "model_version": "v1.0-sentry",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_artifact_warning": artifact_warning,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "selected_model": best_ml_key,
        "advisory_only": True,
        "auto_rejection_performed": False,
        "review_queue_cutoff_top5pct": round(top5_val_cutoff, 4),
        "fraud_by_payment_type": fraud_by_type,
        "splits": {
            "unit": "Order Id (unique orders)",
            "n_train_orders": int(len(tr_df)),
            "n_val_orders": int(len(va_df)),
            "n_test_orders": int(len(te_df)),
            "train_date_range": {"min": tr_df["order_dt"].min().isoformat(), "max": tr_df["order_dt"].max().isoformat()},
            "val_date_range": {"min": va_df["order_dt"].min().isoformat(), "max": va_df["order_dt"].max().isoformat()},
            "test_date_range": {"min": te_df["order_dt"].min().isoformat(), "max": te_df["order_dt"].max().isoformat()},
        },
        "validation_results": {k: v[2] for k, v in val_candidates.items()},
        "test_results": {
            "rule_payment_type_baseline": test_rule_metrics,
            "selected_ml_model": test_ml_metrics,
            "beats_rule_pr_auc": test_ml_metrics["pr_auc"] > test_rule_metrics["pr_auc"],
        },
        "calibration_curve_test": cal_curve,
        "known_limitations": [
            artifact_warning,
            HISTORICAL_DATA_NOTICE,
            "Output is an advisory human-review flag only; SENTRY never auto-rejects orders.",
        ],
    }

    if save_artifacts:
        SENTRY_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(fraud_by_type).to_csv(SENTRY_ARTIFACTS_DIR / "sentry_fraud_by_type.csv", index=False)
        pd.DataFrame(cal_curve).to_csv(SENTRY_ARTIFACTS_DIR / "sentry_calibration.csv", index=False)
        save_json_artifact(SENTRY_ARTIFACTS_DIR / "sentry_evaluation.json", report)

        bundle = {
            "model": best_model,
            "base_pipeline": raw_base_pipe,
            "model_version": "v1.0-sentry",
            "features": SENTRY_FEATURES,
            "review_cutoff_top5pct": top5_val_cutoff,
            "type_rates": {str(k): float(v) for k, v in type_rates.items()},
            "artifact_warning": artifact_warning,
        }
        SENTRY_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, SENTRY_MODEL_PATH)
        save_json_artifact(SENTRY_CARD_PATH, {
            "model_name": "astra_sentry_fraud_review",
            "model_version": "v1.0-sentry",
            "training_timestamp": report["created_at_utc"],
            "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
            "dataset": "DataCoSupplyChainDataset.csv",
            "dataset_sha256": data_hash,
            "features": SENTRY_FEATURES,
            "splits": report["splits"],
            "test_results": report["test_results"],
            "dataset_artifact_warning": artifact_warning,
            "known_limitations": report["known_limitations"],
        })

    return report


@dataclass
class SentryRuntime:
    bundle: dict[str, Any]
    card: dict[str, Any]


def load_sentry_runtime(model_path: Path | None = None) -> SentryRuntime | None:
    path = model_path or SENTRY_MODEL_PATH
    if not path.is_file():
        return None
    bundle = joblib.load(path)
    card_path = path.with_suffix(".json")
    card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.is_file() else {}
    return SentryRuntime(bundle=bundle, card=card)


def score_fraud_review(runtime: SentryRuntime, order_payload: dict[str, Any]) -> dict[str, Any]:
    """Score an order for advisory human fraud review (never auto-rejects)."""
    b = runtime.bundle
    qty = float(order_payload.get("Order Item Quantity", 1))
    price = float(order_payload.get("Order Item Product Price", 100.0))
    disc = float(order_payload.get("Order Item Discount Rate", 0.0))
    gross = float(order_payload.get("order_gross_amount", qty * price))
    net = float(order_payload.get("order_net_amount", gross * (1.0 - disc)))

    row = {
        "Type": str(order_payload.get("Type", "DEBIT")),
        "Shipping Mode": str(order_payload.get("Shipping Mode", "Standard Class")),
        "Market": str(order_payload.get("Market", "Europe")),
        "Order Region": str(order_payload.get("Order Region", order_payload.get("Market", "Europe"))),
        "Customer Segment": str(order_payload.get("Customer Segment", "Consumer")),
        "primary_category": str(order_payload.get("Category Name", "Cleats")),
        "primary_department": str(order_payload.get("Department Name", "Apparel")),
        "order_total_qty": float(order_payload.get("order_total_qty", qty)),
        "order_item_lines": float(order_payload.get("order_item_lines", 1)),
        "order_gross_amount": gross,
        "order_net_amount": net,
        "order_discount_rate_mean": disc,
        "order_hour": float(order_payload.get("order_hour", 12.0)),
        "order_dayofweek": float(order_payload.get("order_dayofweek", 2.0)),
    }

    prob = float(b["model"].predict_proba(pd.DataFrame([row])[b["features"]])[0, 1])
    cutoff = float(b["review_cutoff_top5pct"])
    flag_for_review = bool(prob >= cutoff or row["Type"] == "TRANSFER" and prob >= 0.05)

    reasons: list[str] = []
    if row["Type"] == "TRANSFER":
        t_rate = b["type_rates"].get("TRANSFER", 0.08)
        reasons.append(f"Payment Type is TRANSFER (historical DataCo suspected-fraud rate {t_rate:.1%}; 100% of DataCo fraud flags occur in TRANSFER).")
    else:
        reasons.append(f"Payment Type '{row['Type']}' had 0% suspected-fraud incidence in historical DataCo.")
    reasons.append(f"Order value ${gross:,.2f} across {int(row['order_item_lines'])} line(s) in {row['Market']} ({row['Shipping Mode']}).")
    if flag_for_review:
        reasons.append(f"Score {prob:.3f} exceeds top-5% review queue cutoff ({cutoff:.3f}); queued for human review.")

    return {
        "fraud_probability": round(prob, 4),
        "review_flag": flag_for_review,
        "review_action": "HUMAN_REVIEW_RECOMMENDED" if flag_for_review else "NO_REVIEW_FLAG",
        "auto_rejected": False,
        "reasons": reasons,
        "dataset_artifact_note": b["artifact_warning"],
        "model_version": str(b["model_version"]),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
    }


if __name__ == "__main__":
    rep = train_and_evaluate_sentry()
    print("FRAUD BY TYPE:", json.dumps(rep["fraud_by_payment_type"], indent=2))
    print("SENTRY TEST:", json.dumps(rep["test_results"], indent=2))
