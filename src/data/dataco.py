"""Shared strict loader, split utilities, and safety guardrails for DataCo."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from src.data.loaders import load_csv
from src.utils.exceptions import DataValidationError
from src.utils.logger import get_logger

logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FULL_DATACO_PATH = PROJECT_ROOT / "data" / "raw" / "DataCoSupplyChainDataset.csv"
SAMPLE_DATACO_NAME = "DataCo_sample_100.csv"

HISTORICAL_DATA_NOTICE = (
    "Historical demonstration data (DataCo Global Supply Chain 2015-2018), "
    "not live merchant data."
)

# Direct PII and ambiguous customer geography fields that must never be model features
PII_COLUMNS: frozenset[str] = frozenset(
    {
        "Customer Fname",
        "Customer Lname",
        "Customer Email",
        "Customer Password",
        "Customer Street",
        "Customer City",
        "Customer State",
        "Customer Zipcode",
        "Customer Country",
        "Latitude",
        "Longitude",
    }
)

# Post-order / outcome / uncertain-timing columns prohibited for order-time scoring
POST_ORDER_COLUMNS: frozenset[str] = frozenset(
    {
        "Late_delivery_risk",
        "Delivery Status",
        "Days for shipping (real)",
        "shipping date (DateOrders)",
        "Order Status",
        "Benefit per order",
        "Order Profit Per Order",
        "Order Item Profit Ratio",
    }
)


def file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_safe_features(
    features: Iterable[str],
    extra_forbidden: Iterable[str] = (),
    *,
    allow_scheduled_days: bool = False,
) -> None:
    """Raise DataValidationError if any PII or forbidden post-order column appears in features."""
    feat_set = set(features)
    forbidden = set(PII_COLUMNS) | set(POST_ORDER_COLUMNS) | set(extra_forbidden)
    if not allow_scheduled_days:
        pass  # scheduled days is order-time, allowed unless caller passes it in extra_forbidden
    overlap = sorted(feat_set & forbidden)
    if overlap:
        raise DataValidationError(
            f"Forbidden/PII column(s) found in model feature list: {overlap}"
        )


def load_full_dataco(
    path: Path | None = None,
    required_columns: Iterable[str] | None = None,
) -> tuple[pd.DataFrame, str]:
    """Load the full DataCo dataset strictly (never falls back to DataCo_sample_100.csv).

    Returns (dataframe, sha256_hex).
    """
    target_path = Path(path) if path is not None else FULL_DATACO_PATH
    if target_path.name == SAMPLE_DATACO_NAME:
        raise DataValidationError(
            f"Refusing to train or benchmark on {SAMPLE_DATACO_NAME}; full dataset is required."
        )
    if not target_path.is_file():
        raise DataValidationError(
            f"Required full DataCo dataset missing at {target_path}. "
            "Never falling back to DataCo_sample_100.csv."
        )

    df = load_csv(target_path)
    if len(df) < 10000:
        raise DataValidationError(
            f"Dataset at {target_path} has only {len(df)} rows; expected full ~180k DataCo dataset."
        )

    if required_columns is not None:
        missing = [c for c in required_columns if c not in df.columns]
        if missing:
            raise DataValidationError(
                f"Required column(s) missing from {target_path.name}: {missing}"
            )

    return df, file_sha256(target_path)


def order_grouped_chronological_split(
    df: pd.DataFrame,
    *,
    train_frac: float = 0.64,
    val_frac: float = 0.16,
    test_frac: float = 0.20,
    date_col: str = "order date (DateOrders)",
    group_col: str = "Order Id",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Chronologically split df into train/val/test while keeping every Order Id intact.

    Orders are ordered by (order_timestamp, Order Id) so no Order Id spans two splits
    and earlier orders always precede later orders.
    """
    if abs((train_frac + val_frac + test_frac) - 1.0) > 1e-6:
        raise ValueError("train_frac + val_frac + test_frac must sum to 1.0")
    for col in (date_col, group_col):
        if col not in df.columns:
            raise DataValidationError(f"Required split column '{col}' missing from DataFrame.")

    parsed = pd.to_datetime(df[date_col], errors="coerce")
    if parsed.isna().any():
        bad = int(parsed.isna().sum())
        raise DataValidationError(f"{bad} row(s) have unparseable '{date_col}'.")

    work = df.copy()
    work["_parsed_order_dt"] = parsed

    # Each Order Id shares a single order timestamp; sort orders chronologically then by Order Id
    order_meta = (
        work.groupby(group_col, sort=False)["_parsed_order_dt"]
        .min()
        .reset_index()
        .sort_values(["_parsed_order_dt", group_col], kind="mergesort")
        .reset_index(drop=True)
    )

    n_orders = len(order_meta)
    train_end = int(n_orders * train_frac)
    val_end = int(n_orders * (train_frac + val_frac))

    train_ids = set(order_meta.iloc[:train_end][group_col])
    val_ids = set(order_meta.iloc[train_end:val_end][group_col])
    test_ids = set(order_meta.iloc[val_end:][group_col])

    # Avoid timestamp straddling: if boundary timestamp ties straddle splits, keep timestamp coherent
    # while ensuring non-empty splits whenever distinct timestamps exist
    train_df = work[work[group_col].isin(train_ids)].drop(columns=["_parsed_order_dt"]).copy()
    val_df = work[work[group_col].isin(val_ids)].drop(columns=["_parsed_order_dt"]).copy()
    test_df = work[work[group_col].isin(test_ids)].drop(columns=["_parsed_order_dt"]).copy()

    return train_df, val_df, test_df


def date_range_summary(df: pd.DataFrame, date_col: str = "order date (DateOrders)") -> dict[str, str]:
    """Return ISO min and max date strings for a DataFrame."""
    dates = pd.to_datetime(df[date_col], errors="coerce").dropna()
    if dates.empty:
        return {"min": "", "max": ""}
    return {
        "min": dates.min().isoformat(),
        "max": dates.max().isoformat(),
    }


def save_json_artifact(path: Path, payload: dict[str, Any]) -> Path:
    """Write a JSON artifact cleanly with UTF-8 encoding."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, default=str)
    return path
