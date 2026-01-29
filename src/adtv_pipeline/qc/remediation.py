"""Remediation rules for QC-flagged data.

This module provides functions to handle data that has been flagged
by QC checks. Remediation actions include:

- flag: Keep data, flag is preserved (default - safest)
- drop: Remove rows with this issue
- interpolate: Linear interpolation (for missing volume only)
- cap: Cap values at threshold (for spikes only)

The choice of remediation depends on your use case:
- For analytics: 'flag' lets you analyze issues separately
- For production: 'drop' or 'cap' may be appropriate
- For backtesting: 'interpolate' can fill gaps but introduces bias
"""

import logging
from typing import Literal

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

RemediationAction = Literal["flag", "drop", "interpolate", "cap"]


def apply_remediation(
    df: pd.DataFrame,
    missing_action: RemediationAction = "flag",
    zero_action: RemediationAction = "flag",
    spike_action: RemediationAction = "flag",
) -> pd.DataFrame:
    """Apply remediation rules to QC-flagged data.

    This function applies the specified remediation action to each
    category of QC issue. Actions are applied in order:
    1. Missing volume
    2. Zero volume
    3. Spikes

    Args:
        df: DataFrame with QC flags (from run_all_checks).
        missing_action: Action for missing volume.
            - "flag": Keep data (default)
            - "drop": Remove rows
            - "interpolate": Linear interpolation
        zero_action: Action for zero volume.
            - "flag": Keep data (default)
            - "drop": Remove rows
        spike_action: Action for spikes.
            - "flag": Keep data (default)
            - "drop": Remove rows
            - "cap": Cap at rolling threshold

    Returns:
        DataFrame with remediation applied and 'remediation_applied' column.

    Example:
        ```python
        # Flag everything (safest - default)
        df = apply_remediation(df)

        # Drop missing, flag others
        df = apply_remediation(df, missing_action="drop")

        # Interpolate missing, cap spikes
        df = apply_remediation(
            df,
            missing_action="interpolate",
            spike_action="cap",
        )
        ```
    """
    logger.info(
        f"Applying remediation: "
        f"missing={missing_action}, zero={zero_action}, spike={spike_action}"
    )

    result = df.copy()

    # Initialize remediation tracking column
    result["remediation_applied"] = ""

    rows_before = len(result)

    # 1. Handle missing volume
    result = _apply_missing_remediation(result, missing_action)

    # 2. Handle zero volume
    result = _apply_zero_remediation(result, zero_action)

    # 3. Handle spikes
    result = _apply_spike_remediation(result, spike_action)

    rows_after = len(result)
    if rows_before != rows_after:
        logger.info(
            f"Remediation removed {rows_before - rows_after} rows "
            f"({rows_before} -> {rows_after})"
        )

    return result


def _apply_missing_remediation(
    df: pd.DataFrame,
    action: RemediationAction,
) -> pd.DataFrame:
    """Apply remediation for missing volume.

    Args:
        df: DataFrame with 'qc_missing_volume' column.
        action: Remediation action.

    Returns:
        DataFrame with remediation applied.
    """
    if "qc_missing_volume" not in df.columns:
        return df

    mask = df["qc_missing_volume"]
    count = mask.sum()

    if count == 0:
        return df

    if action == "flag":
        # No action needed, flag is already present
        logger.debug(f"Flagged {count} rows with missing volume (no remediation)")

    elif action == "drop":
        logger.info(f"Dropping {count} rows with missing volume")
        df.loc[mask, "remediation_applied"] = "dropped_missing"
        df = df[~mask].copy()

    elif action == "interpolate":
        df = _interpolate_missing_volume(df)

    return df


def _apply_zero_remediation(
    df: pd.DataFrame,
    action: RemediationAction,
) -> pd.DataFrame:
    """Apply remediation for zero volume.

    Args:
        df: DataFrame with 'qc_zero_volume' column.
        action: Remediation action.

    Returns:
        DataFrame with remediation applied.
    """
    if "qc_zero_volume" not in df.columns:
        return df

    mask = df["qc_zero_volume"]
    count = mask.sum()

    if count == 0:
        return df

    if action == "flag":
        logger.debug(f"Flagged {count} rows with zero volume (no remediation)")

    elif action == "drop":
        logger.info(f"Dropping {count} rows with zero volume")
        df.loc[mask, "remediation_applied"] = "dropped_zero"
        df = df[~mask].copy()

    return df


