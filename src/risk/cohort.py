"""COHORT: Unsupervised customer segmentation by buying behavior.

Follows ASTRA privacy and stability guardrails:
- Aggregates full DataCo by Customer Id using behavioral fields only:
  recency, frequency, order value, category mix, shipping mode mix.
- Strictly excludes Customer Fname/Lname/Email/Password/Street/geo PII.
- Scales features and runs KMeans for k = 2..8.
- Measures silhouette scores, multi-seed ARI stability, and temporal stability;
  explicitly flags if clusters are weak or unstable.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from src.data.dataco import (
    HISTORICAL_DATA_NOTICE,
    PII_COLUMNS,
    PROJECT_ROOT,
    assert_safe_features,
    load_full_dataco,
    save_json_artifact,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

MODELS_DIR = PROJECT_ROOT / "models"
COHORT_MODEL_PATH = MODELS_DIR / "cohort_kmeans_v1.joblib"
COHORT_CARD_PATH = MODELS_DIR / "cohort_kmeans_v1.json"
COHORT_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "metrics" / "cohort"

COHORT_FEATURES: list[str] = [
    "recency_days",
    "frequency_orders",
    "total_spend_usd",
    "avg_order_value_usd",
    "unique_categories",
    "top_category_share",
    "standard_mode_share",
    "first_class_mode_share",
    "second_class_mode_share",
    "same_day_mode_share",
]
assert_safe_features(COHORT_FEATURES, extra_forbidden=PII_COLUMNS)


def build_customer_features(df: pd.DataFrame, reference_dt: pd.Timestamp | None = None) -> pd.DataFrame:
    """Aggregate DataCo rows into anonymized customer-level behavioral profiles."""
    work = df[[
        "Customer Id",
        "Order Id",
        "order date (DateOrders)",
        "Order Item Total",
        "Category Name",
        "Shipping Mode",
    ]].copy()
    work["_dt"] = pd.to_datetime(work["order date (DateOrders)"], errors="raise")
    ref = reference_dt if reference_dt is not None else work["_dt"].max()

    order_totals = (
        work.groupby(["Customer Id", "Order Id"], sort=False)
        .agg(order_dt=("_dt", "min"), order_val=("Order Item Total", "sum"), mode=("Shipping Mode", "first"))
        .reset_index()
    )

    cust_ord = (
        order_totals.groupby("Customer Id")
        .agg(
            last_order_dt=("order_dt", "max"),
            frequency_orders=("Order Id", "count"),
            total_spend_usd=("order_val", "sum"),
            avg_order_value_usd=("order_val", "mean"),
            standard_mode_share=("mode", lambda s: float((s == "Standard Class").mean())),
            first_class_mode_share=("mode", lambda s: float((s == "First Class").mean())),
            second_class_mode_share=("mode", lambda s: float((s == "Second Class").mean())),
            same_day_mode_share=("mode", lambda s: float((s == "Same Day").mean())),
        )
        .reset_index()
    )
    cust_ord["recency_days"] = (ref - cust_ord["last_order_dt"]).dt.total_seconds() / 86400.0

    # Category mix per customer
    cat_counts = work.groupby(["Customer Id", "Category Name"]).size().reset_index(name="cnt")
    cat_agg = (
        cat_counts.groupby("Customer Id")
        .agg(
            unique_categories=("Category Name", "count"),
            top_cat_cnt=("cnt", "max"),
            total_items=("cnt", "sum"),
        )
        .reset_index()
    )
    cat_agg["top_category_share"] = cat_agg["top_cat_cnt"] / cat_agg["total_items"].clip(lower=1)

    merged = cust_ord.merge(cat_agg[["Customer Id", "unique_categories", "top_category_share"]], on="Customer Id", how="left")
    merged = merged.drop(columns=["last_order_dt"]).fillna(0.0)
    return merged


def _describe_cluster(row: dict[str, float], global_means: dict[str, float]) -> str:
    parts: list[str] = []
    if row["frequency_orders"] > global_means["frequency_orders"] * 1.25:
        parts.append("repeat multi-order buyers")
    elif row["frequency_orders"] < global_means["frequency_orders"] * 0.75:
        parts.append("low-frequency / single-order buyers")
    else:
        parts.append("moderate-frequency buyers")

    if row["avg_order_value_usd"] > global_means["avg_order_value_usd"] * 1.2:
        parts.append("high average order value")
    elif row["avg_order_value_usd"] < global_means["avg_order_value_usd"] * 0.85:
        parts.append("smaller basket value")

    if row["first_class_mode_share"] > 0.35:
        parts.append("First Class-leaning shipping")
    elif row["second_class_mode_share"] > 0.35:
        parts.append("Second Class-leaning shipping")
    elif row["same_day_mode_share"] > 0.20:
        parts.append("Same Day-leaning shipping")
    else:
        parts.append("predominantly Standard Class shipping")

    if row["recency_days"] > global_means["recency_days"] * 1.3:
        parts.append("dormant/older recency")
    elif row["recency_days"] < global_means["recency_days"] * 0.7:
        parts.append("recent active window")

    return ", ".join(parts).capitalize() + "."


def run_cohort_segmentation(
    data_path: Path | None = None,
    *,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Run KMeans k=2..8 customer segmentation with seed & temporal stability checks."""
    required = [
        "Customer Id",
        "Order Id",
        "order date (DateOrders)",
        "Order Item Total",
        "Category Name",
        "Shipping Mode",
    ]
    df, data_hash = load_full_dataco(data_path, required_columns=required)
    df = df.copy()
    df["_dt"] = pd.to_datetime(df["order date (DateOrders)"], errors="raise")

    # Early vs Late period split for temporal stability (split at chronological 70% of rows)
    df = df.sort_values(["_dt", "Order Id"], kind="mergesort").reset_index(drop=True)
    split_dt = df["_dt"].quantile(0.70)
    early_df = df[df["_dt"] <= split_dt]
    late_df = df[df["_dt"] > split_dt]

    cust_early = build_customer_features(early_df, reference_dt=early_df["_dt"].max())
    cust_late = build_customer_features(late_df, reference_dt=late_df["_dt"].max())
    cust_full = build_customer_features(df, reference_dt=df["_dt"].max())

    scaler = StandardScaler()
    X_early = scaler.fit_transform(cust_early[COHORT_FEATURES])

    k_sweep: list[dict[str, Any]] = []
    models_by_k: dict[int, KMeans] = {}
    for k in range(2, 9):
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X_early)
        sil = float(silhouette_score(X_early, labels, sample_size=min(5000, len(X_early)), random_state=42))
        k_sweep.append({
            "k": k,
            "silhouette_score": round(sil, 4),
            "inertia": round(float(km.inertia_), 2),
        })
        models_by_k[k] = km

    best_entry = max(k_sweep, key=lambda r: r["silhouette_score"])
    best_k = int(best_entry["k"])
    best_sil = float(best_entry["silhouette_score"])
    best_km = models_by_k[best_k]
    base_labels = best_km.predict(X_early)

    # Seed stability (ARI across random seeds 7 and 99 vs 42)
    seed_aris: dict[str, float] = {}
    for seed in (7, 99):
        km_s = KMeans(n_clusters=best_k, random_state=seed, n_init=10).fit(X_early)
        seed_aris[f"ari_seed_{seed}_vs_42"] = round(float(adjusted_rand_score(base_labels, km_s.labels_)), 4)

    # Temporal stability: compare independent clustering on late customers mapped vs early-fit model on overlapping or late customers
    X_late_scaled_by_early = scaler.transform(cust_late[COHORT_FEATURES])
    late_preds_from_early = best_km.predict(X_late_scaled_by_early)
    late_scaler = StandardScaler()
    X_late_self = late_scaler.fit_transform(cust_late[COHORT_FEATURES])
    km_late_self = KMeans(n_clusters=best_k, random_state=42, n_init=10).fit(X_late_self)
    temporal_ari_late = float(adjusted_rand_score(late_preds_from_early, km_late_self.labels_))

    # Fit final scaler + KMeans on full historical customer profiles for descriptive reporting
    full_scaler = StandardScaler()
    X_full = full_scaler.fit_transform(cust_full[COHORT_FEATURES])
    final_km = KMeans(n_clusters=best_k, random_state=42, n_init=10).fit(X_full)
    cust_full["cluster"] = final_km.labels_

    global_means = {col: float(cust_full[col].mean()) for col in COHORT_FEATURES}
    clusters_summary: list[dict[str, Any]] = []
    for cid, grp in cust_full.groupby("cluster"):
        means = {col: round(float(grp[col].mean()), 2) for col in COHORT_FEATURES}
        clusters_summary.append({
            "cluster_id": int(cid),
            "size_customers": int(len(grp)),
            "share_pct": round(float(len(grp) / len(cust_full) * 100.0), 2),
            "description": _describe_cluster(means, global_means),
            "feature_means": means,
        })
    clusters_summary.sort(key=lambda r: -r["size_customers"])

    min_seed_ari = min(seed_aris.values())
    is_stable = bool(best_sil >= 0.25 and min_seed_ari >= 0.70 and temporal_ari_late >= 0.50)
    stability_verdict = (
        "STABLE_CLUSTERS"
        if is_stable
        else "UNSTABLE_OR_WEAK_CLUSTER_SEPARATION"
    )
    stability_note = (
        f"Best silhouette={best_sil:.4f} (k={best_k}), min seed ARI={min_seed_ari:.4f}, "
        f"temporal ARI (early vs late refit)={temporal_ari_late:.4f}. "
        + (
            "Clusters show weak geometric separation and/or temporal drift across DataCo's market-rotation periods."
            if not is_stable
            else "Clusters are consistent across seeds and time windows."
        )
    )

    report: dict[str, Any] = {
        "model_name": "astra_cohort_customer_segments",
        "model_version": "v1.0-cohort-kmeans",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
        "notice": HISTORICAL_DATA_NOTICE,
        "dataset_path": "data/raw/DataCoSupplyChainDataset.csv",
        "dataset_sha256": data_hash,
        "features_used": COHORT_FEATURES,
        "n_customers_full": int(len(cust_full)),
        "n_customers_early_fit": int(len(cust_early)),
        "n_customers_late_eval": int(len(cust_late)),
        "selected_k": best_k,
        "best_silhouette_score": best_sil,
        "k_sweep": k_sweep,
        "stability": {
            "verdict": stability_verdict,
            "is_stable": is_stable,
            "seed_stability": seed_aris,
            "temporal_ari_early_vs_late": round(temporal_ari_late, 4),
            "note": stability_note,
        },
        "clusters": clusters_summary,
    }

    if save_artifacts:
        COHORT_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(k_sweep).to_csv(COHORT_ARTIFACTS_DIR / "cohort_k_sweep.csv", index=False)
        pd.DataFrame([
            {"cluster_id": c["cluster_id"], "size_customers": c["size_customers"], "share_pct": c["share_pct"], "description": c["description"], **c["feature_means"]}
            for c in clusters_summary
        ]).to_csv(COHORT_ARTIFACTS_DIR / "cohort_clusters.csv", index=False)
        save_json_artifact(COHORT_ARTIFACTS_DIR / "cohort_evaluation.json", report)
        joblib.dump({"scaler": full_scaler, "kmeans": final_km, "features": COHORT_FEATURES}, COHORT_MODEL_PATH)
        save_json_artifact(COHORT_CARD_PATH, {
            "model_name": "astra_cohort_customer_segments",
            "model_version": "v1.0-cohort-kmeans",
            "training_timestamp": report["created_at_utc"],
            "data_classification": "HISTORICAL_DEMONSTRATION_NOT_MERCHANT_DATA",
            "dataset_sha256": data_hash,
            "features": COHORT_FEATURES,
            "selected_k": best_k,
            "best_silhouette_score": best_sil,
            "stability": report["stability"],
            "clusters": clusters_summary,
        })

    return report


if __name__ == "__main__":
    rep = run_cohort_segmentation()
    print("COHORT:", rep["selected_k"], "sil=", rep["best_silhouette_score"], rep["stability"])
    print("CLUSTERS:", json.dumps(rep["clusters"], indent=2))
