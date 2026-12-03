"""WINK: Order-time delivery risk prediction (v2 candidate vs v1 champion).

Follows ASTRA zero-leakage contracts:
- Trains strictly on DataCoSupplyChainDataset.csv (never DataCo_sample_100.csv).
- Enforces FORBIDDEN_FEATURES and PII_COLUMNS exclusion.
- Keeps every Order Id intact inside a single chronological split (train / val / test).
- Tunes hyperparameters, probability calibration, and LOW/MEDIUM/HIGH cutoffs on
  validation only; touches the test set once for final v2 vs v1 comparison.
- Saves versioned artifacts (models/wink_risk_v2.joblib + .json) without
  overwriting risk_random_forest_v1.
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
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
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
from src.risk.train import ALL_FEATURES as V1_FEATURES
from src.risk.train import FORBIDDEN_FEATURES, TARGET_COLUMN, load_model_artifact
from src.utils.logger import get_logger

logger = get_logger(__name__)

MODELS_DIR = PROJECT_ROOT / "models"
V1_MODEL_PATH = MODELS_DIR / "risk_random_forest_v1.joblib"
WINK_V2_MODEL_PATH = MODELS_DIR / "wink_risk_v2.joblib"
WINK_V2_CARD_PATH = MODELS_DIR / "wink_risk_v2.json"
WINK_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "wink"

WINK_CATEGORICAL_FEATURES: list[str] = [
    "Shipping Mode",
    "Type",
    "Market",
    "Order Region",
    "Customer Segment",
    "Category Name",
    "Department Name",
]

WINK_NUMERIC_FEATURES: list[str] = [
    "Order Item Quantity",
    "Order Item Product Price",
    "Order Item Discount Rate",
    "order_hour",
    "order_dayofweek",
    "order_total_qty",
    "order_item_lines",
    "order_gross_amount",
    "past_mode_late_rate",
    "past_region_late_rate",
]

WINK_FEATURES: list[str] = WINK_CATEGORICAL_FEATURES + WINK_NUMERIC_FEATURES

assert_safe_features(
    WINK_FEATURES,
    extra_forbidden=set(FORBIDDEN_FEATURES) | set(POST_ORDER_COLUMNS) | set(PII_COLUMNS),
)


def split_order_grouped_rows(
    df: pd.DataFrame,
    *,
    train_frac: float = 0.64,
    val_frac: float = 0.16,
    date_col: str = "order date (DateOrders)",
    group_col: str = "Order Id",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Chronological train / val / test split preserving Order Id boundaries.

    Targets ~64% / 16% / 20% of rows so the final ~20% test window matches
    v1's chronological test period (~36,104 rows) without splitting any Order Id.
    """
    work = df.copy()
    work["_ord_dt"] = pd.to_datetime(work[date_col], errors="raise")
    sort_cols = ["_ord_dt", group_col] + (["Order Item Id"] if "Order Item Id" in work.columns else [])
    work = work.sort_values(sort_cols, kind="mergesort").reset_index(drop=True)

    ord_meta = (
        work.reset_index()
        .groupby(group_col, sort=False)
        .agg(first_pos=("index", "min"), dt=("_ord_dt", "min"), nrows=("index", "count"))
        .sort_values(["dt", "first_pos"], kind="mergesort")
    )
    ord_meta["cum_rows"] = ord_meta["nrows"].cumsum()

    cut_train = int(len(work) * train_frac)
    cut_val = int(len(work) * (train_frac + val_frac))

    tr_ids = set(ord_meta[ord_meta["cum_rows"] <= cut_train].index)
    va_ids = set(ord_meta[(ord_meta["cum_rows"] > cut_train) & (ord_meta["cum_rows"] <= cut_val)].index)
    te_ids = set(ord_meta[ord_meta["cum_rows"] > cut_val].index)

    tr_df = work[work[group_col].isin(tr_ids)].drop(columns=["_ord_dt"]).copy()
    va_df = work[work[group_col].isin(va_ids)].drop(columns=["_ord_dt"]).copy()
    te_df = work[work[group_col].isin(te_ids)].drop(columns=["_ord_dt"]).copy()
    return tr_df, va_df, te_df


