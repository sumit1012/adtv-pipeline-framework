"""Yahoo Finance adapter using yfinance library.

This adapter fetches OHLCV data from Yahoo Finance using the yfinance library.
It is the primary production adapter for the pipeline.

Note:
    - yfinance is subject to Yahoo Finance's terms of service
    - Rate limiting may apply for large requests
    - Data availability varies by ticker and date range
"""

import logging
from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from .base import DataFetchError, DataSourceAdapter

logger = logging.getLogger(__name__)


class YFinanceAdapter(DataSourceAdapter):
    """Adapter for Yahoo Finance data via yfinance library.

    This is the primary production adapter. It uses the yfinance library
    to fetch OHLCV data from Yahoo Finance.

    Features:
        - Batch downloading of multiple tickers
        - Automatic handling of splits and dividends (optional)
        - Support for most US and international exchanges

    Example:
        ```python
        adapter = YFinanceAdapter()
        df = adapter.fetch_ohlcv(
            tickers=["AAPL", "MSFT", "GOOGL"],
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
        )
        ```
    """

    SOURCE_NAME = "yfinance"

    def __init__(self, auto_adjust: bool = False):
        """Initialize the adapter.

        Args:
            auto_adjust: If True, use adjusted OHLC values. Default False
                        to preserve raw market data.
        """
        self.auto_adjust = auto_adjust

    def fetch_ohlcv(
        self,
        tickers: list[str],
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Fetch OHLCV data from Yahoo Finance.

        Args:
            tickers: List of ticker symbols.
            start_date: Start date (inclusive).
            end_date: End date (inclusive).

        Returns:
            DataFrame with OHLCV data.

        Raises:
            DataFetchError: If download fails or no data is returned.

        Note:
            yfinance's end_date is exclusive, so we add 1 day internally.
        """
        logger.info(
            f"Fetching {len(tickers)} tickers from yfinance: "
            f"{start_date} to {end_date}"
        )

        # yfinance end date is exclusive, so add 1 day
        end_date_adj = end_date + timedelta(days=1)

        try:
            # Download all tickers at once (more efficient than one-by-one)
            data = yf.download(
                tickers=tickers,
                start=start_date.isoformat(),
                end=end_date_adj.isoformat(),
                group_by="ticker",
                auto_adjust=self.auto_adjust,
                progress=False,
                threads=True,
            )
        except Exception as e:
            raise DataFetchError(f"yfinance download failed: {e}") from e

        if data.empty:
            raise DataFetchError(
                f"No data returned from yfinance for tickers: {tickers}"
            )

        # Reshape from wide to long format
        result = self._reshape_to_long_format(data, tickers)

        if result.empty:
            raise DataFetchError("No valid ticker data extracted from response")

        # Validate output
        if not self.validate_output(result):
            raise DataFetchError("Output validation failed - missing required columns")

        logger.info(
            f"Fetched {len(result)} rows for {result['ticker'].nunique()} tickers"
        )

        return result

    def _reshape_to_long_format(
        self,
        data: pd.DataFrame,
        tickers: list[str],
    ) -> pd.DataFrame:
        """Reshape yfinance multi-ticker data to long format.

        yfinance returns data in different formats depending on the number
        of tickers requested. This method handles both cases.

        Args:
            data: Raw yfinance DataFrame.
            tickers: List of requested tickers.

        Returns:
            Long-format DataFrame with standard column names.
        """
        records = []

        # Single ticker case: columns are just OHLCV names
        if len(tickers) == 1:
            ticker = tickers[0]
            df_ticker = data.reset_index()
            df_ticker["ticker"] = ticker
            df_ticker.columns = [
                self._normalize_column_name(c) for c in df_ticker.columns
            ]
            records.append(df_ticker)
        else:
            # Multi-ticker case: columns are (ticker, field) tuples
            for ticker in tickers:
                try:
                    # Check if ticker exists in the data
                    if ticker not in data.columns.get_level_values(0):
                        logger.warning(f"Ticker {ticker} not found in yfinance response")
                        continue

                    df_ticker = data[ticker].reset_index()
                    df_ticker["ticker"] = ticker
                    df_ticker.columns = [
                        self._normalize_column_name(c) for c in df_ticker.columns
                    ]
                    records.append(df_ticker)
                except Exception as e:
                    logger.warning(f"Error processing ticker {ticker}: {e}")
                    continue

        if not records:
            return pd.DataFrame()

        # Combine all tickers
        result = pd.concat(records, ignore_index=True)

        # Ensure date column is datetime
        if "date" in result.columns:
            result["date"] = pd.to_datetime(result["date"])

        # Select and order columns
        output_cols = ["date", "ticker", "open", "high", "low", "close", "volume"]
        if "adj_close" in result.columns:
            output_cols.append("adj_close")

        # Only keep columns that exist
        output_cols = [c for c in output_cols if c in result.columns]
        result = result[output_cols]

        # Sort by ticker and date
        result = result.sort_values(["ticker", "date"]).reset_index(drop=True)

        return result

    def _normalize_column_name(self, col_name: str) -> str:
        """Normalize column names to lowercase with underscores.

        Args:
            col_name: Original column name.

        Returns:
            Normalized column name.
        """
        if isinstance(col_name, tuple):
            col_name = col_name[0]  # Handle MultiIndex columns

        return str(col_name).lower().replace(" ", "_")
