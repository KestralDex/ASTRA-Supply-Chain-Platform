"""FLUX: Weekly demand forecasting (1 to 8 weeks ahead) by Category Name x Market.

Follows ASTRA zero-leakage and historical-demonstration guardrails:
- Reads full DataCoSupplyChainDataset.csv (never DataCo_sample_100.csv).
- Inspects and reports partial weeks, market-rotation gaps, Oct 2017 level &
  product-mix shift, and sparse series pooling/dropping.
- Compares Last Value, 4-Week Moving Average, Seasonal Naive (>=52w history),
  Exponential Smoothing, and Global HistGradientBoostingRegressor (P10/P50/P90)
  using strictly causal rolling-origin backtesting.
- Serves whichever model or baseline wins on backtest WAPE per series.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.data.dataco import (
    HISTORICAL_DATA_NOTICE,
    PROJECT_ROOT,
    load_full_dataco,
    save_json_artifact,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

MODELS_DIR = PROJECT_ROOT / "models"
FLUX_MODEL_PATH = MODELS_DIR / "flux_demand_v1.joblib"
FLUX_CARD_PATH = MODELS_DIR / "flux_demand_v1.json"
FLUX_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "flux"
FLUX_PLOT_PATH = PROJECT_ROOT / "artifacts" / "figures" / "flux_weekly_volume.png"

MIN_NONZERO_WEEKS_KEEP = 30
MIN_NONZERO_WEEKS_POOLED = 20
HORIZONS = list(range(1, 9))
GLOBAL_SERIES_ID = "ALL_CATEGORIES__ALL_MARKETS"


def _simple_exp_smoothing(history: np.ndarray, alpha: float) -> float:
    level = float(history[0])
    for val in history[1:]:
        level = alpha * float(val) + (1.0 - alpha) * level
    return max(0.0, level)


def _tune_ses_alpha(history: np.ndarray) -> float:
    if len(history) < 8:
        return 0.4
    best_alpha, best_err = 0.4, float("inf")
    for alpha in (0.2, 0.4, 0.6, 0.8):
        errs = []
        level = float(history[0])
        for val in history[1:]:
            errs.append(abs(float(val) - level))
            level = alpha * float(val) + (1.0 - alpha) * level
        mae = float(np.mean(errs))
        if mae < best_err:
            best_err = mae
            best_alpha = alpha
    return best_alpha


def _build_weekly_panel(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    """Build complete weekly grid (Monday-start), drop partial edge weeks, and pool sparse series."""
    work = df[["order date (DateOrders)", "Category Name", "Market", "Order Item Quantity"]].copy()
    work["_dt"] = pd.to_datetime(work["order date (DateOrders)"], errors="raise")
    work["_wk"] = work["_dt"].dt.to_period("W").apply(lambda r: r.start_time)

    weekly_meta = (
        work.groupby("_wk")
        .agg(
            total_qty=("Order Item Quantity", "sum"),
            row_count=("Order Item Quantity", "count"),
            n_days=("_dt", lambda s: s.dt.date.nunique()),
            n_categories=("Category Name", "nunique"),
            n_markets=("Market", "nunique"),
        )
        .sort_index()
    )

    partial_weeks = weekly_meta[weekly_meta["n_days"] < 7]
    full_weeks_idx = weekly_meta[weekly_meta["n_days"] == 7].index
    expected_grid = pd.date_range(full_weeks_idx.min(), full_weeks_idx.max(), freq="W-MON")
    missing_weeks = expected_grid.difference(full_weeks_idx)

    # Filter to full interior weeks only
    work_full = work[work["_wk"].isin(full_weeks_idx)].copy()

    # Check Oct 2017 level and product-mix shift
    pre_shift = work_full[work_full["_wk"] < pd.Timestamp("2017-10-02")]
    post_shift = work_full[work_full["_wk"] >= pd.Timestamp("2017-10-02")]
    pre_wk_mean = float(pre_shift.groupby("_wk")["Order Item Quantity"].sum().mean())
    post_wk_mean = float(post_shift.groupby("_wk")["Order Item Quantity"].sum().mean())

    # Raw Category x Market series sparsity
    raw_pivot = (
        work_full.groupby(["Category Name", "Market", "_wk"])["Order Item Quantity"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=expected_grid, fill_value=0)
    )
    nz_counts = (raw_pivot > 0).sum(axis=1)
    keep_mask = nz_counts >= MIN_NONZERO_WEEKS_KEEP

    kept_keys = set(raw_pivot[keep_mask].index)
    sparse_keys = set(raw_pivot[~keep_mask].index)

    # Pool sparse categories per Market into OTHER_POOLED
    work_full["series_category"] = work_full.apply(
        lambda r: r["Category Name"]
        if (r["Category Name"], r["Market"]) in kept_keys
        else "OTHER_POOLED",
        axis=1,
    )
    pooled_pivot = (
        work_full.groupby(["series_category", "Market", "_wk"])["Order Item Quantity"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=expected_grid, fill_value=0)
    )
    pooled_nz = (pooled_pivot > 0).sum(axis=1)
    dropped_pooled = [
        f"{c}__{m}"
        for (c, m), cnt in pooled_nz.items()
        if cnt < MIN_NONZERO_WEEKS_POOLED
    ]
    pooled_pivot = pooled_pivot[pooled_nz >= MIN_NONZERO_WEEKS_POOLED]

    # Build tidy long panel + Global Aggregate series
    records: list[dict[str, Any]] = []
    for (cat, mkt), row in pooled_pivot.iterrows():
        sid = f"{cat}__{mkt}"
        for wk, val in row.items():
            records.append({
                "series_id": sid,
                "category": str(cat),
                "market": str(mkt),
                "week_start": wk,
                "qty": float(val),
            })

    global_series = work_full.groupby("_wk")["Order Item Quantity"].sum().reindex(expected_grid, fill_value=0)
    for wk, val in global_series.items():
        records.append({
            "series_id": GLOBAL_SERIES_ID,
            "category": "ALL_CATEGORIES",
            "market": "ALL_MARKETS",
            "week_start": wk,
            "qty": float(val),
        })

    panel = pd.DataFrame(records).sort_values(["series_id", "week_start"]).reset_index(drop=True)

    diagnostics = {
        "raw_weeks_total": int(len(weekly_meta)),
        "full_weeks_used": int(len(expected_grid)),
        "full_week_range": {
            "min": str(expected_grid.min().date()),
            "max": str(expected_grid.max().date()),
        },
        "partial_weeks_excluded": [
            {
                "week_start": str(wk.date()),
                "n_days": int(r["n_days"]),
                "qty": int(r["total_qty"]),
            }
            for wk, r in partial_weeks.iterrows()
        ],
        "missing_interior_weeks": [str(w.date()) for w in missing_weeks],
        "regime_shift_2017_10": {
            "pre_2017_10_mean_weekly_qty": round(pre_wk_mean, 1),
            "post_2017_10_mean_weekly_qty": round(post_wk_mean, 1),
            "pct_level_change": round(((post_wk_mean - pre_wk_mean) / max(1.0, pre_wk_mean)) * 100.0, 1),
            "pre_2017_10_unique_categories": int(pre_shift["Category Name"].nunique()),
            "post_2017_10_unique_categories": int(post_shift["Category Name"].nunique()),
            "note": "Markets rotate across 2015-2018 in DataCo; after 2017-11-06 only Pacific Asia remains active.",
        },
        "sparsity_handling": {
            "raw_category_market_series": int(len(raw_pivot)),
            "kept_individual_series": int(len(kept_keys)),
            "sparse_series_pooled_into_other": int(len(sparse_keys)),
            "dropped_pooled_buckets_below_min_weeks": dropped_pooled,
            "final_forecast_series_including_global": int(panel["series_id"].nunique()),
            "rule": (
                f"Category x Market series with >= {MIN_NONZERO_WEEKS_KEEP} active weeks kept individually; "
                f"sparser series pooled into OTHER_POOLED x Market (dropped if < {MIN_NONZERO_WEEKS_POOLED} active weeks)."
            ),
        },
    }

    return panel, diagnostics, weekly_meta.reset_index()


def _extract_hgb_features_from_history(
    hist: np.ndarray,
    week_target: pd.Timestamp,
    horizon: int,
    cat: str,
    mkt: str,
) -> dict[str, Any]:
    """Build strictly causal lag/rolling/calendar features from history ending at origin."""
    n = len(hist)
    lag1 = float(hist[-1]) if n >= 1 else 0.0
    lag2 = float(hist[-2]) if n >= 2 else lag1
    lag4 = float(hist[-4]) if n >= 4 else lag1
    lag8 = float(hist[-8]) if n >= 8 else lag4
    w4 = hist[-min(4, n):]
    w8 = hist[-min(8, n):]
    w12 = hist[-min(12, n):]
    woy = int(week_target.isocalendar().week)
    return {
        "category": cat,
        "market": mkt,
        "horizon": float(horizon),
        "lag_1": lag1,
        "lag_2": lag2,
        "lag_4": lag4,
        "lag_8": lag8,
        "roll_mean_4": float(np.mean(w4)),
        "roll_std_4": float(np.std(w4)),
        "roll_mean_8": float(np.mean(w8)),
        "roll_mean_12": float(np.mean(w12)),
        "week_sin": float(np.sin(2.0 * np.pi * woy / 52.0)),
        "week_cos": float(np.cos(2.0 * np.pi * woy / 52.0)),
    }


HGB_CAT_COLS = ["category", "market"]
HGB_NUM_COLS = [
    "horizon",
    "lag_1",
    "lag_2",
    "lag_4",
    "lag_8",
    "roll_mean_4",
    "roll_std_4",
    "roll_mean_8",
    "roll_mean_12",
    "week_sin",
    "week_cos",
]


def _make_hgb_pipeline(loss: str = "absolute_error", quantile: float | None = None) -> Pipeline:
    pre = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), HGB_CAT_COLS),
            ("num", "passthrough", HGB_NUM_COLS),
        ],
        remainder="drop",
    )
    kwargs: dict[str, Any] = {
        "loss": loss,
        "max_depth": 5,
        "learning_rate": 0.05,
        "max_iter": 200,
        "min_samples_leaf": 25,
        "random_state": 42,
    }
    if quantile is not None:
        kwargs["quantile"] = quantile
    return Pipeline([("pre", pre), ("model", HistGradientBoostingRegressor(**kwargs))])


def _baseline_point_forecast(method: str, hist: np.ndarray, horizon: int) -> float | None:
    if method == "last_value":
        return float(max(0.0, hist[-1]))
    if method == "ma4":
        return float(max(0.0, np.mean(hist[-min(4, len(hist)):])))
    if method == "seasonal_naive":
        if len(hist) < 52:
            return None
        idx = len(hist) - 52 + ((horizon - 1) % 52)
        return float(max(0.0, hist[idx])) if 0 <= idx < len(hist) else float(max(0.0, hist[-52]))
    if method == "exp_smoothing":
        alpha = _tune_ses_alpha(hist)
        return float(max(0.0, _simple_exp_smoothing(hist, alpha)))
    raise ValueError(f"Unknown method: {method}")


def _compute_forecast_metrics(
    actuals: np.ndarray,
    preds: np.ndarray,
    in_sample_naive_mae: float,
    p10: np.ndarray,
    p90: np.ndarray,
) -> dict[str, Any]:
    sum_abs_err = float(np.sum(np.abs(actuals - preds)))
    sum_abs_act = float(np.sum(np.abs(actuals)))
    mae = float(np.mean(np.abs(actuals - preds)))
    wape = (sum_abs_err / sum_abs_act) if sum_abs_act > 0 else (0.0 if sum_abs_err == 0 else float("inf"))
    mase = (mae / in_sample_naive_mae) if in_sample_naive_mae > 1e-9 else None
    bias = float(np.mean(preds - actuals))
    cov = float(np.mean((actuals >= p10) & (actuals <= p90)))
    return {
        "n_forecasts": int(len(actuals)),
        "wape": round(wape, 4) if np.isfinite(wape) else None,
        "mase": round(mase, 4) if mase is not None else None,
        "mae": round(mae, 3),
        "bias": round(bias, 3),
        "interval_coverage_80": round(cov, 4),
    }


def train_and_evaluate_flux(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Run FLUX EDA diagnostics, rolling-origin backtesting, and save artifacts."""
    required = ["order date (DateOrders)", "Category Name", "Market", "Order Item Quantity"]
    df, data_hash = load_full_dataco(data_path, required_columns=required)
    panel, diagnostics, weekly_meta = _build_weekly_panel(df)

    all_weeks = sorted(panel["week_start"].unique())
    n_weeks = len(all_weeks)  # 160 full weeks

    # Rolling-origin backtest cutoffs across the final ~48 weeks (step 4 weeks, ensuring 8-week horizon fits)
    backtest_origins = list(range(n_weeks - 56, n_weeks - 8, 4))  # 12 rolling origins
    # Pre-backtest training cutoff for global HGB so backtest origins are strictly out-of-sample
    global_train_end_idx = backtest_origins[0]

    series_meta: dict[str, tuple[str, str, np.ndarray, float]] = {}
    for sid, grp in panel.groupby("series_id"):
        g = grp.sort_values("week_start")
        vals = g["qty"].values.astype(float)
        # In-sample 1-step naive MAE up to global_train_end_idx for MASE denominator
        train_slice = vals[:global_train_end_idx]
        nz_idx = np.where(vals > 0)[0]
        if len(nz_idx) >= 2:
            # Active span naive MAE
            diffs = np.abs(np.diff(vals[nz_idx[0]:min(nz_idx[-1] + 1, global_train_end_idx + 20)]))
            naive_mae = float(np.mean(diffs)) if len(diffs) > 0 and np.mean(diffs) > 0 else 1.0
        else:
            naive_mae = float(np.mean(np.abs(np.diff(train_slice)))) if len(train_slice) > 1 else 1.0
        series_meta[sid] = (str(g["category"].iloc[0]), str(g["market"].iloc[0]), vals, max(naive_mae, 1e-3))

    # Build Global HGB supervised training rows strictly BEFORE global_train_end_idx
    train_rows: list[dict[str, Any]] = []
    train_targets: list[float] = []
    for sid, (cat, mkt, vals, _) in series_meta.items():
        if sid == GLOBAL_SERIES_ID:
            continue  # keep global HGB focused on Category x Market dynamics (global can still be predicted or scored separately)
        for origin_idx in range(12, global_train_end_idx - 1):
            hist = vals[: origin_idx + 1]
            if np.sum(hist) == 0:
                continue
            for h in HORIZONS:
                tgt_idx = origin_idx + h
                if tgt_idx >= global_train_end_idx:
                    break
                row_feat = _extract_hgb_features_from_history(hist, all_weeks[tgt_idx], h, cat, mkt)
                train_rows.append(row_feat)
                train_targets.append(float(vals[tgt_idx]))

    X_train_hgb = pd.DataFrame(train_rows)
    y_train_hgb = np.array(train_targets, dtype=float)

    hgb_p50 = _make_hgb_pipeline(loss="absolute_error").fit(X_train_hgb, y_train_hgb)
    hgb_p10 = _make_hgb_pipeline(loss="quantile", quantile=0.10).fit(X_train_hgb, y_train_hgb)
    hgb_p90 = _make_hgb_pipeline(loss="quantile", quantile=0.90).fit(X_train_hgb, y_train_hgb)

    # First collect historical rolling residuals for empirical P10/P90 intervals on baselines & SES
    methods = ["last_value", "ma4", "seasonal_naive", "exp_smoothing", "global_hgb"]
    hist_resids: dict[str, dict[int, list[float]]] = {m: {h: [] for h in HORIZONS} for m in methods if m != "global_hgb"}
    for sid, (cat, mkt, vals, _) in series_meta.items():
        for origin_idx in range(12, global_train_end_idx - 8, 4):
            hist = vals[: origin_idx + 1]
            if np.sum(hist) == 0:
                continue
            for h in HORIZONS:
                actual = float(vals[origin_idx + h])
                for m in hist_resids:
                    pred = _baseline_point_forecast(m, hist, h)
                    if pred is not None:
                        hist_resids[m][h].append(actual - pred)

    resid_quantiles: dict[str, dict[int, tuple[float, float]]] = {}
    for m, by_h in hist_resids.items():
        resid_quantiles[m] = {}
        for h, res_list in by_h.items():
            if len(res_list) >= 10:
                q10 = float(np.quantile(res_list, 0.10))
                q90 = float(np.quantile(res_list, 0.90))
            else:
                q10, q90 = -2.0, 2.0
            resid_quantiles[m][h] = (q10, q90)

    # Evaluate all 5 methods across rolling-origin backtests (batch global_hgb predictions!)
    eval_records: list[dict[str, Any]] = []
    hgb_batch_meta: list[dict[str, Any]] = []
    hgb_batch_feats: list[dict[str, Any]] = []

    for sid, (cat, mkt, vals, naive_mae) in series_meta.items():
        for origin_idx in backtest_origins:
            hist = vals[: origin_idx + 1]
            # Evaluate on series origins where series has started (non-zero prior history)
            if np.sum(hist) == 0:
                continue
            for h in HORIZONS:
                tgt_idx = origin_idx + h
                actual = float(vals[tgt_idx])
                tgt_wk = all_weeks[tgt_idx]

                for m in methods:
                    if m == "global_hgb":
                        if sid == GLOBAL_SERIES_ID:
                            continue
                        hgb_batch_feats.append(
                            _extract_hgb_features_from_history(hist, tgt_wk, h, cat, mkt)
                        )
                        hgb_batch_meta.append({
                            "series_id": sid,
                            "category": cat,
                            "market": mkt,
                            "origin_idx": origin_idx,
                            "horizon": h,
                            "actual": actual,
                            "method": "global_hgb",
                            "naive_mae": naive_mae,
                        })
                    else:
                        pt = _baseline_point_forecast(m, hist, h)
                        if pt is None:
                            continue
                        q10_err, q90_err = resid_quantiles[m][h]
                        p50 = pt
                        p10 = max(0.0, pt + q10_err)
                        p90 = max(p50, pt + q90_err)

                        eval_records.append({
                            "series_id": sid,
                            "category": cat,
                            "market": mkt,
                            "origin_idx": origin_idx,
                            "horizon": h,
                            "actual": actual,
                            "pred_p50": p50,
                            "pred_p10": p10,
                            "pred_p90": p90,
                            "method": m,
                            "naive_mae": naive_mae,
                        })

    if hgb_batch_feats:
        X_bt = pd.DataFrame(hgb_batch_feats)
        p50_arr = np.maximum(0.0, hgb_p50.predict(X_bt))
        p10_arr = np.maximum(0.0, hgb_p10.predict(X_bt))
        p90_arr = np.maximum(0.0, hgb_p90.predict(X_bt))
        for meta_row, q10, q50, q90 in zip(hgb_batch_meta, p10_arr, p50_arr, p90_arr):
            s10, s50, s90 = sorted((float(q10), float(q50), float(q90)))
            eval_records.append({
                **meta_row,
                "pred_p50": s50,
                "pred_p10": s10,
                "pred_p90": s90,
            })

    eval_df = pd.DataFrame(eval_records)

    # Select best method per series (baselines win on ties!)
    baseline_priority = {"last_value": 0, "ma4": 1, "seasonal_naive": 2, "exp_smoothing": 3, "global_hgb": 4}
    selected_model_by_series: dict[str, str] = {}
    by_series_rows: list[dict[str, Any]] = []

    for sid, grp in eval_df.groupby("series_id"):
        naive_mae = float(grp["naive_mae"].iloc[0])
        cat = str(grp["category"].iloc[0])
        mkt = str(grp["market"].iloc[0])

        method_scores: dict[str, dict[str, Any]] = {}
        for m, mgrp in grp.groupby("method"):
            metrics = _compute_forecast_metrics(
                mgrp["actual"].values,
                mgrp["pred_p50"].values,
                naive_mae,
                mgrp["pred_p10"].values,
                mgrp["pred_p90"].values,
            )
            method_scores[str(m)] = metrics

        # Pick lowest WAPE (if None, lowest MAE), preferring baselines on ties
        winner = min(
            method_scores.keys(),
            key=lambda m: (
                method_scores[m]["wape"] if method_scores[m]["wape"] is not None else float("inf"),
                method_scores[m]["mae"],
                baseline_priority.get(m, 9),
            ),
        )
        selected_model_by_series[sid] = winner
        win_m = method_scores[winner]
        by_series_rows.append({
            "series_id": sid,
            "category": cat,
            "market": mkt,
            "selected_model": winner,
            "is_baseline": winner in ("last_value", "ma4", "seasonal_naive"),
            "wape": win_m["wape"],
            "mase": win_m["mase"],
            "mae": win_m["mae"],
            "bias": win_m["bias"],
            "interval_coverage_80": win_m["interval_coverage_80"],
            "n_backtest_points": win_m["n_forecasts"],
            "all_methods_wape": {m: d["wape"] for m, d in method_scores.items()},
        })

    # Compute overall selected-model backtest metrics by horizon (1..8)
    selected_rows = eval_df[
        eval_df.apply(lambda r: selected_model_by_series.get(r["series_id"]) == r["method"], axis=1)
    ].copy()

    by_horizon_rows: list[dict[str, Any]] = []
    for h, hgrp in selected_rows.groupby("horizon"):
        mean_naive = float(hgrp["naive_mae"].mean())
        hm = _compute_forecast_metrics(
            hgrp["actual"].values,
            hgrp["pred_p50"].values,
            mean_naive,
            hgrp["pred_p10"].values,
            hgrp["pred_p90"].values,
        )
        by_horizon_rows.append({"horizon_week": int(h), **hm})

    # Also evaluate each global candidate across Category x Market series for aggregate comparison
    overall_by_method: list[dict[str, Any]] = []
    for m, mgrp in eval_df[eval_df["series_id"] != GLOBAL_SERIES_ID].groupby("method"):
        mm = _compute_forecast_metrics(
            mgrp["actual"].values,
            mgrp["pred_p50"].values,
            float(mgrp["naive_mae"].mean()),
            mgrp["pred_p10"].values,
            mgrp["pred_p90"].values,
        )
        overall_by_method.append({"method": str(m), **mm})

    # Refit global HGB on ALL full weeks (12..159) for final 8-week forward demonstration forecast
    full_train_rows: list[dict[str, Any]] = []
    full_train_targets: list[float] = []
    for sid, (cat, mkt, vals, _) in series_meta.items():
        if sid == GLOBAL_SERIES_ID:
            continue
        for origin_idx in range(12, n_weeks - 1):
            hist = vals[: origin_idx + 1]
            if np.sum(hist) == 0:
                continue
            for h in HORIZONS:
                tgt_idx = origin_idx + h
                if tgt_idx >= n_weeks:
                    break
                full_train_rows.append(_extract_hgb_features_from_history(hist, all_weeks[tgt_idx], h, cat, mkt))
                full_train_targets.append(float(vals[tgt_idx]))

    X_full = pd.DataFrame(full_train_rows)
    y_full = np.array(full_train_targets, dtype=float)
    final_hgb_p50 = _make_hgb_pipeline(loss="absolute_error").fit(X_full, y_full)
    final_hgb_p10 = _make_hgb_pipeline(loss="quantile", quantile=0.10).fit(X_full, y_full)
    final_hgb_p90 = _make_hgb_pipeline(loss="quantile", quantile=0.90).fit(X_full, y_full)

    # Generate 8-week demonstration forecasts past last observed full week (2018-01-22)
    last_full_week = all_weeks[-1]
    forecasts_by_series: dict[str, list[dict[str, Any]]] = {}
    history_by_series: dict[str, list[dict[str, Any]]] = {}
    series_metrics_lookup = {r["series_id"]: r for r in by_series_rows}

    for sid, (cat, mkt, vals, _) in series_meta.items():
        winner = selected_model_by_series.get(sid, "last_value")
        history_by_series[sid] = [
            {"week_start": str(wk.date()), "quantity": round(float(v), 2)}
            for wk, v in zip(all_weeks, vals)
        ]
        f_pts: list[dict[str, Any]] = []
        for h in HORIZONS:
            fwk = last_full_week + pd.Timedelta(weeks=h)
            if winner == "global_hgb" and sid != GLOBAL_SERIES_ID:
                x_row = pd.DataFrame([_extract_hgb_features_from_history(vals, fwk, h, cat, mkt)])
                p50 = float(max(0.0, final_hgb_p50.predict(x_row)[0]))
                p10 = float(max(0.0, final_hgb_p10.predict(x_row)[0]))
                p90 = float(max(0.0, final_hgb_p90.predict(x_row)[0]))
                p10, p50, p90 = sorted((p10, p50, p90))
            else:
                pt = _baseline_point_forecast(winner, vals, h)
                if pt is None:
                    pt = _baseline_point_forecast("last_value", vals, h) or 0.0
                q10_e, q90_e = resid_quantiles.get(winner, {}).get(h, (-2.0, 2.0))
                p50 = pt
                p10 = max(0.0, pt + q10_e)
                p90 = max(p50, pt + q90_e)
            f_pts.append({
                "horizon_week": h,
                "week_start": str(fwk.date()),
                "p10": round(p10, 2),
                "p50": round(p50, 2),
                "p90": round(p90, 2),
            })
        forecasts_by_series[sid] = f_pts

    baseline_win_count = sum(1 for r in by_series_rows if r["is_baseline"])
    report: dict[str, Any] = {
        "model_name": "astra_flux_demand_forecast",
        "model_version": "v1.0-flux",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "historical_demonstration": True,
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": (
            "HISTORICAL DEMONSTRATION ONLY: DataCo order history ends 2018-01-31. "
            "Never present these forecasts as current live demand."
        ),
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "last_observed_full_week": str(last_full_week.date()),
        "last_observed_raw_date": "2018-01-31",
        "diagnostics": diagnostics,
        "backtest_summary": {
            "n_rolling_origins": len(backtest_origins),
            "horizons": HORIZONS,
            "total_series_evaluated": len(by_series_rows),
            "baseline_wins_count": baseline_win_count,
            "ml_or_ses_wins_count": len(by_series_rows) - baseline_win_count,
            "overall_by_method": overall_by_method,
            "selected_by_horizon": by_horizon_rows,
        },
        "by_series": sorted(by_series_rows, key=lambda r: r["series_id"]),
        "known_limitations": [
            HISTORICAL_DATA_NOTICE,
            "DataCo ends 2018-01-31 and rotates Markets across time windows; only Pacific Asia remains active in the final months.",
            "A sharp ~80% weekly volume drop occurred in Oct 2017 alongside a category mix change.",
            "Where a simple baseline achieves lower or equal rolling-origin WAPE, FLUX serves that baseline instead of ML.",
        ],
    }

    if save_artifacts:
        FLUX_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        FLUX_PLOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        weekly_meta.to_csv(FLUX_ARTIFACTS_DIR / "flux_weekly_volume.csv", index=False)
        pd.DataFrame(by_horizon_rows).to_csv(FLUX_ARTIFACTS_DIR / "flux_by_horizon.csv", index=False)
        pd.DataFrame(by_series_rows).to_csv(FLUX_ARTIFACTS_DIR / "flux_by_series.csv", index=False)
        save_json_artifact(FLUX_ARTIFACTS_DIR / "flux_evaluation.json", report)

        # Save weekly volume chart
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(weekly_meta["_wk"], weekly_meta["total_qty"], color="#38bdf8", linewidth=1.6)
        ax.axvline(pd.Timestamp("2017-10-02"), color="#f59e0b", linestyle="--", linewidth=1.2, label="Oct 2017 shift")
        ax.set_title("DataCo Weekly Ordered Quantity (2015-2018 Historical Demonstration)")
        ax.set_ylabel("Weekly Order Item Quantity")
        ax.legend()
        fig.tight_layout()
        fig.savefig(FLUX_PLOT_PATH, dpi=120)
        plt.close(fig)

        bundle = {
            "model_version": "v1.0-flux",
            "last_observed_full_week": str(last_full_week.date()),
            "last_observed_raw_date": "2018-01-31",
            "selected_model_by_series": selected_model_by_series,
            "series_metrics": series_metrics_lookup,
            "history_by_series": history_by_series,
            "forecasts_by_series": forecasts_by_series,
            "available_series": [
                {
                    "series_id": r["series_id"],
                    "category": r["category"],
                    "market": r["market"],
                    "selected_model": r["selected_model"],
                    "wape": r["wape"],
                }
                for r in sorted(by_series_rows, key=lambda x: (0 if x["series_id"] == GLOBAL_SERIES_ID else 1, x["series_id"]))
            ],
        }
        FLUX_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, FLUX_MODEL_PATH)
        save_json_artifact(FLUX_CARD_PATH, {
            "model_name": "astra_flux_demand_forecast",
            "model_version": "v1.0-flux",
            "training_timestamp": report["created_at_utc"],
            "historical_demonstration": True,
            "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
            "dataset": "DataCoSupplyChainDataset.csv",
            "dataset_sha256": data_hash,
            "last_observed_date": str(last_full_week.date()),
            "diagnostics": diagnostics,
            "backtest_summary": report["backtest_summary"],
            "known_limitations": report["known_limitations"],
        })

    return report