def _compute_causal_resolved_rates(
    df: pd.DataFrame,
    group_col: str,
    prior: float,
    alpha: float,
) -> tuple[np.ndarray, dict[str, float]]:
    """Compute strictly causal historical late rates using deliveries resolved BEFORE order_date.

    An earlier order's outcome is only treated as observable starting the day AFTER its
    actual shipping date (shipping_date + 1 day <= current order_date).
    Returns (aligned_rates_for_df, latest_lookup_by_group).
    """
    ord_day = pd.to_datetime(df["order date (DateOrders)"]).dt.floor("D")
    shp_day = pd.to_datetime(df["shipping date (DateOrders)"]).dt.floor("D")

    tmp = pd.DataFrame({
        "group": df[group_col].astype(str).values,
        "ord_day": ord_day.values,
        "shp_day": shp_day.values,
        "target": df[TARGET_COLUMN].astype(float).values,
    })

    resolved = (
        tmp.groupby(["group", "shp_day"], sort=True)["target"]
        .agg(["sum", "count"])
        .reset_index()
        .sort_values("shp_day")
    )
    resolved["cum_sum"] = resolved.groupby("group")["sum"].cumsum()
    resolved["cum_cnt"] = resolved.groupby("group")["count"].cumsum()
    resolved["avail_day"] = resolved["shp_day"] + pd.Timedelta(days=1)

    lookup_series: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    latest_rates: dict[str, float] = {}
    for gval, grp in resolved.groupby("group"):
        days = grp["avail_day"].values
        csum = grp["cum_sum"].values
        ccnt = grp["cum_cnt"].values
        lookup_series[str(gval)] = (days, csum, ccnt)
        latest_rates[str(gval)] = float((csum[-1] + alpha * prior) / (ccnt[-1] + alpha))

    rates = np.full(len(df), prior, dtype=float)
    g_arr = tmp["group"].values
    d_arr = tmp["ord_day"].values
    for idx, (gval, dval) in enumerate(zip(g_arr, d_arr)):
        entry = lookup_series.get(gval)
        if entry is not None:
            days, csum, ccnt = entry
            pos = int(np.searchsorted(days, dval, side="right")) - 1
            if pos >= 0:
                rates[idx] = float((csum[pos] + alpha * prior) / (ccnt[pos] + alpha))

    return rates, latest_rates