def _apply_spike_remediation(
    df: pd.DataFrame,
    action: RemediationAction,
) -> pd.DataFrame:
    """Apply remediation for volume spikes.

    Args:
        df: DataFrame with 'qc_spike' column.
        action: Remediation action.

    Returns:
        DataFrame with remediation applied.
    """
    if "qc_spike" not in df.columns:
        return df

    mask = df["qc_spike"]
    count = mask.sum()

    if count == 0:
        return df

    if action == "flag":
        logger.debug(f"Flagged {count} volume spikes (no remediation)")

    elif action == "drop":
        logger.info(f"Dropping {count} rows with volume spikes")
        df.loc[mask, "remediation_applied"] = "dropped_spike"
        df = df[~mask].copy()

    elif action == "cap":
        df = _cap_volume_spikes(df)

    return df


def _interpolate_missing_volume(
    df: pd.DataFrame,
    limit: int = 3,
) -> pd.DataFrame:
    """Interpolate missing volume values within each ticker.

    Uses linear interpolation with a limit on consecutive NaN values.
    This prevents interpolation across large gaps.

    Args:
        df: DataFrame with 'ticker', 'date', 'volume' columns.
        limit: Maximum consecutive NaN values to interpolate.

    Returns:
        DataFrame with interpolated values.

    Note:
        Interpolation introduces synthetic data and may not be
        appropriate for all use cases. Use with caution.
    """
    df = df.copy()
    df = df.sort_values(["ticker", "date"])

    # Track which values were originally missing
    missing_mask = df["qc_missing_volume"].copy()

    # Interpolate within each ticker
    df["volume"] = df.groupby("ticker")["volume"].transform(
        lambda x: x.interpolate(method="linear", limit=limit)
    )

    # Mark which rows were interpolated (were missing, now have value)
    interpolated_mask = missing_mask & df["volume"].notna()
    df.loc[interpolated_mask, "remediation_applied"] = "interpolated"

    interpolated_count = interpolated_mask.sum()
    if interpolated_count > 0:
        logger.info(f"Interpolated {interpolated_count} missing volume values")

    # Some values may still be missing if they exceeded the limit
    still_missing = missing_mask & df["volume"].isna()
    if still_missing.sum() > 0:
        logger.warning(
            f"{still_missing.sum()} values could not be interpolated "
            f"(exceeded limit of {limit} consecutive NaN)"
        )

    return df


def _cap_volume_spikes(
    df: pd.DataFrame,
    cap_multiplier: float = 3.0,
    lookback: int = 20,
) -> pd.DataFrame:
    """Cap spike volumes at rolling threshold.

    Caps volume at: rolling_mean + (cap_multiplier * rolling_std)

    Args:
        df: DataFrame with volume data.
        cap_multiplier: Multiplier for standard deviation.
        lookback: Rolling window size.

    Returns:
        DataFrame with capped values.
    """
    df = df.copy()
    df = df.sort_values(["ticker", "date"])

    original_volume = df["volume"].copy()

    def cap_group(group: pd.DataFrame) -> pd.Series:
        """Cap spikes within a single ticker."""
        vol = group["volume"]

        # Calculate rolling stats
        rolling_mean = vol.rolling(window=lookback, min_periods=5).mean()
        rolling_std = vol.rolling(window=lookback, min_periods=5).std()

        # Calculate cap threshold
        cap_threshold = rolling_mean + (cap_multiplier * rolling_std)

        # Apply cap
        return vol.clip(upper=cap_threshold)

    # Apply capping per ticker
    df["volume"] = df.groupby("ticker", group_keys=False).apply(
        lambda g: cap_group(g),
        include_groups=False,
    )

    # Mark capped rows
    capped_mask = df["volume"] != original_volume
    df.loc[capped_mask, "remediation_applied"] = "capped"

    capped_count = capped_mask.sum()
    if capped_count > 0:
        logger.info(f"Capped {capped_count} spike values")

    return df


def get_remediation_summary(df: pd.DataFrame) -> dict:
    """Get summary of remediation actions applied.

    Args:
        df: DataFrame with 'remediation_applied' column.

    Returns:
        Dictionary with counts of each remediation action.
    """
    if "remediation_applied" not in df.columns:
        return {"error": "No remediation_applied column found"}

    # Count each action
    action_counts = df["remediation_applied"].value_counts().to_dict()

    # Clean up empty string count
    if "" in action_counts:
        action_counts["no_action"] = action_counts.pop("")

    return {
        "total_rows": len(df),
        "actions": action_counts,
    }
