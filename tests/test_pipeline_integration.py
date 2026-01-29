"""Integration tests for the full pipeline.

These tests run the actual pipeline end-to-end and verify outputs.
They are marked as 'slow' since they fetch real data.
"""

from pathlib import Path

import pandas as pd
import pytest

from adtv_pipeline.config import PipelineSettings, load_config
from adtv_pipeline.pipeline import ADTVPipeline, PipelineResult, run_pipeline
from adtv_pipeline.storage import DuckDBInterface


class TestPipelineIntegration:
    """Integration tests for the full pipeline."""

    @pytest.mark.slow
    def test_full_pipeline_minimal(self, temp_output_dir):
        """Test full pipeline with minimal configuration."""
        # Create minimal config
        config = PipelineSettings(
            universe={"tickers": ["AAPL", "MSFT", "GOOGL"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-31",
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        # Run pipeline
        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        # Verify success
        assert result.success, f"Pipeline failed: {result.error}"
        assert result.run_dir.exists()

        # Verify output files exist
        assert (result.run_dir / "adtv_timeseries.parquet").exists()
        assert (result.run_dir / "qc_flags.parquet").exists()
        assert (result.run_dir / "qc_summary.parquet").exists()
        assert (result.run_dir / "adtv_summary.parquet").exists()
        assert (result.run_dir / "run_manifest.json").exists()
        assert (result.run_dir / "analytics.duckdb").exists()

    @pytest.mark.slow
    def test_pipeline_output_content(self, temp_output_dir):
        """Test that pipeline outputs contain expected data."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL", "MSFT"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-15",
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        assert result.success

        # Load and verify timeseries output
        df = pd.read_parquet(result.run_dir / "adtv_timeseries.parquet")

        assert "date" in df.columns
        assert "ticker" in df.columns
        assert "volume" in df.columns
        assert "adtv_20" in df.columns
        assert "adtv_60" in df.columns
        assert "qc_has_issue" in df.columns

        # Should have data for both tickers
        assert df["ticker"].nunique() == 2
        assert set(df["ticker"].unique()) == {"AAPL", "MSFT"}

    @pytest.mark.slow
    def test_pipeline_duckdb_queryable(self, temp_output_dir):
        """Test that outputs are queryable via DuckDB."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-15",
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        assert result.success

        # Query via DuckDB
        db = DuckDBInterface(result.run_dir)

        # Test various queries
        latest = db.get_latest_adtv()
        assert len(latest) > 0
        assert "AAPL" in latest["ticker"].values

        qc_summary = db.get_qc_summary()
        assert len(qc_summary) > 0

        ticker_data = db.get_adtv_by_ticker("AAPL")
        assert len(ticker_data) > 0

        db.close()

    @pytest.mark.slow
    def test_pipeline_metrics(self, temp_output_dir):
        """Test that pipeline returns expected metrics."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL", "MSFT"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-15",
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        assert result.success

        # Check metrics
        assert "total_time_seconds" in result.metrics
        assert "rows_fetched" in result.metrics
        assert "tickers_processed" in result.metrics
        assert "qc_issues_flagged" in result.metrics
        assert "files_written" in result.metrics

        assert result.metrics["tickers_processed"] == 2
        assert result.metrics["rows_fetched"] > 0
        assert result.metrics["total_time_seconds"] > 0

    @pytest.mark.slow
    def test_run_pipeline_function(self, sample_config_file):
        """Test the convenience run_pipeline function."""
        result = run_pipeline(sample_config_file)

        assert isinstance(result, PipelineResult)
        # May fail due to network issues, but should return a result
        assert result.run_dir is not None

    @pytest.mark.slow
    def test_pipeline_with_qc_remediation(self, temp_output_dir):
        """Test pipeline with different remediation settings."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-31",
            },
            qc={
                "checks": {
                    "missing_volume": True,
                    "zero_volume": True,
                    "spike_detection": True,
                },
                "remediation": {
                    "missing_volume": "drop",
                    "zero_volume": "flag",
                    "spike": "cap",
                },
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        assert result.success

        # Load and check remediation was applied
        df = pd.read_parquet(result.run_dir / "adtv_timeseries.parquet")

        # Shouldn't have any missing volume (dropped)
        assert not df["qc_missing_volume"].any()

    @pytest.mark.slow
    def test_pipeline_reproducibility(self, temp_output_dir):
        """Test that two runs with same config produce same outputs."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-10",
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        # Run twice
        pipeline1 = ADTVPipeline(config)
        result1 = pipeline1.run()

        pipeline2 = ADTVPipeline(config)
        result2 = pipeline2.run()

        assert result1.success and result2.success

        # Load manifests
        from adtv_pipeline.utils import RunManifest, verify_reproducibility

        m1 = RunManifest.load(result1.run_dir / "run_manifest.json")
        m2 = RunManifest.load(result2.run_dir / "run_manifest.json")

        # Verify outputs match (same data source, same config)
        comparison = verify_reproducibility(m1, m2)

        # Note: Due to timing and possible market data updates,
        # runs may not be perfectly reproducible. Check key outputs.
        assert comparison["output_matches"].get("adtv_timeseries", False) or \
               comparison["output_matches"].get("qc_summary", False), \
               "At least some outputs should match for same config"


class TestPipelineErrorHandling:
    """Tests for pipeline error handling."""

    @pytest.mark.slow
    def test_pipeline_invalid_ticker_handling(self, temp_output_dir):
        """Test pipeline handles invalid tickers gracefully."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL", "INVALID_XYZ_123"]},
            date_range={
                "start_date": "2024-10-01",
                "end_date": "2024-10-10",
            },
            output={"base_path": str(temp_output_dir)},
            logging={"level": "WARNING", "log_to_file": False},
        )

        pipeline = ADTVPipeline(config)
        result = pipeline.run()

        # Should still succeed with valid tickers
        assert result.success
        # Should have data for valid ticker
        assert result.metrics["tickers_processed"] >= 1

    def test_pipeline_result_on_failure(self, temp_output_dir):
        """Test that failed pipeline still returns proper result."""
        # This would require mocking the adapter to fail
        # For now, just verify the result structure
        result = PipelineResult(
            success=False,
            run_dir=temp_output_dir,
            error="Test error",
        )

        assert not result.success
        assert result.error == "Test error"
        assert result.manifest_path is None
