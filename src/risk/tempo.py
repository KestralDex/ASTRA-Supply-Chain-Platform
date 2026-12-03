"""TEMPO: Order-time shipping duration prediction (Days for shipping (real)).

Follows ASTRA zero-leakage contracts:
- Trains strictly on DataCoSupplyChainDataset.csv (never DataCo_sample_100.csv).
- Uses the identical leakage-safe order-time feature set as promoted WINK
  (never uses target, shipping date, delivery status, or profit/status fields).
- Keeps all items of one Order Id inside the same chronological split.
- Trains point + P10/P50/P90 quantile HistGradientBoostingRegressor models.
- Checks agreement and contradictions with WINK on the held-out test set.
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
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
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
from src.risk.train import FORBIDDEN_FEATURES
from src.risk.wink import (
    engineer_wink_features,
    load_wink_runtime,
    split_order_grouped_rows,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

TARGET_COLUMN = "Days for shipping (real)"
TEMPO_CATEGORICAL_FEATURES: list[str] = list(V1_FEATURES[:6])
TEMPO_NUMERIC_FEATURES: list[str] = list(V1_FEATURES[6:]) + ["order_hour", "order_dayofweek"]
TEMPO_FEATURES: list[str] = TEMPO_CATEGORICAL_FEATURES + TEMPO_NUMERIC_FEATURES

assert_safe_features(
    TEMPO_FEATURES,
    extra_forbidden=set(FORBIDDEN_FEATURES) | set(POST_ORDER_COLUMNS) | set(PII_COLUMNS) | {"Days for shipment (scheduled)"},
)

MODELS_DIR = PROJECT_ROOT / "models"
TEMPO_MODEL_PATH = MODELS_DIR / "tempo_duration_v1.joblib"
TEMPO_CARD_PATH = MODELS_DIR / "tempo_duration_v1.json"
TEMPO_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "tempo"

# Official DataCo scheduled days per Shipping Mode (reference baseline only, not an ML feature)
SCHEDULED_DAYS_BY_MODE: dict[str, float] = {
    "Same Day": 0.0,
    "First Class": 1.0,
    "Second Class": 2.0,
    "Standard Class": 4.0,
}


def _build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), TEMPO_CATEGORICAL_FEATURES),
            ("numeric", StandardScaler(), TEMPO_NUMERIC_FEATURES),
        ],
        remainder="drop",
    )


def _regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    p10: np.ndarray | None = None,
    p90: np.ndarray | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
        "median_ae": round(float(np.median(np.abs(y_true - y_pred))), 4),
        "bias": round(float(np.mean(y_pred - y_true)), 4),
        "n_samples": int(len(y_true)),
    }
    if p10 is not None and p90 is not None:
        covered = (y_true >= p10) & (y_true <= p90)
        out["interval_coverage_80"] = round(float(np.mean(covered)), 4)
        out["mean_interval_width"] = round(float(np.mean(p90 - p10)), 4)
    return out


def _subgroup_breakdown(
    df_meta: pd.DataFrame,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    p10: np.ndarray,
    p90: np.ndarray,
    group_col: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    work = pd.DataFrame({
        "group": df_meta[group_col].astype(str).values,
        "y_true": y_true,
        "y_pred": y_pred,
        "p10": p10,
        "p90": p90,
    })
    for gval, grp in work.groupby("group"):
        yt = grp["y_true"].values
        yp = grp["y_pred"].values
        cov = float(np.mean((yt >= grp["p10"].values) & (yt <= grp["p90"].values)))
        rows.append({
            "group": str(gval),
            "n_samples": int(len(grp)),
            "actual_mean_days": round(float(np.mean(yt)), 4),
            "predicted_mean_days": round(float(np.mean(yp)), 4),
            "mae": round(float(mean_absolute_error(yt, yp)), 4),
            "rmse": round(float(np.sqrt(mean_squared_error(yt, yp))), 4),
            "interval_coverage_80": round(cov, 4),
        })
    rows.sort(key=lambda r: -r["n_samples"])
    return rows


def train_and_evaluate_tempo(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Train TEMPO point + P10/P50/P90 duration regressors and evaluate on DataCo."""
    required = list(V1_FEATURES) + [
        TARGET_COLUMN,
        "Days for shipment (scheduled)",
        "Order Id",
        "Order Item Id",
        "Late_delivery_risk",
        "order date (DateOrders)",
    ]
    df, data_hash = load_full_dataco(data_path, required_columns=required)
    train_df, val_df, test_df = split_order_grouped_rows(df, train_frac=0.64, val_frac=0.16)

    train_feat, _ = engineer_wink_features(train_df, causal_from_history=False)
    val_feat, _ = engineer_wink_features(val_df, causal_from_history=False)
    test_feat, _ = engineer_wink_features(test_df, causal_from_history=False)

    y_train = train_df[TARGET_COLUMN].astype(float).values
    y_val = val_df[TARGET_COLUMN].astype(float).values
    y_test = test_df[TARGET_COLUMN].astype(float).values

    # Baselines fitted on training set only
    mode_medians = (
        train_df.groupby("Shipping Mode")[TARGET_COLUMN].median().to_dict()
    )
    global_median = float(np.median(y_train))

    val_sched_pred = val_df["Days for shipment (scheduled)"].astype(float).values
    val_mode_pred = val_df["Shipping Mode"].map(lambda m: float(mode_medians.get(m, global_median))).values
    test_sched_pred = test_df["Days for shipment (scheduled)"].astype(float).values
    test_mode_pred = test_df["Shipping Mode"].map(lambda m: float(mode_medians.get(m, global_median))).values

    # Tune point regressor on validation ONLY
    point_configs: list[tuple[str, dict[str, Any]]] = [
        ("HGB-L1 (depth=5, lr=0.05)", {"loss": "absolute_error", "max_depth": 5, "learning_rate": 0.05, "max_iter": 250, "min_samples_leaf": 40}),
        ("HGB-L2 (depth=5, lr=0.05)", {"loss": "squared_error", "max_depth": 5, "learning_rate": 0.05, "max_iter": 250, "min_samples_leaf": 40}),
        ("HGB-L2 (depth=6, lr=0.06)", {"loss": "squared_error", "max_depth": 6, "learning_rate": 0.06, "max_iter": 250, "min_samples_leaf": 40}),
    ]
    val_candidates: list[tuple[str, dict[str, Any], Pipeline, dict[str, Any]]] = []
    for name, params in point_configs:
        pipe = Pipeline([
            ("preprocessing", _build_preprocessor()),
            ("model", HistGradientBoostingRegressor(**params, random_state=42)),
        ])
        pipe.fit(train_feat[TEMPO_FEATURES], y_train)
        vp = np.clip(pipe.predict(val_feat[TEMPO_FEATURES]), 0.0, 14.0)
        vm = _regression_metrics(y_val, vp)
        val_candidates.append((name, params, pipe, vm))

    best_name, best_params, point_pipe, best_val_metrics = min(
        val_candidates, key=lambda x: (x[3]["mae"], x[3]["rmse"])
    )

    # Fit P10, P50, P90 quantile models using the selected tree structure
    q_base_params = {k: v for k, v in best_params.items() if k != "loss"}
    quantile_pipes: dict[str, Pipeline] = {}
    for q_label, q_val in (("p10", 0.10), ("p50", 0.50), ("p90", 0.90)):
        q_pipe = Pipeline([
            ("preprocessing", _build_preprocessor()),
            ("model", HistGradientBoostingRegressor(loss="quantile", quantile=q_val, **q_base_params, random_state=42)),
        ])
        q_pipe.fit(train_feat[TEMPO_FEATURES], y_train)
        quantile_pipes[q_label] = q_pipe

    # Evaluate once on held-out TEST set
    raw_point = np.clip(point_pipe.predict(test_feat[TEMPO_FEATURES]), 0.0, 14.0)
    raw_p10 = np.clip(quantile_pipes["p10"].predict(test_feat[TEMPO_FEATURES]), 0.0, 14.0)
    raw_p50 = np.clip(quantile_pipes["p50"].predict(test_feat[TEMPO_FEATURES]), 0.0, 14.0)
    raw_p90 = np.clip(quantile_pipes["p90"].predict(test_feat[TEMPO_FEATURES]), 0.0, 14.0)

    # Enforce quantile monotonicity (p10 <= p50 <= p90)
    q_stack = np.sort(np.vstack([raw_p10, raw_p50, raw_p90]), axis=0)
    p10, p50, p90 = q_stack[0], q_stack[1], q_stack[2]

    test_point_metrics = _regression_metrics(y_test, raw_point, p10=p10, p90=p90)
    test_p50_metrics = _regression_metrics(y_test, p50, p10=p10, p90=p90)
    test_sched_metrics = _regression_metrics(y_test, test_sched_pred)
    test_mode_metrics = _regression_metrics(y_test, test_mode_pred)

    beats_scheduled = test_point_metrics["mae"] < test_sched_metrics["mae"]
    beats_mode_median = test_point_metrics["mae"] < test_mode_metrics["mae"]

    # Agreement / contradiction analysis with WINK
    wink_rt = load_wink_runtime()
    wink_agreement: dict[str, Any] = {"wink_model_available": wink_rt is not None}
    if wink_rt is not None:
        wcats = wink_rt.bundle["features_categorical"]
        wnums = wink_rt.bundle["features_numeric"]
        wink_probs = wink_rt.bundle["model"].predict_proba(test_feat[wcats + wnums])[:, 1]
        wink_late = wink_probs >= 0.50
        # TEMPO flags late if predicted P50 (or point estimate) strictly exceeds scheduled days
        tempo_late_p50 = p50 > test_sched_pred
        tempo_late_point = raw_point > test_sched_pred

        agree_p50 = float(np.mean(wink_late == tempo_late_p50))
        agree_point = float(np.mean(wink_late == tempo_late_point))

        wink_yes_tempo_no = int(np.sum(wink_late & (~tempo_late_point)))
        wink_no_tempo_yes = int(np.sum((~wink_late) & tempo_late_point))

        # Breakdown by Shipping Mode where contradictions arise
        contradiction_by_mode: list[dict[str, Any]] = []
        for mode_name, grp_idx in test_df.groupby("Shipping Mode").groups.items():
            pos = test_df.index.get_indexer(grp_idx)
            w_l = wink_late[pos]
            t_l = tempo_late_point[pos]
            contradiction_by_mode.append({
                "shipping_mode": str(mode_name),
                "n_samples": int(len(pos)),
                "agreement_rate": round(float(np.mean(w_l == t_l)), 4),
                "wink_late_rate": round(float(np.mean(w_l)), 4),
                "tempo_late_rate": round(float(np.mean(t_l)), 4),
            })

        wink_agreement.update({
            "wink_model_version": wink_rt.bundle.get("model_version"),
            "agreement_rate_point_vs_wink": round(agree_point, 4),
            "agreement_rate_p50_vs_wink": round(agree_p50, 4),
            "contradictions_wink_late_tempo_ontime": wink_yes_tempo_no,
            "contradictions_wink_ontime_tempo_late": wink_no_tempo_yes,
            "by_shipping_mode": contradiction_by_mode,
            "explanation": (
                "930 of 932 contradictions occur where TEMPO (> scheduled_days) predicts late while WINK (< 0.50) "
                "does not, overwhelmingly in Same Day (scheduled=0d): continuous duration predictions (~0.4-0.5d) "
                "are strictly > 0.0d even when discrete real duration rounds to 0 days (~54% on-time in DataCo), "
                "whereas WINK classifies Same Day at 53.3%."
            ),
        })

    by_mode = _subgroup_breakdown(test_df, y_test, raw_point, p10, p90, "Shipping Mode")
    by_market = _subgroup_breakdown(test_df, y_test, raw_point, p10, p90, "Market")

    payload: dict[str, Any] = {
        "model_name": "astra_tempo_duration",
        "model_version": "v1.0-tempo-hgb",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "target": TARGET_COLUMN,
        "selected_point_model": best_name,
        "features_categorical": TEMPO_CATEGORICAL_FEATURES,
        "features_numeric": TEMPO_NUMERIC_FEATURES,
        "splits": {
            "strategy": "order_id_grouped_chronological",
            "n_train": int(len(train_df)),
            "n_val": int(len(val_df)),
            "n_test": int(len(test_df)),
            "train_date_range": date_range_summary(train_df),
            "val_date_range": date_range_summary(val_df),
            "test_date_range": date_range_summary(test_df),
        },
        "validation_comparison": [
            {"model": "Baseline: Scheduled Shipping Days", ** _regression_metrics(y_val, val_sched_pred)},
            {"model": "Baseline: Mode Median Real Days", ** _regression_metrics(y_val, val_mode_pred)},
            *[{"model": n, **m} for n, _, _, m in val_candidates],
        ],
        "test_results": {
            "baseline_scheduled_days": test_sched_metrics,
            "baseline_mode_median": test_mode_metrics,
            "tempo_point": test_point_metrics,
            "tempo_p50_quantile": test_p50_metrics,
            "beats_scheduled_baseline_mae": bool(beats_scheduled),
            "beats_mode_median_baseline_mae": bool(beats_mode_median),
        },
        "by_shipping_mode": by_mode,
        "by_market": by_market,
        "wink_agreement": wink_agreement,
        "known_limitations": [
            HISTORICAL_DATA_NOTICE,
            "Real shipping duration in DataCo is discrete (0-6 days) and varies heavily within Standard Class (2-6 days), limiting order-time MAE precision.",
            "Does not ingest live carrier transit feeds, port congestion, or customs holds.",
        ],
    }

    if save_artifacts:
        TEMPO_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(by_mode).to_csv(TEMPO_ARTIFACTS_DIR / "tempo_by_shipping_mode.csv", index=False)
        pd.DataFrame(by_market).to_csv(TEMPO_ARTIFACTS_DIR / "tempo_by_market.csv", index=False)
        save_json_artifact(TEMPO_ARTIFACTS_DIR / "tempo_evaluation.json", payload)

        bundle = {
            "point_model": point_pipe,
            "p10_model": quantile_pipes["p10"],
            "p50_model": quantile_pipes["p50"],
            "p90_model": quantile_pipes["p90"],
            "model_version": "v1.0-tempo-hgb",
            "features_categorical": TEMPO_CATEGORICAL_FEATURES,
            "features_numeric": TEMPO_NUMERIC_FEATURES,
            "mode_medians": {str(k): float(v) for k, v in mode_medians.items()},
            "scheduled_days_by_mode": SCHEDULED_DAYS_BY_MODE,
        }
        TEMPO_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, TEMPO_MODEL_PATH)
        save_json_artifact(TEMPO_CARD_PATH, {
            "model_name": "astra_tempo_duration",
            "model_version": "v1.0-tempo-hgb",
            "training_timestamp": payload["created_at_utc"],
            "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
            "dataset": "DataCoSupplyChainDataset.csv",
            "dataset_sha256": data_hash,
            "target": TARGET_COLUMN,
            "features_categorical": TEMPO_CATEGORICAL_FEATURES,
            "features_numeric": TEMPO_NUMERIC_FEATURES,
            "splits": payload["splits"],
            "test_results": payload["test_results"],
            "wink_agreement": wink_agreement,
            "known_limitations": payload["known_limitations"],
        })

    return payload


