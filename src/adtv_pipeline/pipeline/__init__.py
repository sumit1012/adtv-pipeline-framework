"""Pipeline module for ADTV Pipeline.

This module provides the main pipeline orchestrator that coordinates
all stages of the ADTV computation pipeline.

Usage:
    ```python
    from adtv_pipeline.pipeline import ADTVPipeline, run_pipeline
    from adtv_pipeline.config import load_config

    # Option 1: Using the pipeline class
    config = load_config("config.yaml")
    pipeline = ADTVPipeline(config)
    result = pipeline.run()

    # Option 2: Using the convenience function
    result = run_pipeline("config.yaml")

    if result.success:
        print(f"Outputs in: {result.run_dir}")
    ```
"""

from .orchestrator import ADTVPipeline, PipelineResult, run_pipeline, run_qc_only

__all__ = [
    "ADTVPipeline",
    "PipelineResult",
    "run_pipeline",
    "run_qc_only",
]
