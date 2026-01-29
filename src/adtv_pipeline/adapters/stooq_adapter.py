"""Stooq adapter - demonstration stub for source onboarding.

This adapter is provided as a template to demonstrate the adapter pattern
and how to onboard new data sources. It shows the structure but does not
implement actual data fetching.

Status: STUB - Not production-ready

Stooq (https://stooq.com) is a free financial data provider that offers:
- Historical OHLCV data via CSV downloads
- Coverage of US, European, and other markets
- Free access with some rate limiting

To implement this adapter fully, you would need to:
1. Handle Stooq's ticker format (e.g., AAPL.US for US stocks)
2. Implement CSV download and parsing
3. Handle rate limiting and error cases
4. Map Stooq's date format to standard format
"""

import logging
from datetime import date

import pandas as pd

from .base import DataFetchError, DataSourceAdapter

logger = logging.getLogger(__name__)


class StooqAdapter(DataSourceAdapter):
    """Stub adapter for Stooq data - demonstrates adapter pattern.

    WARNING: This is a demonstration stub. It returns empty DataFrames
    with the correct schema. Use YFinanceAdapter for production.

    This class shows how to structure a new data source adapter:
    1. Inherit from DataSourceAdapter
    2. Set SOURCE_NAME class attribute
    3. Implement fetch_ohlcv() method
    4. Handle source-specific data transformations

    Example implementation (not active):
        ```python
        def _fetch_single_ticker(self, ticker: str, start: date, end: date):
            # Stooq uses format: AAPL.US for US stocks
            stooq_ticker = f"{ticker}.US"

            # Build URL for CSV download
            url = (
                f"https://stooq.com/q/d/l/"
                f"?s={stooq_ticker}"
                f"&d1={start:%Y%m%d}"
                f"&d2={end:%Y%m%d}"
            )

            # Download and parse CSV
            df = pd.read_csv(url)

            # Transform to standard schema
            df = df.rename(columns={
                "Date": "date",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            })
            df["ticker"] = ticker

            return df
        ```
    """

    SOURCE_NAME = "stooq"

    def __init__(self):
        """Initialize the Stooq adapter stub."""
        logger.warning(
            "StooqAdapter is a STUB implementation for demonstration purposes. "
            "Use YFinanceAdapter for production data fetching."
        )

    def fetch_ohlcv(
        self,
        tickers: list[str],
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Fetch OHLCV data from Stooq (STUB - returns empty DataFrame).

        This stub method demonstrates the expected interface but does not
        fetch real data. It returns an empty DataFrame with the correct schema.

        Args:
            tickers: List of ticker symbols.
            start_date: Start date (inclusive).
            end_date: End date (inclusive).

        Returns:
            Empty DataFrame with correct schema (for stub).

        Raises:
            DataFetchError: This stub raises an error to indicate it's not implemented.
        """
        logger.warning(
            f"StooqAdapter.fetch_ohlcv called for {len(tickers)} tickers - "
            f"returning empty DataFrame (stub implementation)"
        )

        # Return empty DataFrame with correct schema
        # This demonstrates the expected output format
        empty_df = pd.DataFrame(columns=[
            "date",
            "ticker",
            "open",
            "high",
            "low",
            "close",
            "volume",
        ])

        # Set correct dtypes
        empty_df = empty_df.astype({
            "date": "datetime64[ns]",
            "ticker": "str",
            "open": "float64",
            "high": "float64",
            "low": "float64",
            "close": "float64",
            "volume": "float64",
        })

        # For demonstration, we could also raise an error:
        # raise DataFetchError(
        #     "StooqAdapter is a stub. Use YFinanceAdapter for real data."
        # )

        return empty_df

    # =========================================================================
    # TEMPLATE METHODS FOR REAL IMPLEMENTATION
    # =========================================================================
    # Uncomment and implement these methods to create a working adapter:

    # def _fetch_single_ticker(
    #     self,
    #     ticker: str,
    #     start_date: date,
    #     end_date: date,
    # ) -> pd.DataFrame:
    #     """Fetch data for a single ticker from Stooq.
    #
    #     Stooq provides data via CSV download. The URL format is:
    #     https://stooq.com/q/d/l/?s={ticker}&d1={start}&d2={end}
    #
    #     Args:
    #         ticker: Ticker symbol (will be converted to Stooq format).
    #         start_date: Start date.
    #         end_date: End date.
    #
    #     Returns:
    #         DataFrame with OHLCV data for this ticker.
    #     """
    #     import time
    #     import requests
    #
    #     # Convert to Stooq format (US stocks need .US suffix)
    #     stooq_ticker = self._to_stooq_ticker(ticker)
    #
    #     url = (
    #         f"https://stooq.com/q/d/l/"
    #         f"?s={stooq_ticker}"
    #         f"&d1={start_date:%Y%m%d}"
    #         f"&d2={end_date:%Y%m%d}"
    #     )
    #
    #     # Respect rate limits
    #     time.sleep(0.5)
    #
    #     try:
    #         df = pd.read_csv(url)
    #     except Exception as e:
    #         raise DataFetchError(f"Failed to fetch {ticker}: {e}")
    #
    #     if df.empty:
    #         logger.warning(f"No data returned for {ticker}")
    #         return pd.DataFrame()
    #
    #     # Transform to standard schema
    #     df = df.rename(columns={
    #         "Date": "date",
    #         "Open": "open",
    #         "High": "high",
    #         "Low": "low",
    #         "Close": "close",
    #         "Volume": "volume",
    #     })
    #     df["ticker"] = ticker
    #     df["date"] = pd.to_datetime(df["date"])
    #
    #     return df

    # def _to_stooq_ticker(self, ticker: str) -> str:
    #     """Convert standard ticker to Stooq format.
    #
    #     Stooq uses different ticker formats:
    #     - US stocks: AAPL.US
    #     - UK stocks: BARC.UK
    #     - Indices: ^SPX
    #
    #     Args:
    #         ticker: Standard ticker symbol.
    #
    #     Returns:
    #         Stooq-formatted ticker.
    #     """
    #     # Simple US stock conversion
    #     # Extend this for other markets
    #     if not ticker.startswith("^"):
    #         return f"{ticker}.US"
    #     return ticker
