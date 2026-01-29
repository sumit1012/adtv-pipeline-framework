"""ADTV (Average Daily Trading Volume) computation.

ADTV is a key metric in quantitative finance used for:
- Liquidity assessment
- Order sizing (e.g., "trade no more than 5% of 20-day ADTV")
- Risk management
- Index eligibility screening

This module computes rolling ADTV over configurable time windows.
"""

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def compute_adtv(
    df: pd.DataFrame,
    windows: list[int] | None = None,
    min_periods: int = 10,
    volume_col: str = "volume",
) -> pd.DataFrame:
    """Compute rolling ADTV for multiple windows.

    ADTV is computed as the simple rolling mean of daily volume.
    Each window creates a new column: adtv_{window}

    Args:
        df: DataFrame with 'ticker', 'date', and volume column.
        windows: List of rolling window sizes in trading days.
                Default: [20, 60] (roughly 1 month and 3 months).
        min_periods: Minimum observations required for valid ADTV.
                    Rows with fewer observations will have NaN.
        volume_col: Name of the volume column.

    Returns:
        DataFrame with ADTV columns added (e.g., 'adtv_20', 'adtv_60').
        The DataFrame is sorted by [ticker, date].

    Example:
        ```python
        df = compute_adtv(df, windows=[20, 60], min_periods=10)

        # Access 20-day ADTV
        print(df[["date", "ticker", "volume", "adtv_20"]].tail())
        ```

    Note:
        - ADTV is calculated per-ticker
        - The calculation uses a simple mean (not volume-weighted)
        - For proper backtesting, use lagged ADTV to avoid look-ahead bias
    """
    if windows is None:
        windows = [20, 60]

    logger.info(f"Computing ADTV for windows: {windows}")

    result = df.copy()
    result = result.sort_values(["ticker", "date"])

    for window in windows:
        col_name = f"adtv_{window}"

        # Compute rolling mean per ticker
        result[col_name] = result.groupby("ticker")[volume_col].transform(
            lambda x: x.rolling(window=window, min_periods=min_periods).mean()
        )

        # Log statistics
        valid_count = result[col_name].notna().sum()
        total_count = len(result)
        logger.info(
            f"  {col_name}: {valid_count}/{total_count} valid values "
            f"({100*valid_count/total_count:.1f}%)"
        )

    return result


def compute_adtv_lagged(
    df: pd.DataFrame,
    windows: list[int] | None = None,
    min_periods: int = 10,
    lag: int = 1,
    volume_col: str = "volume",
) -> pd.DataFrame:
    """Compute lagged rolling ADTV (for backtesting).

    This version shifts the ADTV calculation by 'lag' days to avoid
    look-ahead bias in backtesting scenarios. The ADTV on day T
    reflects the rolling mean up to day T-lag.

    Args:
        df: DataFrame with 'ticker', 'date', and volume column.
        windows: List of rolling window sizes.
        min_periods: Minimum observations required.
        lag: Number of days to lag the calculation.
        volume_col: Name of the volume column.

    Returns:
        DataFrame with lagged ADTV columns (e.g., 'adtv_20_lag1').

    Example:
        ```python
        # For backtesting: use yesterday's ADTV
        df = compute_adtv_lagged(df, windows=[20], lag=1)
        ```
    """
    if windows is None:
        windows = [20, 60]

    logger.info(f"Computing lagged ADTV (lag={lag}) for windows: {windows}")

    result = df.copy()
    result = result.sort_values(["ticker", "date"])

    for window in windows:
        col_name = f"adtv_{window}_lag{lag}"

        # Compute rolling mean and then shift
        result[col_name] = result.groupby("ticker")[volume_col].transform(
            lambda x: x.rolling(window=window, min_periods=min_periods).mean().shift(lag)
        )

    return result


