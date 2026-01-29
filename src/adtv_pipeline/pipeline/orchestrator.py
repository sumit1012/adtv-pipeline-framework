"""Pipeline orchestrator - coordinates all pipeline stages.

The orchestrator is the main entry point for running the ADTV pipeline.
It coordinates:
1. Data fetching from configured source
2. QC checks and remediation
3. ADTV computation
4. Output storage

All stages are logged and timed, with results captured in a run manifest.
"""

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from adtv_pipeline.adapters import get_adapter
from adtv_pipeline.compute import compute_adtv, compute_adtv_summary
from adtv_pipeline.config import PipelineSettings
from adtv_pipeline.qc import apply_remediation, generate_qc_summary, run_all_checks
from adtv_pipeline.storage import (
    DuckDBInterface,
    PipelineOutputWriter,
    create_analytics_db,
    create_run_output_dir,
)
from adtv_pipeline.utils import RunManifest

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Result of a pipeline run.

    Attributes:
        success: Whether the pipeline completed successfully.
        run_dir: Directory containing run outputs.
        manifest_path: Path to the run manifest file.
        error: Error message if pipeline failed.
        metrics: Dictionary of run metrics (timing, counts, etc.).
    """

    success: bool
    run_dir: Path
    manifest_path: Path | None = None
    error: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)


class ADTVPipeline:
    """Main pipeline orchestrator for ADTV computation.

    Coordinates all stages of the pipeline:
    1. Fetch: Retrieve OHLCV data from configured source
    2. QC: Run quality checks and apply remediation
    3. Compute: Calculate rolling ADTV
    4. Store: Write outputs to Parquet + DuckDB

    Example:
        ```python
        from adtv_pipeline.config import load_config

        config = load_config("config.yaml")
        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        if result.success:
            print(f"Outputs in: {result.run_dir}")
        ```
    """

    def __init__(self, config: PipelineSettings):
        """Initialize the pipeline.

        Args:
            config: Pipeline configuration settings.
        """
        self.config = config
        self.data: pd.DataFrame | None = None
        self.qc_data: pd.DataFrame | None = None
        self.adtv_data: pd.DataFrame | None = None

    def run(self, config_path: Path | str | None = None) -> PipelineResult:
        """Execute the full pipeline.

        Args:
            config_path: Optional path to config file (for manifest tracking).

        Returns:
            PipelineResult with run details and metrics.
        """
        start_time = time.perf_counter()

        logger.info("=" * 60)
        logger.info(f"Starting pipeline: {self.config.pipeline.name}")
        logger.info(f"Version: {self.config.pipeline.version}")
        logger.info("=" * 60)

        logger.info(f"Tickers: {len(self.config.universe.tickers)}")
        logger.info(f"Date range: {self.config.date_range.start_date} to {self.config.date_range.end_date}")
        logger.info(f"ADTV windows: {self.config.adtv.rolling_windows}")
        logger.info(f"Data source: {self.config.data_source.primary}")

        # Create run directory
        run_dir = create_run_output_dir(self.config.output.base_path)
        manifest = RunManifest(run_dir, config_path)

        try:
            # Stage 1: Fetch data
            logger.info("-" * 40)
            logger.info("Stage 1: Fetching data")
            logger.info("-" * 40)

            fetch_start = time.perf_counter()
            self._fetch_data()
            fetch_time = time.perf_counter() - fetch_start

            manifest.add_metric("fetch_time_seconds", round(fetch_time, 2))
            manifest.add_metric("rows_fetched", len(self.data))
            manifest.add_metric("tickers_fetched", self.data["ticker"].nunique())

            logger.info(f"Fetch completed in {fetch_time:.2f}s")

            # Stage 2: QC checks
            logger.info("-" * 40)
            logger.info("Stage 2: QC checks and remediation")
            logger.info("-" * 40)

            qc_start = time.perf_counter()
            self._run_qc()
            qc_time = time.perf_counter() - qc_start

            manifest.add_metric("qc_time_seconds", round(qc_time, 2))
            manifest.add_metric("rows_after_qc", len(self.qc_data))

            # Log QC stats
            qc_issues = self.qc_data["qc_has_issue"].sum()
            manifest.add_metric("qc_issues_flagged", int(qc_issues))

            logger.info(f"QC completed in {qc_time:.2f}s")

            # Stage 3: Compute ADTV
            logger.info("-" * 40)
            logger.info("Stage 3: Computing ADTV")
            logger.info("-" * 40)

            compute_start = time.perf_counter()
            self._compute_adtv()
            compute_time = time.perf_counter() - compute_start

            manifest.add_metric("compute_time_seconds", round(compute_time, 2))

            logger.info(f"Compute completed in {compute_time:.2f}s")

            # Stage 4: Store outputs
            logger.info("-" * 40)
            logger.info("Stage 4: Storing outputs")
            logger.info("-" * 40)

            store_start = time.perf_counter()
            writer = self._store_outputs(run_dir)
            store_time = time.perf_counter() - store_start

            manifest.add_metric("store_time_seconds", round(store_time, 2))
            manifest.add_metric("files_written", len(writer.written_files))

            logger.info(f"Store completed in {store_time:.2f}s")

            # Create DuckDB database if configured
            if self.config.output.create_duckdb:
                db_path = create_analytics_db(run_dir)
                manifest.add_metric("duckdb_created", True)
                manifest.add_metric("duckdb_path", str(db_path.name))

            # Record outputs in manifest
            for path in writer.written_files:
                df = pd.read_parquet(path)
                manifest.add_output(path.stem, path, row_count=len(df))

            # Calculate total time
            total_time = time.perf_counter() - start_time
            manifest.add_metric("total_time_seconds", round(total_time, 2))
            manifest.add_metric("tickers_processed", self.adtv_data["ticker"].nunique())

            # Save manifest
            manifest_path = manifest.save()

            logger.info("=" * 60)
            logger.info("Pipeline completed successfully")
            logger.info(f"Total time: {total_time:.2f}s")
            logger.info(f"Outputs in: {run_dir}")
            logger.info("=" * 60)

            return PipelineResult(
                success=True,
                run_dir=run_dir,
                manifest_path=manifest_path,
                metrics=manifest.metrics,
            )

        except Exception as e:
            logger.error("=" * 60)
            logger.error(f"Pipeline failed: {e}")
            logger.error("=" * 60)

            # Save partial manifest
            manifest.add_metric("error", str(e))
            try:
                manifest_path = manifest.save()
            except Exception:
                manifest_path = None

            return PipelineResult(
                success=False,
                run_dir=run_dir,
                manifest_path=manifest_path,
                error=str(e),
            )

    def _fetch_data(self) -> None:
        """Fetch OHLCV data from configured source."""
        adapter = get_adapter(self.config.data_source.primary)

        logger.info(f"Using adapter: {adapter.SOURCE_NAME}")
        logger.info(f"Fetching {len(self.config.universe.tickers)} tickers...")

        self.data = adapter.fetch_ohlcv(
            tickers=self.config.universe.tickers,
            start_date=self.config.date_range.start_date,
            end_date=self.config.date_range.end_date,
        )

        logger.info(
            f"Fetched {len(self.data)} rows for "
            f"{self.data['ticker'].nunique()} tickers"
        )

    def _run_qc(self) -> None:
        """Run QC checks and apply remediation."""
        qc_config = self.config.qc

        logger.info("Running QC checks...")
        logger.info(f"  Missing volume check: {qc_config.checks.missing_volume}")
        logger.info(f"  Zero volume check: {qc_config.checks.zero_volume}")
        logger.info(f"  Spike detection: {qc_config.checks.spike_detection}")

        # Run checks
        self.qc_data = run_all_checks(
            self.data,
            check_missing=qc_config.checks.missing_volume,
            check_zero=qc_config.checks.zero_volume,
            check_spikes=qc_config.checks.spike_detection,
            check_stale=qc_config.checks.stale_data,
            spike_std_multiplier=qc_config.thresholds.spike_std_multiplier,
            spike_lookback=qc_config.thresholds.spike_lookback,
        )

        # Log QC summary
        qc_summary = generate_qc_summary(self.qc_data)
        logger.info("QC Summary by ticker:")
        for _, row in qc_summary.iterrows():
            logger.info(
                f"  {row['ticker']}: {row['qc_clean_pct']:.1f}% clean "
                f"({row['total_rows']} rows)"
            )

        # Apply remediation
        logger.info("Applying remediation rules...")
        logger.info(f"  Missing volume: {qc_config.remediation.missing_volume}")
        logger.info(f"  Zero volume: {qc_config.remediation.zero_volume}")
        logger.info(f"  Spikes: {qc_config.remediation.spike}")

        self.qc_data = apply_remediation(
            self.qc_data,
            missing_action=qc_config.remediation.missing_volume,
            zero_action=qc_config.remediation.zero_volume,
            spike_action=qc_config.remediation.spike,
        )

    def _compute_adtv(self) -> None:
        """Compute rolling ADTV values."""
        logger.info(f"Computing ADTV with windows: {self.config.adtv.rolling_windows}")
        logger.info(f"Minimum periods: {self.config.adtv.min_periods}")

        self.adtv_data = compute_adtv(
            self.qc_data,
            windows=self.config.adtv.rolling_windows,
            min_periods=self.config.adtv.min_periods,
        )

        # Log summary
        for window in self.config.adtv.rolling_windows:
            col = f"adtv_{window}"
            valid_count = self.adtv_data[col].notna().sum()
            logger.info(f"  {col}: {valid_count} valid values")

    def _store_outputs(self, run_dir: Path) -> PipelineOutputWriter:
        """Store all outputs to Parquet files."""
        writer = PipelineOutputWriter(
            run_dir=run_dir,
            compression=self.config.output.compression,
        )

        # Write main ADTV timeseries
        logger.info("Writing adtv_timeseries.parquet...")
        writer.write_adtv_timeseries(self.adtv_data)

        # Write QC flags
        logger.info("Writing qc_flags.parquet...")
        writer.write_qc_flags(self.adtv_data)

        # Write QC summary
        logger.info("Writing qc_summary.parquet...")
        qc_summary = generate_qc_summary(self.adtv_data)
        writer.write_qc_summary(qc_summary)

        # Write ADTV summary
        logger.info("Writing adtv_summary.parquet...")
        adtv_summary = compute_adtv_summary(
            self.adtv_data,
            windows=self.config.adtv.rolling_windows,
        )
        writer.write_adtv_summary(adtv_summary)

        logger.info(f"Wrote {len(writer.written_files)} files to {run_dir}")

        return writer


def run_pipeline(config_path: Path | str) -> PipelineResult:
    """Convenience function to run the pipeline from a config file.

    Args:
        config_path: Path to configuration YAML file.

    Returns:
        PipelineResult with run details.

    Example:
        ```python
        result = run_pipeline("config.yaml")
        if result.success:
            print(f"Done! Outputs in {result.run_dir}")
        ```
    """
    from adtv_pipeline.config import load_config

    config = load_config(config_path)
    pipeline = ADTVPipeline(config)
    return pipeline.run(config_path=Path(config_path))


def run_qc_only(
    config: PipelineSettings,
    data: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Run only the QC stage (utility for standalone QC).

    Useful for running QC checks without the full pipeline.

    Args:
        config: Pipeline configuration.
        data: Input data. If None, fetches data using config.

    Returns:
        DataFrame with QC flags applied.
    """
    pipeline = ADTVPipeline(config)

    if data is None:
        pipeline._fetch_data()
    else:
        pipeline.data = data

    pipeline._run_qc()
    return pipeline.qc_data
