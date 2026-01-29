"""Quality Control module for ADTV Pipeline.

This module provides data quality checks and remediation rules for
volume data. QC is essential for ensuring reliable ADTV calculations.

QC Checks Available:
    - missing_volume: Detects NaN volume values
    - zero_volume: Detects zero volume (trading halts)
    - spike: Detects volume outliers using rolling statistics
    - stale: Detects potentially stale data (experimental)

Remediation Actions:
    - flag: Keep data, preserve QC flag (default, safest)
    - drop: Remove flagged rows
    - interpolate: Fill missing values (missing volume only)
    - cap: Cap at threshold (spikes only)

Usage:
    ```python
    from adtv_pipeline.qc import run_all_checks, apply_remediation

    # Run QC checks
    df = run_all_checks(df, check_spikes=True)

    # Apply remediation
    df = apply_remediation(df, missing_action="drop", spike_action="cap")

    # Get summary
    summary = generate_qc_summary(df)
    ```
"""

from .checks import (
    QCFlag,
    QCResult,
    check_missing_volume,
    check_stale_data,
    check_volume_spikes,
    check_zero_volume,
    generate_overall_qc_stats,
    generate_qc_summary,
    run_all_checks,
)
from .remediation import (
    RemediationAction,
    apply_remediation,
    get_remediation_summary,
)

__all__ = [
    # Check functions
    "run_all_checks",
    "check_missing_volume",
    "check_zero_volume",
    "check_volume_spikes",
    "check_stale_data",
    # Summary functions
    "generate_qc_summary",
    "generate_overall_qc_stats",
    # Remediation
    "apply_remediation",
    "get_remediation_summary",
    "RemediationAction",
    # Types
    "QCFlag",
    "QCResult",
]
