"""Utilities module for ADTV Pipeline.

Provides logging, reproducibility, and general utilities:
- Logging configuration and context managers
- File hashing and run manifests
- Reproducibility verification

Usage:
    ```python
    from adtv_pipeline.utils import (
        setup_logging,
        RunManifest,
        compute_file_hash,
    )

    # Setup logging
    logger = setup_logging(level="INFO", log_to_file=True)

    # Create run manifest
    manifest = RunManifest(run_dir, config_path="config.yaml")
    manifest.add_output("data", "output.parquet", row_count=1000)
    manifest.save()
    ```
"""

from .logging_config import (
    PipelineLogContext,
    get_logger,
    setup_logging,
)
from .reproducibility import (
    RunManifest,
    compare_parquet_files,
    compute_dataframe_hash,
    compute_file_hash,
    verify_reproducibility,
)

__all__ = [
    # Logging
    "setup_logging",
    "get_logger",
    "PipelineLogContext",
    # Reproducibility
    "compute_file_hash",
    "compute_dataframe_hash",
    "RunManifest",
    "verify_reproducibility",
    "compare_parquet_files",
]