def compute_adtv_summary(
    df: pd.DataFrame,
    windows: list[int] | None = None,
) -> pd.DataFrame:
    """Generate ADTV summary statistics per ticker.

    Provides latest ADTV values and statistics for each ticker,
    useful for quick analysis and reporting.

    Args:
        df: DataFrame with ADTV columns.
        windows: Windows to summarize (default: auto-detect from columns).

    Returns:
        DataFrame with summary per ticker:
        - as_of_date: Latest date in data
        - adtv_{window}: Latest ADTV value
        - adtv_{window}_mean: Mean ADTV over entire period
        - adtv_{window}_std: Std dev of ADTV
        - adtv_{window}_min: Min ADTV
        - adtv_{window}_max: Max ADTV
    """
    # Auto-detect windows from columns if not provided
    if windows is None:
        windows = []
        for col in df.columns:
            if col.startswith("adtv_") and col.count("_") == 1:
                try:
                    window = int(col.split("_")[1])
                    windows.append(window)
                except ValueError:
                    continue

    if not windows:
        logger.warning("No ADTV columns found for summary")
        return pd.DataFrame(columns=["ticker"])

    # Get latest values per ticker
    latest = df.sort_values("date").groupby("ticker").last().reset_index()

    summary_cols = ["ticker"]
    summary = latest[["ticker"]].copy()
    summary["as_of_date"] = latest["date"]

    for window in windows:
        col = f"adtv_{window}"
        if col not in df.columns:
            continue

        # Latest value
        summary[col] = latest[col]

        # Statistics over full period
        stats = df.groupby("ticker")[col].agg(["mean", "std", "min", "max"])
        stats.columns = [f"{col}_{s}" for s in stats.columns]
        summary = summary.merge(stats, on="ticker", how="left")

    return summary


def compute_volume_profile(
    df: pd.DataFrame,
    windows: list[int] | None = None,
) -> pd.DataFrame:
    """Compute volume profile metrics per ticker.

    Provides additional volume analytics beyond basic ADTV:
    - Volume variability (coefficient of variation)
    - Volume trend (recent vs historical)
    - Volume rank within universe

    Args:
        df: DataFrame with ADTV columns.
        windows: Windows to analyze.

    Returns:
        DataFrame with volume profile metrics per ticker.
    """
    if windows is None:
        windows = [20, 60]

    profiles = []

    for ticker in df["ticker"].unique():
        ticker_data = df[df["ticker"] == ticker].copy()

        if len(ticker_data) == 0:
            continue

        profile: dict[str, Any] = {"ticker": ticker}

        # Latest date
        profile["as_of_date"] = ticker_data["date"].max()

        # Total data points
        profile["data_points"] = len(ticker_data)

        for window in windows:
            col = f"adtv_{window}"
            if col not in ticker_data.columns:
                continue

            # Latest ADTV
            latest_adtv = ticker_data[col].iloc[-1]
            profile[f"{col}_latest"] = latest_adtv

            # Mean ADTV
            mean_adtv = ticker_data[col].mean()
            profile[f"{col}_mean"] = mean_adtv

            # Coefficient of variation (variability)
            std_adtv = ticker_data[col].std()
            if mean_adtv > 0:
                profile[f"{col}_cv"] = std_adtv / mean_adtv
            else:
                profile[f"{col}_cv"] = np.nan

            # Trend: ratio of recent to historical
            if len(ticker_data) >= window * 2:
                recent_mean = ticker_data[col].iloc[-window:].mean()
                historical_mean = ticker_data[col].iloc[:-window].mean()
                if historical_mean > 0:
                    profile[f"{col}_trend"] = recent_mean / historical_mean
                else:
                    profile[f"{col}_trend"] = np.nan

        profiles.append(profile)

    result = pd.DataFrame(profiles)

    # Add universe rank by volume
    for window in windows:
        col = f"adtv_{window}_latest"
        if col in result.columns:
            result[f"adtv_{window}_rank"] = result[col].rank(
                ascending=False, method="dense"
            )

    return result


def get_adtv_for_date(
    df: pd.DataFrame,
    target_date: pd.Timestamp | str,
    window: int = 20,
) -> pd.DataFrame:
    """Get ADTV values for a specific date.

    Useful for point-in-time analysis or order sizing.

    Args:
        df: DataFrame with ADTV columns.
        target_date: Date to get ADTV for.
        window: ADTV window to use.

    Returns:
        DataFrame with ticker and ADTV for the target date.
    """
    target_date = pd.to_datetime(target_date)
    col = f"adtv_{window}"

    if col not in df.columns:
        raise ValueError(f"Column {col} not found. Run compute_adtv first.")

    date_data = df[df["date"] == target_date][["ticker", "date", col]].copy()

    if date_data.empty:
        logger.warning(f"No data found for date {target_date}")

    return date_data
