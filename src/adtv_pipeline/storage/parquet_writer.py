"""Parquet file output handling.

This module provides functions for writing pipeline outputs to Parquet format.
Parquet is chosen for its:
- Efficient columnar storage
- Good compression ratios
- Fast analytical queries
- Wide tool support (DuckDB, Spark, etc.)
"""

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)


# Schema definitions for type safety and documentation
ADTV_TIMESERIES_SCHEMA = pa.schema([
    ("date", pa.timestamp("ns")),
    ("ticker", pa.string()),
    ("open", pa.float64()),
    ("high", pa.float64()),
    ("low", pa.float64()),
    ("close", pa.float64()),
    ("volume", pa.float64()),
    ("adtv_20", pa.float64()),
    ("adtv_60", pa.float64()),
    ("qc_missing_volume", pa.bool_()),
    ("qc_zero_volume", pa.bool_()),
    ("qc_spike", pa.bool_()),
    ("qc_has_issue", pa.bool_()),
])

QC_FLAGS_SCHEMA = pa.schema([
    ("date", pa.timestamp("ns")),
    ("ticker", pa.string()),
    ("qc_missing_volume", pa.bool_()),
    ("qc_zero_volume", pa.bool_()),
    ("qc_spike", pa.bool_()),
    ("qc_stale", pa.bool_()),
    ("qc_has_issue", pa.bool_()),
    ("remediation_applied", pa.string()),
])


def write_parquet(
    df: pd.DataFrame,
    output_path: Path | str,
    compression: str = "snappy",
) -> Path:
    """Write DataFrame to Parquet file.

    Args:
        df: DataFrame to write.
        output_path: Output file path.
        compression: Compression codec ("snappy", "gzip", "none").

    Returns:
        Path to the written file.

    Example:
        ```python
        path = write_parquet(df, "outputs/data.parquet", compression="snappy")
        ```
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Handle compression
    compression_arg = compression if compression != "none" else None

    # Write using pandas (simpler, handles schema inference)
    df.to_parquet(
        output_path,
        compression=compression_arg,
        index=False,
        engine="pyarrow",
    )

    size_bytes = output_path.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    logger.info(f"Wrote {len(df)} rows to {output_path} ({size_mb:.2f} MB)")

    return output_path


def read_parquet(file_path: Path | str) -> pd.DataFrame:
    """Read Parquet file into DataFrame.

    Args:
        file_path: Path to Parquet file.

    Returns:
        DataFrame with file contents.
    """
    return pd.read_parquet(file_path)


def create_run_output_dir(base_path: str | Path) -> Path:
    """Create timestamped output directory for a pipeline run.

    Creates a directory with format: run_YYYYMMDD_HHMMSS

    Args:
        base_path: Base directory for outputs.

    Returns:
        Path to the created run directory.

    Example:
        ```python
        run_dir = create_run_output_dir("./outputs")
        # Returns: Path("./outputs/run_20240115_143022")
        ```
    """
    base_path = Path(base_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = base_path / f"run_{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Created run directory: {run_dir}")
    return run_dir


class PipelineOutputWriter:
    """Handles writing all pipeline outputs to a run directory.

    This class manages the output files for a single pipeline run,
    ensuring consistent naming and tracking of written files.

    Attributes:
        run_dir: Directory for this run's outputs.
        compression: Parquet compression codec.
        written_files: List of files written so far.

    Example:
        ```python
        writer = PipelineOutputWriter(run_dir, compression="snappy")
        writer.write_adtv_timeseries(df)
        writer.write_qc_flags(df)
        print(f"Files written: {writer.written_files}")
        ```
    """

    def __init__(self, run_dir: Path | str, compression: str = "snappy"):
        """Initialize the output writer.

        Args:
            run_dir: Directory to write outputs to.
            compression: Parquet compression codec.
        """
        self.run_dir = Path(run_dir)
        self.compression = compression
        self.written_files: list[Path] = []

        # Ensure directory exists
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def write_adtv_timeseries(self, df: pd.DataFrame) -> Path:
        """Write ADTV timeseries data.

        This is the main output file containing all OHLCV data,
        computed ADTV values, and QC flags.

        Args:
            df: DataFrame with ADTV and QC columns.

        Returns:
            Path to written file.
        """
        path = self.run_dir / "adtv_timeseries.parquet"
        write_parquet(df, path, self.compression)
        self.written_files.append(path)
        return path

    def write_qc_flags(self, df: pd.DataFrame) -> Path:
        """Write QC flags data (subset of columns).

        Extracts only the QC-related columns for focused analysis.

        Args:
            df: DataFrame with QC columns.

        Returns:
            Path to written file.
        """
        # Select QC-related columns
        qc_cols = ["date", "ticker"]
        qc_cols.extend([c for c in df.columns if c.startswith("qc_")])

        if "remediation_applied" in df.columns:
            qc_cols.append("remediation_applied")

        qc_df = df[qc_cols].copy()

        path = self.run_dir / "qc_flags.parquet"
        write_parquet(qc_df, path, self.compression)
        self.written_files.append(path)
        return path

    def write_qc_summary(self, df: pd.DataFrame) -> Path:
        """Write QC summary statistics.

        Args:
            df: QC summary DataFrame (from generate_qc_summary).

        Returns:
            Path to written file.
        """
        path = self.run_dir / "qc_summary.parquet"
        write_parquet(df, path, self.compression)
        self.written_files.append(path)
        return path

    def write_adtv_summary(self, df: pd.DataFrame) -> Path:
        """Write ADTV summary statistics.

        Args:
            df: ADTV summary DataFrame (from compute_adtv_summary).

        Returns:
            Path to written file.
        """
        path = self.run_dir / "adtv_summary.parquet"
        write_parquet(df, path, self.compression)
        self.written_files.append(path)
        return path

    def write_raw_data(self, df: pd.DataFrame) -> Path:
        """Write raw ingested data (optional).

        Useful for debugging or data lineage.

        Args:
            df: Raw OHLCV DataFrame from adapter.

        Returns:
            Path to written file.
        """
        path = self.run_dir / "raw_data.parquet"
        write_parquet(df, path, self.compression)
        self.written_files.append(path)
        return path

    def get_written_files(self) -> list[Path]:
        """Get list of all files written.

        Returns:
            List of file paths.
        """
        return self.written_files.copy()


def get_parquet_metadata(file_path: Path | str) -> dict:
    """Get metadata from a Parquet file.

    Args:
        file_path: Path to Parquet file.

    Returns:
        Dictionary with file metadata.
    """
    file_path = Path(file_path)

    parquet_file = pq.ParquetFile(file_path)
    metadata = parquet_file.metadata

    return {
        "file_path": str(file_path),
        "num_rows": metadata.num_rows,
        "num_columns": metadata.num_columns,
        "num_row_groups": metadata.num_row_groups,
        "created_by": metadata.created_by,
        "format_version": metadata.format_version,
        "file_size_bytes": file_path.stat().st_size,
        "schema": [
            {"name": f.name, "type": str(f.physical_type)}
            for f in parquet_file.schema_arrow
        ],
    }
