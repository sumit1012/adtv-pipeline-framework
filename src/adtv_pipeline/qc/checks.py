"""Quality control checks for volume data.

This module provides QC checks to identify data quality issues in volume data:
- Missing volume (NaN values)
- Zero volume (trading halts, data errors)
- Volume spikes (outliers that may indicate data errors)

Each check adds a boolean flag column to the DataFrame indicating
which rows have that particular issue.
"""

import logging
from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class QCFlag(str, Enum):
    """QC flag types for categorizing data quality issues."""

    MISSING_VOLUME = "missing_volume"
    ZERO_VOLUME = "zero_volume"
    SPIKE = "spike"
    STALE = "stale"
    CLEAN = "clean"


@dataclass
class QCResult:
    """Result of QC checks for a single record."""

    ticker: str
    date: pd.Timestamp
    flags: list[QCFlag]
    original_volume: float | None

    @property
    def is_clean(self) -> bool:
        """Check if record has no QC issues."""
        return len(self.flags) == 0 or self.flags == [QCFlag.CLEAN]


def check_missing_volume(df: pd.DataFrame) -> pd.DataFrame:
    """Flag rows with missing (NaN) volume.

    Missing volume typically indicates:
    - Data source gaps
    - Failed data retrieval
    - Ticker not traded on that date

    Args:
        df: DataFrame with 'volume' column.

    Returns:
        DataFrame with 'qc_missing_volume' boolean column added.

    Example:
        ```python
        df = check_missing_volume(df)
        missing_count = df["qc_missing_volume"].sum()
        ```
    """
    df = df.copy()
    df["qc_missing_volume"] = df["volume"].isna()

    missing_count = df["qc_missing_volume"].sum()
    if missing_count > 0:
        missing_pct = 100 * missing_count / len(df)
        logger.warning(
            f"Found {missing_count} rows with missing volume ({missing_pct:.2f}%)"
        )

    return df


def check_zero_volume(df: pd.DataFrame) -> pd.DataFrame:
    """Flag rows with zero volume.

    Zero volume typically indicates:
    - Trading halts
    - Non-trading days incorrectly included
    - Data quality issues

    Note: This check only flags rows where volume is explicitly 0,
    not where volume is NaN (that's handled by check_missing_volume).

    Args:
        df: DataFrame with 'volume' column.

    Returns:
        DataFrame with 'qc_zero_volume' boolean column added.
    """
    df = df.copy()
    df["qc_zero_volume"] = (df["volume"] == 0) & df["volume"].notna()

    zero_count = df["qc_zero_volume"].sum()
    if zero_count > 0:
        logger.warning(f"Found {zero_count} rows with zero volume")

    return df


def check_volume_spikes(
    df: pd.DataFrame,
    std_multiplier: float = 3.0,
    lookback: int = 20,
) -> pd.DataFrame:
    """Flag volume spikes (outliers) per ticker.

    A spike is defined as volume exceeding:
        rolling_mean + (std_multiplier * rolling_std)

    This helps identify:
    - Data errors (e.g., extra zeros)
    - Unusual market events
    - Corporate actions

    Args:
        df: DataFrame with 'ticker', 'date', 'volume' columns.
        std_multiplier: Number of standard deviations above mean to flag.
                       Default 3.0 (catches ~0.3% of normal distribution).
        lookback: Rolling window size for calculating mean/std.
                 Default 20 (approximately 1 month of trading days).

    Returns:
        DataFrame with 'qc_spike' boolean column added.

    Note:
        Spikes are calculated per-ticker to account for different
        volume profiles across instruments.
    """
    df = df.copy()
    df = df.sort_values(["ticker", "date"])

    def detect_spikes(group: pd.DataFrame) -> pd.Series:
        """Detect spikes within a single ticker's data."""
        vol = group["volume"].fillna(0)

        # Calculate rolling statistics
        rolling_mean = vol.rolling(window=lookback, min_periods=5).mean()
        rolling_std = vol.rolling(window=lookback, min_periods=5).std()

        # Define spike threshold
        threshold = rolling_mean + (std_multiplier * rolling_std)

        # Flag values exceeding threshold
        return vol > threshold

    # Apply spike detection per ticker
    # Handle empty DataFrame case
    if len(df) == 0:
        df["qc_spike"] = pd.Series(dtype=bool)
    else:
        # Use transform-style approach for robustness
        spike_results = []
        for ticker in df["ticker"].unique():
            ticker_mask = df["ticker"] == ticker
            ticker_data = df.loc[ticker_mask]
            spikes = detect_spikes(ticker_data)
            spike_results.append(pd.Series(spikes.values, index=ticker_data.index))

        if spike_results:
            df["qc_spike"] = pd.concat(spike_results).fillna(False)
        else:
            df["qc_spike"] = False

    spike_count = df["qc_spike"].sum()
    if spike_count > 0:
        logger.info(
            f"Flagged {spike_count} volume spikes (> {std_multiplier} std from rolling mean)"
        )

    return df