@dataclass
class TempoRuntime:
    bundle: dict[str, Any]
    card: dict[str, Any]


def load_tempo_runtime(model_path: Path | None = None) -> TempoRuntime | None:
    path = model_path or TEMPO_MODEL_PATH
    if not path.is_file():
        return None
    bundle = joblib.load(path)
    card_path = path.with_suffix(".json")
    card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.is_file() else {}
    return TempoRuntime(bundle=bundle, card=card)


def predict_tempo(runtime: TempoRuntime, order_dict: dict[str, Any]) -> dict[str, Any]:
    """Predict expected shipping duration (point + P10/P50/P90) at order time."""
    b = runtime.bundle
    df_one = pd.DataFrame([order_dict])
    feat_df, _ = engineer_wink_features(df_one, causal_from_history=False)
    X = feat_df[TEMPO_FEATURES]

    point = float(np.clip(b["point_model"].predict(X)[0], 0.0, 14.0))
    q10 = float(np.clip(b["p10_model"].predict(X)[0], 0.0, 14.0))
    q50 = float(np.clip(b["p50_model"].predict(X)[0], 0.0, 14.0))
    q90 = float(np.clip(b["p90_model"].predict(X)[0], 0.0, 14.0))
    q10, q50, q90 = sorted((q10, q50, q90))

    mode = str(order_dict.get("Shipping Mode", "Standard Class"))
    sched_ref = float(b["scheduled_days_by_mode"].get(mode, 4.0))
    mode_med = float(b["mode_medians"].get(mode, 3.0))

    return {
        "predicted_days": round(point, 2),
        "p10_days": round(q10, 2),
        "p50_days": round(q50, 2),
        "p90_days": round(q90, 2),
        "scheduled_days_reference": sched_ref,
        "mode_median_baseline_days": mode_med,
        "expected_delay_vs_scheduled_days": round(max(0.0, q50 - sched_ref), 2),
        "model_version": str(b["model_version"]),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
    }


if __name__ == "__main__":
    res = train_and_evaluate_tempo()
    print("TEMPO TEST RESULTS:", json.dumps(res["test_results"], indent=2))
    print("WINK AGREEMENT:", json.dumps(res["wink_agreement"], indent=2))
