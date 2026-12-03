"""PULSE: Unusual weeks detector in order volume and late-delivery rate by market.

Uses strictly causal past-only rolling median and MAD (Median Absolute Deviation),
plus an IsolationForest comparison on past-window aggregates. There are no ground-truth
anomaly labels in DataCo, so NO accuracy is reported. A flag is an observation, not a cause.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.data.dataco import (
    HISTORICAL_DATA_NOTICE,
    PROJECT_ROOT,
    load_full_dataco,
    save_json_artifact,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

PULSE_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "pulse"
WINDOW_WEEKS = 12
MIN_HISTORY_WEEKS = 6
Z_THRESHOLD = 3.5


def run_pulse_detection(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Detect unusual weeks in order volume and late-delivery rate by Market."""
    required = [
        "order date (DateOrders)",
        "Market",
        "Order Id",
        "Order Item Quantity",
        "Late_delivery_risk",
    ]
    df, data_hash = load_full_dataco(data_path, required_columns=required)
    work = df[required].copy()
    work["_dt"] = pd.to_datetime(work["order date (DateOrders)"], errors="raise")
    work["_wk"] = work["_dt"].dt.to_period("W").apply(lambda r: r.start_time)

    # Exclude partial edge weeks (< 7 distinct days globally)
    wk_days = work.groupby("_wk")["_dt"].apply(lambda s: s.dt.date.nunique())
    full_weeks = wk_days[wk_days == 7].index
    work = work[work["_wk"].isin(full_weeks)].copy()

    # Weekly aggregates by Market
    weekly = (
        work.groupby(["Market", "_wk"])
        .agg(
            record_count=("Order Item Quantity", "count"),
            order_volume=("Order Item Quantity", "sum"),
            late_delivery_rate=("Late_delivery_risk", "mean"),
        )
        .reset_index()
        .sort_values(["Market", "_wk"])
        .reset_index(drop=True)
    )

    metric_specs = [
        ("order_volume", 1.0),
        ("late_delivery_rate", 0.02),
    ]

    observations: list[dict[str, Any]] = []
    iso_comparison_rows: list[dict[str, Any]] = []

    for market, mgrp in weekly.groupby("Market"):
        mgrp = mgrp.sort_values("_wk").reset_index(drop=True)
        # Fit IsolationForest strictly causally on past rows only once >= 12 weeks exist
        iso_flags = np.zeros(len(mgrp), dtype=int)
        feat_mat = mgrp[["order_volume", "late_delivery_rate", "record_count"]].values
        for idx in range(len(mgrp)):
            if idx >= 12:
                past_X = feat_mat[max(0, idx - 24):idx]
                iso = IsolationForest(contamination=0.08, random_state=42)
                iso.fit(past_X)
                pred = int(iso.predict(feat_mat[idx:idx + 1])[0])
                iso_flags[idx] = 1 if pred == -1 else 0

        for idx in range(len(mgrp)):
            row = mgrp.iloc[idx]
            wk_str = str(row["_wk"].date())
            rec_count = int(row["record_count"])
            iso_flag = bool(iso_flags[idx] == 1)

            for metric_name, min_scale in metric_specs:
                obs_val = float(row[metric_name])
                past_vals = mgrp[metric_name].iloc[max(0, idx - WINDOW_WEEKS):idx].values
                if len(past_vals) < MIN_HISTORY_WEEKS:
                    continue

                med = float(np.median(past_vals))
                mad = float(np.median(np.abs(past_vals - med)))
                robust_sigma = max(1.4826 * mad, min_scale, 0.01 * abs(med))
                low_bound = max(0.0, med - Z_THRESHOLD * robust_sigma)
                high_bound = med + Z_THRESHOLD * robust_sigma
                if metric_name == "late_delivery_rate":
                    high_bound = min(1.0, high_bound)
                z_mad = (obs_val - med) / robust_sigma
                is_unusual = bool(abs(z_mad) > Z_THRESHOLD)

                observations.append({
                    "week": wk_str,
                    "market": str(market),
                    "metric": metric_name,
                    "expected_range": [round(low_bound, 4), round(high_bound, 4)],
                    "observed_value": round(obs_val, 4),
                    "record_count": rec_count,
                    "z_mad": round(float(z_mad), 3),
                    "is_unusual": is_unusual,
                    "isolation_forest_flag": iso_flag,
                    "note": "Observation only — unusual week relative to past 12 weeks; not a causal explanation.",
                })

            if idx >= 12:
                iso_comparison_rows.append({
                    "week": wk_str,
                    "market": str(market),
                    "isolation_forest_flag": iso_flag,
                    "mad_unusual_volume": any(
                        o["week"] == wk_str and o["market"] == str(market) and o["metric"] == "order_volume" and o["is_unusual"]
                        for o in observations[-2:]
                    ),
                    "mad_unusual_late_rate": any(
                        o["week"] == wk_str and o["market"] == str(market) and o["metric"] == "late_delivery_rate" and o["is_unusual"]
                        for o in observations[-2:]
                    ),
                })

    flagged = [o for o in observations if o["is_unusual"]]
    iso_count = sum(1 for r in iso_comparison_rows if r["isolation_forest_flag"])
    both_count = sum(
        1
        for r in iso_comparison_rows
        if r["isolation_forest_flag"] and (r["mad_unusual_volume"] or r["mad_unusual_late_rate"])
    )

    report: dict[str, Any] = {
        "model_name": "astra_pulse_weekly_monitor",
        "model_version": "v1.0-pulse-mad",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "methodology": {
            "primary_detector": f"Causal rolling median +/- {Z_THRESHOLD}*MAD (trailing {WINDOW_WEEKS} full weeks, past-only)",
            "comparison_detector": "Causal IsolationForest(contamination=0.08, random_state=42) on past 12-24 weeks",
            "accuracy_reported": False,
            "reason_no_accuracy": "No ground-truth anomaly labels exist in DataCo; flags are statistical observations only, not causes.",
        },
        "summary": {
            "total_evaluated_week_market_metric_points": len(observations),
            "unusual_mad_flags": len(flagged),
            "isolation_forest_flags": iso_count,
            "overlap_mad_and_isolation_forest_weeks": both_count,
        },
        "flagged_observations": flagged,
        "all_observations": observations,
    }

    if save_artifacts:
        PULSE_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(flagged).to_csv(PULSE_ARTIFACTS_DIR / "pulse_flagged_weeks.csv", index=False)
        pd.DataFrame(observations).to_csv(PULSE_ARTIFACTS_DIR / "pulse_all_observations.csv", index=False)
        save_json_artifact(PULSE_ARTIFACTS_DIR / "pulse_evaluation.json", report)
        save_json_artifact(PULSE_ARTIFACTS_DIR / "pulse_model_card.json", {
            "model_name": "astra_pulse_weekly_monitor",
            "model_version": "v1.0-pulse-mad",
            "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
            "dataset_sha256": data_hash,
            "methodology": report["methodology"],
            "summary": report["summary"],
        })

    return report


if __name__ == "__main__":
    rep = run_pulse_detection()
    print("PULSE SUMMARY:", json.dumps(rep["summary"], indent=2))
    print("SAMPLE FLAGS:", json.dumps(rep["flagged_observations"][:10], indent=2))