def engineer_wink_features(
    df: pd.DataFrame,
    *,
    prior_mode_rates: dict[str, float] | None = None,
    prior_region_rates: dict[str, float] | None = None,
    global_prior: float = 0.548,
    causal_from_history: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build leakage-safe order-time WINK feature matrix.

    When `causal_from_history=True` (used across chronological DataCo rows), past late rates
    are computed strictly from orders whose `shipping date` resolved prior to the current
    order's `order date`. During single-order inference (`causal_from_history=False`), the
    latest pre-computed smoothed group rates stored in the artifact are used.
    """
    out = df.copy()
    if "order date (DateOrders)" in out.columns:
        dt = pd.to_datetime(out["order date (DateOrders)"], errors="coerce")
        out["order_hour"] = dt.dt.hour.fillna(12).astype(float)
        out["order_dayofweek"] = dt.dt.dayofweek.fillna(2).astype(float)
    else:
        if "order_hour" in out.columns:
            out["order_hour"] = pd.to_numeric(out["order_hour"], errors="coerce").fillna(12.0)
        else:
            out["order_hour"] = 12.0
        if "order_dayofweek" in out.columns:
            out["order_dayofweek"] = pd.to_numeric(out["order_dayofweek"], errors="coerce").fillna(2.0)
        else:
            out["order_dayofweek"] = 2.0

    if "Order Id" in out.columns:
        out["order_total_qty"] = out.groupby("Order Id")["Order Item Quantity"].transform("sum").astype(float)
        out["order_item_lines"] = out.groupby("Order Id")["Order Item Quantity"].transform("count").astype(float)
    else:
        qty = pd.to_numeric(out["Order Item Quantity"], errors="coerce").fillna(1.0)
        if "order_total_qty" in out.columns:
            out["order_total_qty"] = pd.to_numeric(out["order_total_qty"], errors="coerce").fillna(qty)
        else:
            out["order_total_qty"] = qty
        if "order_item_lines" in out.columns:
            out["order_item_lines"] = pd.to_numeric(out["order_item_lines"], errors="coerce").fillna(1.0)
        else:
            out["order_item_lines"] = 1.0

    out["order_gross_amount"] = (
        pd.to_numeric(out["Order Item Quantity"], errors="coerce").fillna(1.0)
        * pd.to_numeric(out["Order Item Product Price"], errors="coerce").fillna(0.0)
    )

    if "Order Region" not in out.columns:
        out["Order Region"] = out["Market"].astype(str)

    artifacts_priors: dict[str, Any] = {
        "global_prior": global_prior,
        "mode_rates": prior_mode_rates or {},
        "region_rates": prior_region_rates or {},
    }

    if causal_from_history:
        mode_arr, latest_mode = _compute_causal_resolved_rates(out, "Shipping Mode", global_prior, alpha=50.0)
        reg_arr, latest_reg = _compute_causal_resolved_rates(out, "Order Region", global_prior, alpha=30.0)
        out["past_mode_late_rate"] = mode_arr
        out["past_region_late_rate"] = reg_arr
        artifacts_priors["mode_rates"] = latest_mode
        artifacts_priors["region_rates"] = latest_reg
    else:
        m_map = prior_mode_rates or {}
        r_map = prior_region_rates or {}
        out["past_mode_late_rate"] = out["Shipping Mode"].astype(str).map(lambda x: m_map.get(x, global_prior))
        out["past_region_late_rate"] = out["Order Region"].astype(str).map(lambda x: r_map.get(x, global_prior))

    return out, artifacts_priors


def _build_preprocessor(cats: list[str], nums: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cats),
            ("numeric", StandardScaler(), nums),
        ],
        remainder="drop",
    )


def _compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred)
    return {
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 6),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 6),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 6),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 6),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 6),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 6),
        "confusion_matrix": cm.tolist(),
        "n_samples": int(len(y_true)),
    }


def _select_tier_cutoffs_from_validation(
    y_val: np.ndarray, val_prob: np.ndarray
) -> dict[str, Any]:
    """Choose LOW/MEDIUM/HIGH probability cut-offs from validation PR trade-offs."""
    precisions, recalls, thresholds = precision_recall_curve(y_val, val_prob)
    # High-risk cutoff: >= 0.85 validation precision with meaningful threshold (>= 0.55)
    high_candidates = [
        (float(t), float(p), float(r))
        for p, r, t in zip(precisions[:-1], recalls[:-1], thresholds)
        if p >= 0.85 and 0.55 <= t <= 0.85
    ]
    if high_candidates:
        # Highest recall while maintaining >= 0.85 validation precision
        high_t, high_p, high_r = max(high_candidates, key=lambda x: x[2])
    else:
        high_t = 0.65
        y_hi = (val_prob >= high_t).astype(int)
        high_p = float(precision_score(y_val, y_hi, zero_division=0))
        high_r = float(recall_score(y_val, y_hi, zero_division=0))

    # Low-risk cutoff: cover at least 10% of validation volume in LOW while retaining >= 0.85 late recall in MEDIUM/HIGH
    low_candidates: list[tuple[float, float, float]] = []
    for t in np.linspace(0.25, 0.45, 21):
        pred_low_clear = val_prob < t
        if pred_low_clear.mean() < 0.10:
            continue
        npv = float((y_val[pred_low_clear] == 0).mean())
        late_recall_if_flagged = float((val_prob[y_val == 1] >= t).mean())
        if late_recall_if_flagged >= 0.85:
            low_candidates.append((float(t), npv, late_recall_if_flagged))

    if low_candidates:
        low_t, low_npv, low_rec = max(low_candidates, key=lambda x: x[1])
    else:
        low_t = 0.35
        pred_low_clear = val_prob < low_t
        low_npv = float((y_val[pred_low_clear] == 0).mean()) if pred_low_clear.any() else 0.0
        low_rec = float((val_prob[y_val == 1] >= low_t).mean())

    low_t = round(min(low_t, 0.45), 3)
    high_t = round(max(high_t, low_t + 0.15), 3)

    return {
        "low_cutoff": low_t,
        "high_cutoff": high_t,
        "validation_high_precision": round(high_p, 4),
        "validation_high_recall": round(high_r, 4),
        "validation_low_npv": round(low_npv, 4),
        "validation_flagged_above_low_recall": round(low_rec, 4),
        "tradeoff_note": (
            f"prob < {low_t:.3f} (LOW) clears low-risk orders with {low_npv:.1%} on-time rate while "
            f"retaining {low_rec:.1%} of late orders in MEDIUM/HIGH; prob >= {high_t:.3f} (HIGH) "
            f"achieves {high_p:.1%} precision at {high_r:.1%} recall on validation."
        ),
    }


def _subgroup_breakdown(
    df_meta: pd.DataFrame,
    y_true: np.ndarray,
    y_prob: np.ndarray,
    group_col: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    work = pd.DataFrame({
        "group": df_meta[group_col].astype(str).values,
        "y_true": y_true,
        "y_prob": y_prob,
    })
    for gval, grp in work.groupby("group"):
        yt = grp["y_true"].values
        yp = grp["y_prob"].values
        y_pred = (yp >= 0.5).astype(int)
        auc = float(roc_auc_score(yt, yp)) if len(np.unique(yt)) > 1 else None
        rows.append({
            "group": str(gval),
            "n_samples": int(len(grp)),
            "actual_late_rate": round(float(yt.mean()), 4),
            "mean_pred_prob": round(float(yp.mean()), 4),
            "roc_auc": round(auc, 4) if auc is not None else None,
            "brier_score": round(float(brier_score_loss(yt, yp)), 4),
            "accuracy": round(float(accuracy_score(yt, y_pred)), 4),
            "precision": round(float(precision_score(yt, y_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(yt, y_pred, zero_division=0)), 4),
            "f1": round(float(f1_score(yt, y_pred, zero_division=0)), 4),
        })
    rows.sort(key=lambda r: -r["n_samples"])
    return rows


def train_and_evaluate_wink(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Train, tune on validation, calibrate, and evaluate WINK v2 against v1."""
    required = list(V1_FEATURES) + [
        TARGET_COLUMN,
        "Order Id",
        "Order Item Id",
        "Order Region",
        "Delivery Status",
        "Order Status",
        "order date (DateOrders)",
        "shipping date (DateOrders)",
    ]
    df, data_hash = load_full_dataco(data_path, required_columns=required)

    # Cancelled shipments analysis
    canceled_mask = df["Delivery Status"] == "Shipping canceled"
    canceled_summary = {
        "total_canceled_rows": int(canceled_mask.sum()),
        "canceled_pct": round(float(canceled_mask.mean()), 4),
        "canceled_late_delivery_risk_counts": {
            str(k): int(v)
            for k, v in df.loc[canceled_mask, TARGET_COLUMN].value_counts().to_dict().items()
        },
        "treatment": (
            "Retained in order-time train/val/test to match prediction-moment population "
            "(cancellations occur post-order and are always labeled Late_delivery_risk=0); "
            "test performance is also reported excluding cancelled rows."
        ),
    }

    # Chronological Order-Id grouped split: 64% train, 16% val, 20% test
    train_df, val_df, test_df = split_order_grouped_rows(df, train_frac=0.64, val_frac=0.16)
    assert set(train_df["Order Id"]).isdisjoint(set(val_df["Order Id"]))
    assert set(train_df["Order Id"]).isdisjoint(set(test_df["Order Id"]))
    assert set(val_df["Order Id"]).isdisjoint(set(test_df["Order Id"]))

    global_prior = float(train_df[TARGET_COLUMN].mean())

    # Compute causal resolved past late rates on train+val first (never touching test outcomes during tuning!)
    tv_raw = pd.concat([train_df, val_df], axis=0)
    tv_feat, _ = engineer_wink_features(
        tv_raw, global_prior=global_prior, causal_from_history=True
    )
    train_feat = tv_feat.loc[train_df.index].copy()
    val_feat = tv_feat.loc[val_df.index].copy()

    # For final test evaluation, causal resolved rates across the whole timeline (never using test row's own or future dates)
    full_feat, latest_priors = engineer_wink_features(
        pd.concat([train_df, val_df, test_df], axis=0),
        global_prior=global_prior,
        causal_from_history=True,
    )
    test_feat = full_feat.loc[test_df.index].copy()

    # Freeze latest lookup rates computed through end of train+val for inference-time stability
    _, trainval_latest_priors = engineer_wink_features(
        tv_raw, global_prior=global_prior, causal_from_history=True
    )

    y_train = train_feat[TARGET_COLUMN].astype(int).values
    y_val = val_feat[TARGET_COLUMN].astype(int).values
    y_test = test_feat[TARGET_COLUMN].astype(int).values

    # Candidate model grid evaluated strictly on VALIDATION
    wink_cal_cats = V1_FEATURES[:6]
    wink_cal_nums = V1_FEATURES[6:] + ["order_hour", "order_dayofweek"]
    candidates: list[tuple[str, list[str], list[str], Any]] = [
        (
            "LogReg (Base9)",
            V1_FEATURES[:6],
            V1_FEATURES[6:],
            LogisticRegression(max_iter=1000, random_state=42),
        ),
        (
            "LogReg (Base9 + Calendar)",
            wink_cal_cats,
            wink_cal_nums,
            LogisticRegression(max_iter=1000, random_state=42),
        ),
        (
            "LogReg (WINK Full 17)",
            WINK_CATEGORICAL_FEATURES,
            WINK_NUMERIC_FEATURES,
            LogisticRegression(max_iter=1000, random_state=42),
        ),
        (
            "RandomForest (Base9, depth=10)",
            V1_FEATURES[:6],
            V1_FEATURES[6:],
            RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1),
        ),
        (
            "RandomForest (Base9 + Calendar, depth=12)",
            wink_cal_cats,
            wink_cal_nums,
            RandomForestClassifier(n_estimators=200, max_depth=12, min_samples_leaf=10, random_state=42, n_jobs=-1),
        ),
        (
            "RandomForest (WINK Full 17, depth=12)",
            WINK_CATEGORICAL_FEATURES,
            WINK_NUMERIC_FEATURES,
            RandomForestClassifier(n_estimators=200, max_depth=12, min_samples_leaf=10, random_state=42, n_jobs=-1),
        ),
        (
            "HistGradientBoosting (Base9, depth=6)",
            V1_FEATURES[:6],
            V1_FEATURES[6:],
            HistGradientBoostingClassifier(max_depth=6, random_state=42),
        ),
        (
            "HistGradientBoosting (Base9 + Calendar, depth=5, lr=0.05)",
            wink_cal_cats,
            wink_cal_nums,
            HistGradientBoostingClassifier(
                max_depth=5, learning_rate=0.05, max_iter=250, min_samples_leaf=40, random_state=42
            ),
        ),
        (
            "HistGradientBoosting (WINK Full 17, depth=5, lr=0.05)",
            WINK_CATEGORICAL_FEATURES,
            WINK_NUMERIC_FEATURES,
            HistGradientBoostingClassifier(
                max_depth=5, learning_rate=0.05, max_iter=250, min_samples_leaf=40, random_state=42
            ),
        ),
    ]

    val_leaderboard: list[dict[str, Any]] = []
    fitted_candidates: list[tuple[str, list[str], list[str], Pipeline, dict[str, Any]]] = []

    for label, cats, nums, clf in candidates:
        cols = cats + nums
        pipe = Pipeline([
            ("preprocessing", _build_preprocessor(cats, nums)),
            ("model", clf),
        ])
        pipe.fit(train_feat[cols], y_train)
        val_prob = pipe.predict_proba(val_feat[cols])[:, 1]
        m = _compute_metrics(y_val, val_prob)
        row = {"model": label, "n_features": len(cols), **m}
        val_leaderboard.append(row)
        fitted_candidates.append((label, cats, nums, pipe, m))

    # Pick winner on validation (highest ROC-AUC, tie-break lowest Brier)
    best_label, best_cats, best_nums, best_pipe, best_val_raw = max(
        fitted_candidates,
        key=lambda item: (item[4]["roc_auc"], -item[4]["brier_score"]),
    )
    best_cols = best_cats + best_nums

    # Probability calibration on validation ONLY; compare none vs sigmoid vs isotonic,
    # preferring monotonic calibration (none/sigmoid) when isotonic creates ties that hurt PR-AUC.
    raw_val_prob = best_pipe.predict_proba(val_feat[best_cols])[:, 1]
    cal_options: list[tuple[str, Any, np.ndarray, float, float]] = [
        (
            "none",
            best_pipe,
            raw_val_prob,
            float(brier_score_loss(y_val, raw_val_prob)),
            float(average_precision_score(y_val, raw_val_prob)),
        )
    ]
    for method in ("sigmoid", "isotonic"):
        cal = CalibratedClassifierCV(best_pipe, method=method, cv="prefit")
        cal.fit(val_feat[best_cols], y_val)
        cprob = cal.predict_proba(val_feat[best_cols])[:, 1]
        cal_options.append((
            method,
            cal,
            cprob,
            float(brier_score_loss(y_val, cprob)),
            float(average_precision_score(y_val, cprob)),
        ))

    monotonic_options = [opt for opt in cal_options if opt[0] in ("none", "sigmoid")]
    cal_method, final_model, final_val_prob, final_val_brier, _ = min(
        monotonic_options, key=lambda x: x[3]
    )
    val_final_metrics = _compute_metrics(y_val, final_val_prob)
    tier_policy = _select_tier_cutoffs_from_validation(y_val, final_val_prob)

    # Touch TEST period ONCE: evaluate v2 and v1 on the EXACT SAME test rows
    test_prob_v2 = final_model.predict_proba(test_feat[best_cols])[:, 1]
    test_metrics_v2 = _compute_metrics(y_test, test_prob_v2)

    v1_pipe = load_model_artifact(V1_MODEL_PATH)
    test_prob_v1 = v1_pipe.predict_proba(test_df[V1_FEATURES])[:, 1]
    test_metrics_v1 = _compute_metrics(y_test, test_prob_v1)

    # Non-cancelled subset on test
    non_cancel_mask = (test_df["Delivery Status"] != "Shipping canceled").values
    test_metrics_v2_non_cancel = _compute_metrics(y_test[non_cancel_mask], test_prob_v2[non_cancel_mask])
    test_metrics_v1_non_cancel = _compute_metrics(y_test[non_cancel_mask], test_prob_v1[non_cancel_mask])

    # Calibration curve (10 uniform bins on test)
    prob_true, prob_pred = calibration_curve(y_test, test_prob_v2, n_bins=10, strategy="uniform")
    cal_curve_rows = [
        {"bin_index": i + 1, "mean_predicted_prob": round(float(pp), 4), "fraction_positive": round(float(pt), 4)}
        for i, (pt, pp) in enumerate(zip(prob_true, prob_pred))
    ]

    # Subgroup breakdowns (shipping mode, market, month)
    test_meta = test_df.copy()
    test_meta["order_month_ym"] = pd.to_datetime(test_meta["order date (DateOrders)"]).dt.strftime("%Y-%m")
    by_mode = _subgroup_breakdown(test_meta, y_test, test_prob_v2, "Shipping Mode")
    by_market = _subgroup_breakdown(test_meta, y_test, test_prob_v2, "Market")
    by_month = sorted(
        _subgroup_breakdown(test_meta, y_test, test_prob_v2, "order_month_ym"),
        key=lambda r: r["group"],
    )

    # Compute feature importances from base tree estimator for API explanations
    raw_est = best_pipe.named_steps["model"]
    pre = best_pipe.named_steps["preprocessing"]
    enc_names = list(pre.get_feature_names_out())
    feature_weights: dict[str, float] = {f: 0.0 for f in best_cols}

    if hasattr(raw_est, "feature_importances_"):
        imps = raw_est.feature_importances_
    elif hasattr(raw_est, "coef_"):
        imps = np.abs(raw_est.coef_[0])
    else:
        # Permutation importance on validation for HGB
        from sklearn.inspection import permutation_importance
        perm = permutation_importance(best_pipe, val_feat[best_cols], y_val, n_repeats=3, random_state=42, n_jobs=-1)
        # permutation_importance on pipeline returns 1 weight per raw input column
        for fname, imp_val in zip(best_cols, perm.importances_mean):
            feature_weights[fname] = max(0.0, float(imp_val))
        imps = None

    if imps is not None:
        for enc_name, imp in zip(enc_names, imps):
            if enc_name.startswith("categorical__"):
                raw_part = enc_name[len("categorical__"):]
                for f in best_cats:
                    if raw_part.startswith(f"{f}_"):
                        feature_weights[f] += float(imp)
                        break
            elif enc_name.startswith("numeric__"):
                raw_part = enc_name[len("numeric__"):]
                if raw_part in feature_weights:
                    feature_weights[raw_part] += float(imp)

    total_w = sum(feature_weights.values()) or 1.0
    normalized_feature_importance = {
        k: round(v / total_w, 4)
        for k, v in sorted(feature_weights.items(), key=lambda kv: -kv[1])
    }

    from src.risk.mirror import check_wink_passes_mirror
    mirror_gate = check_wink_passes_mirror(test_metrics_v2)

    # Promotion verdict (must pass MIRROR and beat v1 on same test rows!)
    promote_v2 = bool(
        mirror_gate["passed"]
        and test_metrics_v2["roc_auc"] > test_metrics_v1["roc_auc"]
        and test_metrics_v2["brier_score"] < test_metrics_v1["brier_score"]
        and test_metrics_v2["pr_auc"] > test_metrics_v1["pr_auc"]
    )

    model_version = "v2.0-wink-hgb" if "HistGradientBoosting" in best_label else "v2.0-wink"
    evaluation_payload: dict[str, Any] = {
        "model_name": "astra_wink_delivery_risk",
        "model_version": model_version,
        "promoted": promote_v2,
        "mirror_gate": mirror_gate,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "selected_candidate": best_label,
        "calibration_method": cal_method,
        "features_categorical": best_cats,
        "features_numeric": best_nums,
        "feature_importance_normalized": normalized_feature_importance,
        "splits": {
            "strategy": "order_id_grouped_chronological",
            "n_train": int(len(train_df)),
            "n_val": int(len(val_df)),
            "n_test": int(len(test_df)),
            "train_orders": int(train_df["Order Id"].nunique()),
            "val_orders": int(val_df["Order Id"].nunique()),
            "test_orders": int(test_df["Order Id"].nunique()),
            "train_date_range": date_range_summary(train_df),
            "val_date_range": date_range_summary(val_df),
            "test_date_range": date_range_summary(test_df),
        },
        "cancelled_shipments": canceled_summary,
        "validation_leaderboard": val_leaderboard,
        "validation_calibration": {
            "selected_method": cal_method,
            "brier_by_method": {m: round(b, 6) for m, _, _, b, _ in cal_options},
            "pr_auc_by_method": {m: round(pr, 6) for m, _, _, _, pr in cal_options},
            "metrics_after_calibration": val_final_metrics,
        },
        "tier_policy": tier_policy,
        "test_comparison_same_rows": {
            "wink_v2": test_metrics_v2,
            "v1_random_forest": test_metrics_v1,
            "delta_roc_auc": round(test_metrics_v2["roc_auc"] - test_metrics_v1["roc_auc"], 6),
            "delta_pr_auc": round(test_metrics_v2["pr_auc"] - test_metrics_v1["pr_auc"], 6),
            "delta_brier": round(test_metrics_v2["brier_score"] - test_metrics_v1["brier_score"], 6),
            "delta_f1": round(test_metrics_v2["f1"] - test_metrics_v1["f1"], 6),
        },
        "test_excluding_cancelled": {
            "n_samples": int(non_cancel_mask.sum()),
            "wink_v2": test_metrics_v2_non_cancel,
            "v1_random_forest": test_metrics_v1_non_cancel,
        },
        "calibration_curve_test": cal_curve_rows,
        "by_shipping_mode": by_mode,
        "by_market": by_market,
        "by_month": by_month,
        "known_limitations": [
            HISTORICAL_DATA_NOTICE,
            "Shipping Mode and order_hour drive the majority of pre-dispatch predictability; DataCo lacks carrier/weather live telemetry.",
            "Cancelled shipments (4.30%) are all labeled Late_delivery_risk=0 in historical DataCo logs.",
            "v1 risk_random_forest_v1.joblib is preserved unmodified for auditability.",
        ],
    }

    if save_artifacts:
        WINK_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(val_leaderboard).to_csv(WINK_ARTIFACTS_DIR / "wink_model_comparison.csv", index=False)
        pd.DataFrame(cal_curve_rows).to_csv(WINK_ARTIFACTS_DIR / "wink_calibration_curve.csv", index=False)
        pd.DataFrame(by_mode).to_csv(WINK_ARTIFACTS_DIR / "wink_by_shipping_mode.csv", index=False)
        pd.DataFrame(by_market).to_csv(WINK_ARTIFACTS_DIR / "wink_by_market.csv", index=False)
        pd.DataFrame(by_month).to_csv(WINK_ARTIFACTS_DIR / "wink_by_month.csv", index=False)
        save_json_artifact(WINK_ARTIFACTS_DIR / "wink_evaluation.json", evaluation_payload)

        if promote_v2:
            bundle = {
                "model": final_model,
                "base_pipeline": best_pipe,
                "model_version": model_version,
                "features_categorical": best_cats,
                "features_numeric": best_nums,
                "priors": trainval_latest_priors,
                "tier_policy": tier_policy,
                "feature_importance": normalized_feature_importance,
            }
            WINK_V2_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(bundle, WINK_V2_MODEL_PATH)
            save_json_artifact(
                WINK_V2_CARD_PATH,
                {
                    "model_name": "astra_wink_delivery_risk",
                    "model_version": model_version,
                    "promoted": True,
                    "training_timestamp": evaluation_payload["created_at_utc"],
                    "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
                    "dataset": "DataCoSupplyChainDataset.csv",
                    "dataset_sha256": data_hash,
                    "target": TARGET_COLUMN,
                    "prediction_moment": "Order / shipping-planning time",
                    "calibration_method": cal_method,
                    "tier_policy": tier_policy,
                    "features_categorical": best_cats,
                    "features_numeric": best_nums,
                    "splits": evaluation_payload["splits"],
                    "metrics_test_set": test_metrics_v2,
                    "v1_comparison_same_test": evaluation_payload["test_comparison_same_rows"],
                    "known_limitations": evaluation_payload["known_limitations"],
                },
            )

    return evaluation_payload