def check_stale_data(
    df: pd.DataFrame,
    max_unchanged_days: int = 5,
) -> pd.DataFrame:
    """Flag potentially stale data (OPTIONAL - experimental).

    Stale data is identified when volume remains exactly unchanged
    for too many consecutive days, which may indicate:
    - Data feed issues
    - Cached/repeated values
    - Source problems

    Note: This is an optional check and may produce false positives
    for thinly-traded securities.

    Args:
        df: DataFrame with 'ticker', 'date', 'volume' columns.
        max_unchanged_days: Number of consecutive unchanged days to flag.

    Returns:
        DataFrame with 'qc_stale' boolean column added.
    """
    df = df.copy()
    df = df.sort_values(["ticker", "date"])

    def detect_stale(group: pd.DataFrame) -> pd.Series:
        """Detect stale data within a single ticker."""
        vol = group["volume"]

        # Calculate consecutive unchanged count
        unchanged = vol == vol.shift(1)
        unchanged_groups = (~unchanged).cumsum()
        consecutive_unchanged = unchanged.groupby(unchanged_groups).cumsum()

        return consecutive_unchanged >= max_unchanged_days

    # Handle empty DataFrame case
    if len(df) == 0:
        df["qc_stale"] = pd.Series(dtype=bool)
    else:
        df["qc_stale"] = (
            df.groupby("ticker", group_keys=False)
            .apply(detect_stale, include_groups=False)
            .fillna(False)
        )

    stale_count = df["qc_stale"].sum()
    if stale_count > 0:
        logger.warning(
            f"Flagged {stale_count} rows as potentially stale "
            f"(unchanged for >= {max_unchanged_days} days)"
        )

    return df


