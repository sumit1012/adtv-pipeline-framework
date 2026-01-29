"""Computation module for ADTV Pipeline.

This module provides ADTV (Average Daily Trading Volume) calculation
functions using rolling windows.

Functions:
    - compute_adtv: Main ADTV calculation
    - compute_adtv_lagged: Lagged ADTV for backtesting
    - compute_adtv_summary: Summary statistics per ticker
    - compute_volume_profile: Extended volume analytics
    - get_adtv_for_date: Point-in-time ADTV lookup

Usage:
    ```python
    from adtv_pipeline.compute import compute_adtv, compute_adtv_summary

    # Compute ADTV with 20 and 60 day windows
    df = compute_adtv(df, windows=[20, 60], min_periods=10)

    # Get summary
    summary = compute_adtv_summary(df)
    ```
"""

from .adtv import (
    compute_adtv,
    compute_adtv_lagged,
    compute_adtv_summary,
    compute_volume_profile,
    get_adtv_for_date,
)

__all__ = [
    "compute_adtv",
    "compute_adtv_lagged",
    "compute_adtv_summary",
    "compute_volume_profile",
    "get_adtv_for_date",
]