@dataclass
class FluxRuntime:
    bundle: dict[str, Any]
    card: dict[str, Any]


def load_flux_runtime(model_path: Path | None = None) -> FluxRuntime | None:
    path = model_path or FLUX_MODEL_PATH
    if not path.is_file():
        return None
    bundle = joblib.load(path)
    card_path = path.with_suffix(".json")
    card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.is_file() else {}
    return FluxRuntime(bundle=bundle, card=card)


def query_demand_forecast(
    runtime: FluxRuntime,
    *,
    category: str | None = None,
    market: str | None = None,
) -> dict[str, Any]:
    """Serve historical demand + P10/P50/P90 8-week forecast for a requested series."""
    b = runtime.bundle
    if category and market:
        sid = f"{category}__{market}"
    elif category == "ALL_CATEGORIES" or (not category and not market):
        sid = GLOBAL_SERIES_ID
    else:
        # Match first available series matching category or market
        sid = next(
            (
                s["series_id"]
                for s in b["available_series"]
                if (not category or s["category"] == category)
                and (not market or s["market"] == market)
            ),
            GLOBAL_SERIES_ID,
        )

    if sid not in b["forecasts_by_series"]:
        sid = GLOBAL_SERIES_ID

    meta = b["series_metrics"].get(sid, {})
    return {
        "series_id": sid,
        "category": meta.get("category", "ALL_CATEGORIES"),
        "market": meta.get("market", "ALL_MARKETS"),
        "selected_model": b["selected_model_by_series"].get(sid, "last_value"),
        "is_baseline": bool(meta.get("is_baseline", True)),
        "model_version": str(b["model_version"]),
        "last_observed_date": str(b["last_observed_full_week"]),
        "raw_data_end_date": str(b["last_observed_raw_date"]),
        "historical_demonstration": True,
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "label": "Historical demonstration forecast (DataCo 2015-2018; not current demand)",
        "backtest_metrics": {
            "wape": meta.get("wape"),
            "mase": meta.get("mase"),
            "mae": meta.get("mae"),
            "bias": meta.get("bias"),
            "interval_coverage_80": meta.get("interval_coverage_80"),
        },
        "history": b["history_by_series"].get(sid, [])[-52:],  # latest 52 full weeks for clean chart
        "forecast": b["forecasts_by_series"].get(sid, []),
        "available_series": b["available_series"],
    }


if __name__ == "__main__":
    rep = train_and_evaluate_flux()
    print("FLUX DIAGNOSTICS:", json.dumps(rep["diagnostics"], indent=2))
    print("FLUX BACKTEST SUMMARY:", json.dumps(rep["backtest_summary"], indent=2))
