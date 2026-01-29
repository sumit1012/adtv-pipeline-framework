"""Base adapter interface for data sources.

This module defines the abstract base class that all data source adapters
must implement. The adapter pattern allows easy onboarding of new data sources.

To add a new data source:
1. Create a new file: adapters/your_source_adapter.py
2. Inherit from DataSourceAdapter
3. Implement fetch_ohlcv() method
4. Register in adapters/__init__.py

See docs/adding_new_source.md for a detailed guide.
"""

from abc import ABC, abstractmethod
from datetime import date
from typing import ClassVar

import pandas as pd


class DataFetchError(Exception):
    """Raised when data fetching fails.

    This exception should be raised by adapters when they cannot retrieve
    the requested data, whether due to network errors, invalid tickers,
    or source-specific issues.
    """

    pass


class DataSourceAdapter(ABC):
    """Abstract base class for market data source adapters.

    All data source adapters must inherit from this class and implement
    the fetch_ohlcv() method. This ensures a consistent interface across
    different data providers.

    Attributes:
        SOURCE_NAME: Unique identifier for this data source.

    Example:
        ```python
        class MySourceAdapter(DataSourceAdapter):
            SOURCE_NAME = "mysource"

            def fetch_ohlcv(self, tickers, start_date, end_date):
                # Implementation here
                pass
        ```
    """

    SOURCE_NAME: ClassVar[str] = "base"

    @abstractmethod
    def fetch_ohlcv(
        self,
        tickers: list[str],
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Fetch OHLCV data for given tickers and date range.

        This is the main method that adapters must implement. It should
        retrieve historical price and volume data from the data source.

        Args:
            tickers: List of ticker symbols (uppercase).
            start_date: Start date (inclusive).
            end_date: End date (inclusive).

        Returns:
            DataFrame with the following columns (in order):
                - date: datetime64[ns] - Trading date
                - ticker: str - Ticker symbol
                - open: float - Opening price
                - high: float - High price
                - low: float - Low price
                - close: float - Closing price
                - volume: int64 or float64 - Trading volume
                - adj_close: float (optional) - Adjusted close price

            The DataFrame should be sorted by [ticker, date].

        Raises:
            DataFetchError: If data cannot be retrieved.

        Example:
            ```python
            adapter = MySourceAdapter()
            df = adapter.fetch_ohlcv(
                tickers=["AAPL", "MSFT"],
                start_date=date(2024, 1, 1),
                end_date=date(2024, 12, 31),
            )
            ```
        """
        pass

    def validate_output(self, df: pd.DataFrame) -> bool:
        """Validate that output DataFrame has required columns.

        Args:
            df: DataFrame to validate.

        Returns:
            True if all required columns are present, False otherwise.
        """
        required_cols = {"date", "ticker", "open", "high", "low", "close", "volume"}
        return required_cols.issubset(set(df.columns))

    def get_source_info(self) -> dict:
        """Get information about this data source.

        Returns:
            Dictionary with source metadata.
        """
        return {
            "name": self.SOURCE_NAME,
            "class": self.__class__.__name__,
        }


# Standard output schema for reference
OUTPUT_COLUMNS = [
    "date",
    "ticker",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "adj_close",  # Optional
]
