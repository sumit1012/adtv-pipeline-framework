"""Tests for data source adapters."""

from datetime import date

import pandas as pd
import pytest

from adtv_pipeline.adapters import (
    ADAPTER_REGISTRY,
    DataFetchError,
    DataSourceAdapter,
    StooqAdapter,
    YFinanceAdapter,
    get_adapter,
    list_adapters,
    register_adapter,
)


class TestAdapterRegistry:
    """Tests for adapter registry functions."""

    def test_list_adapters(self):
        """Test listing available adapters."""
        adapters = list_adapters()

        assert "yfinance" in adapters
        assert "stooq" in adapters

    def test_get_adapter_yfinance(self):
        """Test getting yfinance adapter."""
        adapter = get_adapter("yfinance")

        assert isinstance(adapter, YFinanceAdapter)
        assert adapter.SOURCE_NAME == "yfinance"

    def test_get_adapter_stooq(self):
        """Test getting stooq adapter."""
        adapter = get_adapter("stooq")

        assert isinstance(adapter, StooqAdapter)
        assert adapter.SOURCE_NAME == "stooq"

    def test_get_adapter_case_insensitive(self):
        """Test that adapter names are case-insensitive."""
        adapter1 = get_adapter("YFINANCE")
        adapter2 = get_adapter("YFinance")
        adapter3 = get_adapter("yfinance")

        assert all(isinstance(a, YFinanceAdapter) for a in [adapter1, adapter2, adapter3])

    def test_get_adapter_unknown_raises(self):
        """Test that unknown adapter name raises ValueError."""
        with pytest.raises(ValueError, match="Unknown data source"):
            get_adapter("unknown_adapter")

    def test_register_custom_adapter(self):
        """Test registering a custom adapter."""

        class CustomAdapter(DataSourceAdapter):
            SOURCE_NAME = "custom"

            def fetch_ohlcv(self, tickers, start_date, end_date):
                return pd.DataFrame()

        register_adapter("custom_test", CustomAdapter)

        assert "custom_test" in ADAPTER_REGISTRY
        adapter = get_adapter("custom_test")
        assert isinstance(adapter, CustomAdapter)

        # Clean up
        del ADAPTER_REGISTRY["custom_test"]

    def test_register_invalid_adapter_raises(self):
        """Test that registering non-adapter class raises TypeError."""

        class NotAnAdapter:
            pass

        with pytest.raises(TypeError, match="must inherit from DataSourceAdapter"):
            register_adapter("invalid", NotAnAdapter)


class TestDataSourceAdapter:
    """Tests for base DataSourceAdapter interface."""

    def test_validate_output_valid(self):
        """Test output validation with valid DataFrame."""
        adapter = YFinanceAdapter()

        valid_df = pd.DataFrame({
            "date": [date.today()],
            "ticker": ["AAPL"],
            "open": [150.0],
            "high": [151.0],
            "low": [149.0],
            "close": [150.5],
            "volume": [1000000],
        })

        assert adapter.validate_output(valid_df)

    def test_validate_output_missing_column(self):
        """Test output validation with missing column."""
        adapter = YFinanceAdapter()

        invalid_df = pd.DataFrame({
            "date": [date.today()],
            "ticker": ["AAPL"],
            "open": [150.0],
            # Missing other columns
        })

        assert not adapter.validate_output(invalid_df)

    def test_get_source_info(self):
        """Test getting source info."""
        adapter = YFinanceAdapter()
        info = adapter.get_source_info()

        assert info["name"] == "yfinance"
        assert "class" in info


class TestYFinanceAdapter:
    """Tests for YFinance adapter."""

    @pytest.mark.slow
    def test_fetch_real_data(self):
        """Test fetching real data from Yahoo Finance."""
        adapter = YFinanceAdapter()

        df = adapter.fetch_ohlcv(
            tickers=["AAPL"],
            start_date=date(2024, 1, 2),
            end_date=date(2024, 1, 10),
        )

        assert len(df) > 0
        assert "date" in df.columns
        assert "ticker" in df.columns
        assert "volume" in df.columns
        assert df["ticker"].iloc[0] == "AAPL"

    @pytest.mark.slow
    def test_fetch_multiple_tickers(self):
        """Test fetching multiple tickers."""
        adapter = YFinanceAdapter()

        df = adapter.fetch_ohlcv(
            tickers=["AAPL", "MSFT"],
            start_date=date(2024, 1, 2),
            end_date=date(2024, 1, 10),
        )

        assert len(df) > 0
        assert df["ticker"].nunique() == 2
        assert set(df["ticker"].unique()) == {"AAPL", "MSFT"}

    @pytest.mark.slow
    def test_fetch_invalid_ticker_partial_success(self):
        """Test that invalid ticker doesn't fail entire request."""
        adapter = YFinanceAdapter()

        # Mix of valid and invalid tickers
        df = adapter.fetch_ohlcv(
            tickers=["AAPL", "INVALID_TICKER_XYZ123"],
            start_date=date(2024, 1, 2),
            end_date=date(2024, 1, 10),
        )

        # Should get data for valid ticker
        assert len(df) > 0
        assert "AAPL" in df["ticker"].values

    def test_output_schema(self):
        """Test that adapter knows required output schema."""
        adapter = YFinanceAdapter()

        # Check required columns are documented
        from adtv_pipeline.adapters.base import OUTPUT_COLUMNS

        assert "date" in OUTPUT_COLUMNS
        assert "ticker" in OUTPUT_COLUMNS
        assert "volume" in OUTPUT_COLUMNS


class TestStooqAdapter:
    """Tests for Stooq stub adapter."""

    def test_stub_returns_empty(self):
        """Test that stub returns empty DataFrame."""
        adapter = StooqAdapter()

        df = adapter.fetch_ohlcv(
            tickers=["AAPL"],
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )

        assert len(df) == 0
        # Should still have correct schema
        assert "date" in df.columns
        assert "ticker" in df.columns
        assert "volume" in df.columns

    def test_stub_has_warning(self, caplog):
        """Test that stub logs a warning."""
        import logging

        with caplog.at_level(logging.WARNING):
            adapter = StooqAdapter()

        assert "stub" in caplog.text.lower() or "STUB" in caplog.text

    def test_source_name(self):
        """Test source name is set correctly."""
        adapter = StooqAdapter()
        assert adapter.SOURCE_NAME == "stooq"