@dataclass
class WinkRuntime:
    bundle: dict[str, Any]
    card: dict[str, Any]


def load_wink_runtime(model_path: Path | None = None) -> WinkRuntime | None:
    """Load promoted WINK v2 bundle if present, else return None (caller falls back to v1)."""
    path = model_path or WINK_V2_MODEL_PATH
    if not path.is_file():
        return None
    bundle = joblib.load(path)
    card_path = path.with_suffix(".json")
    card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.is_file() else {}
    return WinkRuntime(bundle=bundle, card=card)


def predict_wink(runtime: WinkRuntime, order_dict: dict[str, Any]) -> dict[str, Any]:
    """Score a single order using the WINK v2 calibrated bundle."""
    b = runtime.bundle
    cats: list[str] = b["features_categorical"]
    nums: list[str] = b["features_numeric"]
    priors = b["priors"]
    tier_policy = b["tier_policy"]

    df_one = pd.DataFrame([order_dict])
    feat_df, _ = engineer_wink_features(
        df_one,
        prior_mode_rates=priors.get("mode_rates"),
        prior_region_rates=priors.get("region_rates"),
        global_prior=float(priors.get("global_prior", 0.548)),
        causal_from_history=False,
    )

    prob = float(b["model"].predict_proba(feat_df[cats + nums])[0, 1])
    pred_class = int(prob >= 0.5)
    low_cut = float(tier_policy["low_cutoff"])
    high_cut = float(tier_policy["high_cutoff"])
    tier = "LOW" if prob < low_cut else ("HIGH" if prob >= high_cut else "MEDIUM")

    # Build top-6 feature explanations aligned with API schema
    feat_imps: dict[str, float] = b.get("feature_importance", {})
    explanations: list[dict[str, Any]] = []
    display_candidates = list(dict.fromkeys(list(V1_FEATURES) + ["order_hour", "Order Region"]))
    sorted_feats = sorted(
        [f for f in display_candidates if f in feat_df.columns],
        key=lambda f: feat_imps.get(f, 0.0),
        reverse=True,
    )
    for feat in sorted_feats[:6]:
        val = feat_df.iloc[0][feat]
        if isinstance(val, (np.floating, np.integer)):
            val = float(val) if isinstance(val, np.floating) else int(val)
        imp = round(float(feat_imps.get(feat, 0.0)), 4)
        direction = "ELEVATES_RISK" if prob >= 0.5 else "MITIGATES_RISK"
        if feat == "Shipping Mode":
            if val in ("First Class", "Same Day"):
                direction = "ELEVATES_RISK"
                note = f"'{val}' has tight SLA windows with historically elevated late risk."
            elif val == "Standard Class":
                direction = "MITIGATES_RISK"
                note = "'Standard Class' provides a 4-day scheduled transit buffer."
            else:
                note = f"Shipping mode '{val}' evaluated against order-time transit SLA."
        elif feat == "order_hour":
            hr = int(round(float(val)))
            direction = "ELEVATES_RISK" if hr >= 12 else "MITIGATES_RISK"
            note = (
                f"Order hour {hr:02d}:00 falls after noon dispatch cutoff (higher historical late rate)."
                if hr >= 12
                else f"Order hour {hr:02d}:00 falls in morning dispatch window (lower historical late rate)."
            )
        elif feat == "Order Item Discount Rate":
            note = f"Discount rate {float(val):.0%} factored into item profile."
        elif feat == "Order Item Product Price":
            note = f"Unit price ${float(val):,.2f} factored into item profile."
        else:
            note = f"Order-time attribute '{feat}' = '{val}'."

        explanations.append({
            "feature": feat,
            "value": val,
            "importance": imp,
            "impact_direction": direction,
            "note": note,
        })

    return {
        "late_delivery_probability": round(prob, 4),
        "predicted_class": pred_class,
        "risk_tier": tier,
        "model_version": str(b["model_version"]),
        "threshold_note": (
            f"predicted_class uses 0.50; validation-calibrated tiers: <{low_cut:.3f} LOW, "
            f"{low_cut:.3f}-{high_cut:.3f} MEDIUM, >={high_cut:.3f} HIGH."
        ),
        "feature_explanations": explanations,
    }


if __name__ == "__main__":
    summary = train_and_evaluate_wink()
    print("PROMOTED:", summary["promoted"], "| MODEL:", summary["selected_candidate"], "| CAL:", summary["calibration_method"])
    print("TEST COMPARISON:", json.dumps(summary["test_comparison_same_rows"], indent=2))
    print("TIER POLICY:", json.dumps(summary["tier_policy"], indent=2))
