"""Tests for visualization module."""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


# Skip all tests if matplotlib not available
pytest.importorskip("matplotlib")


@pytest.fixture
def sample_adtv_data():
    """Create sample ADTV data for testing."""
    dates = pd.date_range(start="2024-01-01", end="2024-03-31", freq="B")
    tickers = ["AAPL", "MSFT", "GOOGL"]

    data = []
    for ticker in tickers:
        np.random.seed(hash(ticker) % 2**32)
        volumes = np.random.uniform(1e6, 5e7, len(dates))

        for i, date in enumerate(dates):
            # Add some QC flags
            qc_missing = np.random.random() < 0.02  # 2% missing
            qc_zero = np.random.random() < 0.01    # 1% zero
            qc_spike = volumes[i] > np.mean(volumes) + 2 * np.std(volumes)

            data.append({
                "date": date,
                "ticker": ticker,
                "volume": volumes[i] if not qc_missing else np.nan,
                "adtv_20": np.mean(volumes[max(0, i-20):i+1]),
                "adtv_60": np.mean(volumes[max(0, i-60):i+1]),
                "qc_missing_volume": qc_missing,
                "qc_zero_volume": qc_zero,
                "qc_spike": qc_spike,
                "qc_has_issue": qc_missing or qc_zero or qc_spike,
            })

    return pd.DataFrame(data)


