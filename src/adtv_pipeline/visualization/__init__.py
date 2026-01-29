"""Visualization module for ADTV Pipeline.

Provides charting and visualization capabilities for ADTV data,
QC analysis, and volume distributions.

Includes:
- Static matplotlib charts (ADTVVisualizer)
- Interactive Streamlit dashboard (run_dashboard)
"""

from adtv_pipeline.visualization.charts import (
    ADTVVisualizer,
    plot_adtv_timeseries,
    plot_qc_summary,
    plot_volume_distribution,
    plot_adtv_comparison,
    create_dashboard,
)

# Lazy import for dashboard to avoid streamlit dependency at import time
def run_dashboard(run_dir: str):
    """Launch the interactive Streamlit dashboard.

    Args:
        run_dir: Path to the pipeline run directory

    Raises:
        ImportError: If streamlit is not installed
    """
    from adtv_pipeline.visualization.dashboard import run_dashboard as _run
    _run(run_dir)


__all__ = [
    "ADTVVisualizer",
    "plot_adtv_timeseries",
    "plot_qc_summary",
    "plot_volume_distribution",
    "plot_adtv_comparison",
    "create_dashboard",
    "run_dashboard",
]
