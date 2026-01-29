"""ADTV Production Pipeline + Source Onboarding Framework.

A production-grade, config-driven pipeline for computing Average Daily
Trading Volume (ADTV) with comprehensive QC checks, remediation rules,
and a modular data-source adapter framework.

Quick Start:
    ```python
    from adtv_pipeline.pipeline import run_pipeline

    # Run from config file
    result = run_pipeline("config.yaml")

    if result.success:
        print(f"Outputs in: {result.run_dir}")
    ```

Or use the CLI:
    ```bash
    adtv run config.yaml
    adtv query outputs/run_xxx --latest
    ```

Modules:
    - config: Configuration loading and validation
    - adapters: Data source adapters (yfinance, etc.)
    - qc: Quality control checks and remediation
    - compute: ADTV calculation
    - storage: Parquet and DuckDB output
    - pipeline: Main orchestrator
    - visualization: Charts and dashboards
    - utils: Logging and reproducibility utilities
"""

__version__ = "0.1.0"
__author__ = "ADTV Pipeline Contributors"

# Convenience imports
from adtv_pipeline.config import PipelineSettings, load_config
from adtv_pipeline.pipeline import ADTVPipeline, PipelineResult, run_pipeline

__all__ = [
    # Version
    "__version__",
    # Main classes
    "ADTVPipeline",
    "PipelineResult",
    "PipelineSettings",
    # Functions
    "run_pipeline",
    "load_config",
]
