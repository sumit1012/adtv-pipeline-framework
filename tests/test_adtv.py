"""Tests for ADTV computation."""

import numpy as np
import pandas as pd
import pytest

from adtv_pipeline.compute import (
    compute_adtv,
    compute_adtv_lagged,
    compute_adtv_summary,
    get_adtv_for_date,
)


class TestADTVComputation:
    """Tests for ADTV calculation."""

    def test_compute_adtv_creates_columns(self, sample_ohlcv_data):
        """Test that ADTV columns are created."""
        result = compute_adtv(sample_ohlcv_data, windows=[20, 60])

        assert "adtv_20" in result.columns
        assert "adtv_60" in result.columns

    def test_adtv_equals_rolling_mean(self, sample_ohlcv_data):
        """Test that ADTV equals rolling mean of volume."""
        result = compute_adtv(
            sample_ohlcv_data,
            windows=[20],
            min_periods=1,
        )

        # Check for one ticker manually
        ticker_data = result[result["ticker"] == "AAPL"].sort_values("date")

        # Calculate expected rolling mean
        expected = ticker_data["volume"].rolling(20, min_periods=1).mean()

        np.testing.assert_array_almost_equal(
            ticker_data["adtv_20"].values,
            expected.values,
        )

    def test_min_periods_creates_nan(self, sample_ohlcv_data):
        """Test that min_periods creates NaN for insufficient data."""
        result = compute_adtv(
            sample_ohlcv_data,
            windows=[20],
            min_periods=20,
        )

        ticker_data = result[result["ticker"] == "AAPL"].sort_values("date")

        # First 19 rows should be NaN
        assert ticker_data["adtv_20"].iloc[:19].isna().all()
        # Row 20 onwards should have values
        assert ticker_data["adtv_20"].iloc[19:].notna().any()

    def test_adtv_per_ticker(self, sample_ohlcv_data):
        """Test that ADTV is calculated separately per ticker."""
        result = compute_adtv(sample_ohlcv_data, windows=[20], min_periods=5)

        # Get ADTV for different tickers at same date
        date_data = result[result["date"] == result["date"].iloc[50]]

        # Values should differ (unless by chance)
        adtv_values = date_data.groupby("ticker")["adtv_20"].first()
        assert len(adtv_values.unique()) > 1  # Different tickers have different ADTV

    def test_multiple_windows(self, sample_ohlcv_data):
        """Test computing multiple windows simultaneously."""
        result = compute_adtv(
            sample_ohlcv_data,
            windows=[5, 10, 20, 60],
            min_periods=3,
        )

        assert "adtv_5" in result.columns
        assert "adtv_10" in result.columns
        assert "adtv_20" in result.columns
        assert "adtv_60" in result.columns

    def test_default_windows(self, sample_ohlcv_data):
        """Test default windows (20, 60) are used."""
        result = compute_adtv(sample_ohlcv_data)

        assert "adtv_20" in result.columns
        assert "adtv_60" in result.columns


class TestADTVLagged:
    """Tests for lagged ADTV computation."""

    def test_lagged_adtv_creates_columns(self, sample_ohlcv_data):
        """Test lagged ADTV creates properly named columns."""
        result = compute_adtv_lagged(
            sample_ohlcv_data,
            windows=[20],
            lag=1,
        )

        assert "adtv_20_lag1" in result.columns

    def test_lag_shifts_values(self, sample_ohlcv_data):
        """Test that lag actually shifts values."""
        # Compute both regular and lagged
        regular = compute_adtv(sample_ohlcv_data, windows=[20], min_periods=1)
        lagged = compute_adtv_lagged(
            sample_ohlcv_data,
            windows=[20],
            lag=1,
            min_periods=1,
        )

        # Merge and compare
        ticker_regular = regular[regular["ticker"] == "AAPL"].sort_values("date")
        ticker_lagged = lagged[lagged["ticker"] == "AAPL"].sort_values("date")

        # Lagged value at row N should equal regular value at row N-1
        np.testing.assert_array_almost_equal(
            ticker_lagged["adtv_20_lag1"].iloc[2:].values,
            ticker_regular["adtv_20"].iloc[1:-1].values,
        )