def run_all_checks(
    df: pd.DataFrame,
    check_missing: bool = True,
    check_zero: bool = True,
    check_spikes: bool = True,
    check_stale: bool = False,
    spike_std_multiplier: float = 3.0,
    spike_lookback: int = 20,
) -> pd.DataFrame:
    """Run all enabled QC checks on the data.

    This is the main entry point for QC. It runs all enabled checks
    and adds a combined 'qc_has_issue' flag.

    Args:
        df: Input DataFrame with OHLCV data.
        check_missing: Enable missing volume check.
        check_zero: Enable zero volume check.
        check_spikes: Enable spike detection.
        check_stale: Enable stale data check (experimental).
        spike_std_multiplier: Std multiplier for spike detection.
        spike_lookback: Lookback window for spike detection.

    Returns:
        DataFrame with QC flag columns added:
        - qc_missing_volume: bool
        - qc_zero_volume: bool
        - qc_spike: bool
        - qc_stale: bool (if enabled)
        - qc_has_issue: bool (True if any flag is True)

    Example:
        ```python
        df = run_all_checks(
            df,
            check_spikes=True,
            spike_std_multiplier=3.0,
        )

        # Get clean data only
        clean_df = df[~df["qc_has_issue"]]
        ```
    """
    logger.info(f"Running QC checks on {len(df)} rows")

    result = df.copy()

    # Run individual checks
    if check_missing:
        result = check_missing_volume(result)
    else:
        result["qc_missing_volume"] = False

    if check_zero:
        result = check_zero_volume(result)
    else:
        result["qc_zero_volume"] = False

    if check_spikes:
        result = check_volume_spikes(
            result,
            std_multiplier=spike_std_multiplier,
            lookback=spike_lookback,
        )
    else:
        result["qc_spike"] = False

    if check_stale:
        result = check_stale_data(result)
    else:
        result["qc_stale"] = False

    # Combined flag: True if any issue detected
    result["qc_has_issue"] = (
        result["qc_missing_volume"]
        | result["qc_zero_volume"]
        | result["qc_spike"]
        | result["qc_stale"]
    )

    # Log summary
    issue_count = result["qc_has_issue"].sum()
    issue_pct = 100 * issue_count / len(result) if len(result) > 0 else 0
    logger.info(f"QC complete: {issue_count} rows flagged ({issue_pct:.2f}%)")

    return result


def generate_qc_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Generate QC summary statistics per ticker.

    Provides an overview of data quality by ticker, useful for
    identifying problematic instruments.

    Args:
        df: DataFrame with QC flag columns.

    Returns:
        DataFrame with summary stats per ticker:
        - total_rows: Total number of rows
        - qc_*_count: Count of each QC flag
        - qc_*_pct: Percentage of each QC flag
        - qc_clean_pct: Percentage of clean rows
    """
    qc_cols = [c for c in df.columns if c.startswith("qc_") and c != "qc_has_issue"]

    # Aggregate by ticker
    agg_dict = {"date": "count"}
    for col in qc_cols:
        agg_dict[col] = "sum"

    summary = df.groupby("ticker").agg(**{
        "total_rows": ("date", "count"),
        **{f"{col}_count": (col, "sum") for col in qc_cols},
        "qc_issues_total": ("qc_has_issue", "sum"),
    }).reset_index()

    # Calculate percentages
    for col in qc_cols:
        summary[f"{col}_pct"] = (
            summary[f"{col}_count"] / summary["total_rows"] * 100
        ).round(2)

    # Clean percentage
    summary["qc_clean_pct"] = (
        (summary["total_rows"] - summary["qc_issues_total"])
        / summary["total_rows"]
        * 100
    ).round(2)

    return summary


def generate_overall_qc_stats(df: pd.DataFrame) -> dict:
    """Generate overall QC statistics across all data.

    Args:
        df: DataFrame with QC flag columns.

    Returns:
        Dictionary with overall statistics.
    """
    total_rows = len(df)
    if total_rows == 0:
        return {"total_rows": 0, "error": "No data"}

    stats = {
        "total_rows": total_rows,
        "total_tickers": df["ticker"].nunique(),
        "date_range": {
            "start": df["date"].min().isoformat(),
            "end": df["date"].max().isoformat(),
        },
    }

    # QC counts
    for col in ["qc_missing_volume", "qc_zero_volume", "qc_spike", "qc_stale"]:
        if col in df.columns:
            count = df[col].sum()
            stats[f"{col}_count"] = int(count)
            stats[f"{col}_pct"] = round(100 * count / total_rows, 2)

    if "qc_has_issue" in df.columns:
        issue_count = df["qc_has_issue"].sum()
        stats["total_issues"] = int(issue_count)
        stats["total_issues_pct"] = round(100 * issue_count / total_rows, 2)
        stats["clean_rows"] = total_rows - int(issue_count)
        stats["clean_pct"] = round(100 * (total_rows - issue_count) / total_rows, 2)

    return stats
