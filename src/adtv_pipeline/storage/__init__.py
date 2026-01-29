"""Storage module for ADTV Pipeline.

This module provides output storage functionality:
- Parquet file writing with compression
- DuckDB interface for SQL queries
- Run directory management

Usage:
    ```python
    from adtv_pipeline.storage import (
        PipelineOutputWriter,
        DuckDBInterface,
        create_run_output_dir,
    )

    # Create run directory
    run_dir = create_run_output_dir("./outputs")

    # Write outputs
    writer = PipelineOutputWriter(run_dir)
    writer.write_adtv_timeseries(df)

    # Query outputs
    db = DuckDBInterface(run_dir)
    result = db.get_latest_adtv()
    db.close()
    ```
"""

from .duckdb_interface import (
    DuckDBInterface,
    create_analytics_db,
    query_parquet_direct,
)
from .parquet_writer import (
    PipelineOutputWriter,
    create_run_output_dir,
    get_parquet_metadata,
    read_parquet,
    write_parquet,
)

__all__ = [
    # Parquet functions
    "write_parquet",
    "read_parquet",
    "create_run_output_dir",
    "get_parquet_metadata",
    "PipelineOutputWriter",
    # DuckDB functions
    "DuckDBInterface",
    "create_analytics_db",
    "query_parquet_direct",
]