@pytest.fixture
def temp_dir():
    """Create temporary directory for test outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


class TestADTVVisualizer:
    """Tests for ADTVVisualizer class."""

    def test_init(self, sample_adtv_data):
        """Test visualizer initialization."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        assert viz.data is not None
        assert len(viz.data) > 0

    def test_get_tickers(self, sample_adtv_data):
        """Test getting available tickers."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        tickers = viz.get_tickers()

        assert tickers == ["AAPL", "GOOGL", "MSFT"]

    def test_plot_ticker(self, sample_adtv_data, temp_dir):
        """Test single ticker plot."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "ticker_aapl.png"

        viz.plot_ticker("AAPL", output_path=output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_plot_ticker_invalid(self, sample_adtv_data, temp_dir):
        """Test error handling for invalid ticker."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)

        with pytest.raises(ValueError, match="No data found"):
            viz.plot_ticker("INVALID", output_path=temp_dir / "invalid.png")

    def test_plot_qc_summary(self, sample_adtv_data, temp_dir):
        """Test QC summary plot."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "qc_summary.png"

        viz.plot_qc_summary(output_path=output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_plot_volume_distribution(self, sample_adtv_data, temp_dir):
        """Test volume distribution plot."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "volume_dist.png"

        viz.plot_volume_distribution(output_path=output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_plot_volume_distribution_single_ticker(self, sample_adtv_data, temp_dir):
        """Test volume distribution for a single ticker."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "volume_dist_aapl.png"

        viz.plot_volume_distribution(ticker="AAPL", output_path=output_path)

        assert output_path.exists()

    def test_plot_adtv_comparison(self, sample_adtv_data, temp_dir):
        """Test ADTV comparison plot."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "adtv_comparison.png"

        viz.plot_adtv_comparison(output_path=output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_plot_adtv_comparison_selected_tickers(self, sample_adtv_data, temp_dir):
        """Test ADTV comparison with selected tickers."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "adtv_comparison_selected.png"

        viz.plot_adtv_comparison(
            tickers=["AAPL", "MSFT"],
            window=60,
            output_path=output_path
        )

        assert output_path.exists()

    def test_create_dashboard(self, sample_adtv_data, temp_dir):
        """Test dashboard creation."""
        from adtv_pipeline.visualization import ADTVVisualizer

        viz = ADTVVisualizer(sample_adtv_data)
        output_path = temp_dir / "dashboard.png"

        viz.create_dashboard(output_path=output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_from_parquet(self, sample_adtv_data, temp_dir):
        """Test creating visualizer from parquet file."""
        from adtv_pipeline.visualization import ADTVVisualizer

        # Save sample data to parquet
        parquet_path = temp_dir / "adtv_timeseries.parquet"
        sample_adtv_data.to_parquet(parquet_path)

        # Load from parquet
        viz = ADTVVisualizer.from_parquet(parquet_path)

        assert len(viz.data) == len(sample_adtv_data)

    def test_from_run_dir(self, sample_adtv_data, temp_dir):
        """Test creating visualizer from run directory."""
        from adtv_pipeline.visualization import ADTVVisualizer

        # Save sample data to parquet in run dir structure
        parquet_path = temp_dir / "adtv_timeseries.parquet"
        sample_adtv_data.to_parquet(parquet_path)

        # Load from run dir
        viz = ADTVVisualizer.from_run_dir(temp_dir)

        assert len(viz.data) == len(sample_adtv_data)

    def test_from_run_dir_not_found(self, temp_dir):
        """Test error when parquet file not found."""
        from adtv_pipeline.visualization import ADTVVisualizer

        with pytest.raises(FileNotFoundError):
            ADTVVisualizer.from_run_dir(temp_dir)


class TestConvenienceFunctions:
    """Tests for convenience plotting functions."""

    def test_plot_adtv_timeseries(self, sample_adtv_data, temp_dir):
        """Test convenience function for timeseries plot."""
        from adtv_pipeline.visualization import plot_adtv_timeseries

        output_path = temp_dir / "timeseries.png"
        plot_adtv_timeseries(sample_adtv_data, "AAPL", output_path=output_path)

        assert output_path.exists()

    def test_plot_qc_summary_func(self, sample_adtv_data, temp_dir):
        """Test convenience function for QC summary."""
        from adtv_pipeline.visualization import plot_qc_summary

        output_path = temp_dir / "qc.png"
        plot_qc_summary(sample_adtv_data, output_path=output_path)

        assert output_path.exists()

    def test_plot_volume_distribution_func(self, sample_adtv_data, temp_dir):
        """Test convenience function for volume distribution."""
        from adtv_pipeline.visualization import plot_volume_distribution

        output_path = temp_dir / "vol_dist.png"
        plot_volume_distribution(sample_adtv_data, output_path=output_path)

        assert output_path.exists()

    def test_plot_adtv_comparison_func(self, sample_adtv_data, temp_dir):
        """Test convenience function for ADTV comparison."""
        from adtv_pipeline.visualization import plot_adtv_comparison

        output_path = temp_dir / "comparison.png"
        plot_adtv_comparison(sample_adtv_data, output_path=output_path)

        assert output_path.exists()

    def test_create_dashboard_func(self, sample_adtv_data, temp_dir):
        """Test convenience function for dashboard."""
        from adtv_pipeline.visualization import create_dashboard

        output_path = temp_dir / "dashboard.png"
        create_dashboard(sample_adtv_data, output_path=output_path)

        assert output_path.exists()


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_empty_dataframe(self, temp_dir):
        """Test handling of empty DataFrame."""
        from adtv_pipeline.visualization import ADTVVisualizer

        empty_df = pd.DataFrame(columns=["date", "ticker", "volume", "adtv_20", "adtv_60"])
        viz = ADTVVisualizer(empty_df)

        assert len(viz.get_tickers()) == 0

    def test_missing_qc_columns(self, temp_dir):
        """Test handling when QC columns are missing."""
        from adtv_pipeline.visualization import ADTVVisualizer

        # Data without QC columns
        df = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=10),
            "ticker": ["AAPL"] * 10,
            "volume": np.random.uniform(1e6, 5e7, 10),
            "adtv_20": np.random.uniform(1e6, 5e7, 10),
            "adtv_60": np.random.uniform(1e6, 5e7, 10),
        })

        viz = ADTVVisualizer(df)
        output_path = temp_dir / "no_qc.png"

        # Should not raise, just skip QC panel
        viz.plot_ticker("AAPL", output_path=output_path, show_qc=True)

        assert output_path.exists()

    def test_single_ticker_data(self, temp_dir):
        """Test with single ticker."""
        from adtv_pipeline.visualization import ADTVVisualizer

        df = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=30),
            "ticker": ["AAPL"] * 30,
            "volume": np.random.uniform(1e6, 5e7, 30),
            "adtv_20": np.random.uniform(1e6, 5e7, 30),
            "adtv_60": np.random.uniform(1e6, 5e7, 30),
            "qc_has_issue": [False] * 30,
        })

        viz = ADTVVisualizer(df)

        # Should work with single ticker
        viz.create_dashboard(output_path=temp_dir / "single_ticker_dashboard.png")
        viz.plot_adtv_comparison(output_path=temp_dir / "single_comparison.png")

        assert (temp_dir / "single_ticker_dashboard.png").exists()
        assert (temp_dir / "single_comparison.png").exists()

    def test_missing_adtv_column(self, temp_dir):
        """Test error when ADTV column missing for comparison."""
        from adtv_pipeline.visualization import ADTVVisualizer

        df = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=10),
            "ticker": ["AAPL"] * 10,
            "volume": np.random.uniform(1e6, 5e7, 10),
        })

        viz = ADTVVisualizer(df)

        with pytest.raises(ValueError, match="Column adtv_20 not found"):
            viz.plot_adtv_comparison(window=20, output_path=temp_dir / "err.png")