class TestADTVSummary:
    """Tests for ADTV summary generation."""

    def test_summary_has_all_tickers(self, sample_ohlcv_data):
        """Test summary includes all tickers."""
        adtv_data = compute_adtv(sample_ohlcv_data)
        summary = compute_adtv_summary(adtv_data)

        assert len(summary) == sample_ohlcv_data["ticker"].nunique()

    def test_summary_has_latest_values(self, sample_ohlcv_data):
        """Test summary contains latest ADTV values."""
        adtv_data = compute_adtv(sample_ohlcv_data, windows=[20])
        summary = compute_adtv_summary(adtv_data, windows=[20])

        assert "adtv_20" in summary.columns
        assert "as_of_date" in summary.columns

        # Check that latest values match
        for _, row in summary.iterrows():
            ticker = row["ticker"]
            ticker_data = adtv_data[adtv_data["ticker"] == ticker]
            latest = ticker_data.sort_values("date").iloc[-1]

            assert row["as_of_date"] == latest["date"]

    def test_summary_statistics(self, sample_ohlcv_data):
        """Test summary includes statistics."""
        adtv_data = compute_adtv(sample_ohlcv_data, windows=[20])
        summary = compute_adtv_summary(adtv_data, windows=[20])

        # Should have mean, std, min, max
        assert "adtv_20_mean" in summary.columns
        assert "adtv_20_std" in summary.columns
        assert "adtv_20_min" in summary.columns
        assert "adtv_20_max" in summary.columns


class TestGetADTVForDate:
    """Tests for point-in-time ADTV lookup."""

    def test_get_adtv_for_specific_date(self, sample_ohlcv_data):
        """Test getting ADTV for a specific date."""
        adtv_data = compute_adtv(sample_ohlcv_data, windows=[20])

        # Get a date that exists in data
        target_date = adtv_data["date"].iloc[50]

        result = get_adtv_for_date(adtv_data, target_date, window=20)

        assert len(result) == adtv_data["ticker"].nunique()
        assert all(result["date"] == target_date)

    def test_get_adtv_missing_date(self, sample_ohlcv_data):
        """Test getting ADTV for a date not in data."""
        adtv_data = compute_adtv(sample_ohlcv_data, windows=[20])

        result = get_adtv_for_date(adtv_data, "1999-01-01", window=20)

        assert result.empty

    def test_get_adtv_missing_window(self, sample_ohlcv_data):
        """Test error when window column doesn't exist."""
        adtv_data = compute_adtv(sample_ohlcv_data, windows=[20])

        with pytest.raises(ValueError, match="Column adtv_999 not found"):
            get_adtv_for_date(adtv_data, "2024-01-15", window=999)


class TestEdgeCases:
    """Tests for edge cases."""

    def test_empty_dataframe(self):
        """Test handling of empty DataFrame."""
        empty_df = pd.DataFrame(columns=["date", "ticker", "volume"])

        result = compute_adtv(empty_df, windows=[20])

        assert len(result) == 0
        assert "adtv_20" in result.columns

    def test_single_ticker(self):
        """Test with single ticker."""
        single_ticker = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=50),
            "ticker": ["AAPL"] * 50,
            "volume": np.random.randint(1000000, 2000000, 50).astype(float),
        })

        result = compute_adtv(single_ticker, windows=[20], min_periods=10)

        assert "adtv_20" in result.columns
        assert result["adtv_20"].iloc[19:].notna().all()

    def test_handles_nan_volume(self):
        """Test that NaN volumes are handled gracefully."""
        data_with_nan = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=50),
            "ticker": ["AAPL"] * 50,
            "volume": [np.nan if i % 10 == 0 else 1000000.0 for i in range(50)],
        })

        result = compute_adtv(data_with_nan, windows=[20], min_periods=5)

        # Should still compute (NaN propagates but doesn't error)
        assert "adtv_20" in result.columns
