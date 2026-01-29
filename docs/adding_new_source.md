# Adding a New Data Source in Under 30 Minutes

This guide walks you through adding a new market data source to the ADTV Pipeline. The adapter pattern makes this straightforward - you just need to implement one method.

## Overview

The pipeline uses an **adapter pattern** to abstract data sources. Each adapter:
1. Inherits from `DataSourceAdapter` base class
2. Implements the `fetch_ohlcv()` method
3. Returns data in a standardized format

## Step-by-Step Guide

### Step 1: Create the Adapter File (5 minutes)

Create a new file in `src/adtv_pipeline/adapters/`:

```bash
touch src/adtv_pipeline/adapters/my_source_adapter.py
```

### Step 2: Implement the Adapter Class (15 minutes)

Use this template:

```python
"""My Custom Data Source adapter.

This adapter fetches OHLCV data from [Your Source Name].
"""

import logging
from datetime import date

import pandas as pd

from .base import DataFetchError, DataSourceAdapter

logger = logging.getLogger(__name__)


class MySourceAdapter(DataSourceAdapter):
    """Adapter for [Your Source Name] market data.

    Attributes:
        SOURCE_NAME: Unique identifier for this adapter.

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

    SOURCE_NAME = "mysource"  # Used in config: data_source.primary

    def __init__(self, api_key: str | None = None):
        """Initialize the adapter.

        Args:
            api_key: Optional API key if your source requires authentication.
        """
        self.api_key = api_key
        # Initialize any connections, sessions, etc.

    def fetch_ohlcv(
        self,
        tickers: list[str],
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Fetch OHLCV data from your source.

        Args:
            tickers: List of ticker symbols (uppercase).
            start_date: Start date (inclusive).
            end_date: End date (inclusive).

        Returns:
            DataFrame with columns:
                - date: datetime64[ns]
                - ticker: str
                - open: float
                - high: float
                - low: float
                - close: float
                - volume: float or int

        Raises:
            DataFetchError: If data cannot be retrieved.
        """
        logger.info(f"Fetching {len(tickers)} tickers from {self.SOURCE_NAME}")

        all_data = []

        for ticker in tickers:
            try:
                # TODO: Replace with your actual data fetching logic
                df = self._fetch_single_ticker(ticker, start_date, end_date)
                all_data.append(df)
            except Exception as e:
                logger.warning(f"Failed to fetch {ticker}: {e}")
                continue

        if not all_data:
            raise DataFetchError(f"No data retrieved from {self.SOURCE_NAME}")

        result = pd.concat(all_data, ignore_index=True)

        # Validate output
        if not self.validate_output(result):
            raise DataFetchError("Output validation failed")

        logger.info(f"Fetched {len(result)} rows for {result['ticker'].nunique()} tickers")

        return result

    def _fetch_single_ticker(
        self,
        ticker: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Fetch data for a single ticker.

        TODO: Implement your source-specific logic here.

        Example for a REST API:
            url = f"https://api.mysource.com/ohlcv/{ticker}"
            params = {"start": start_date, "end": end_date}
            response = requests.get(url, params=params, headers={"X-API-Key": self.api_key})
            data = response.json()
            return pd.DataFrame(data)
        """
        raise NotImplementedError("Implement _fetch_single_ticker")
```

### Step 3: Register the Adapter (2 minutes)

Edit `src/adtv_pipeline/adapters/__init__.py`:

```python
# Add import
from .my_source_adapter import MySourceAdapter

# Add to registry
ADAPTER_REGISTRY: dict[str, type[DataSourceAdapter]] = {
    "yfinance": YFinanceAdapter,
    "stooq": StooqAdapter,
    "mysource": MySourceAdapter,  # Add this line
}

# Add to __all__
__all__ = [
    # ... existing exports ...
    "MySourceAdapter",
]
```

### Step 4: Update Config Schema (Optional, 3 minutes)

If you want config validation to recognize your source, update `src/adtv_pipeline/config/schema.py`:

```python
class DataSourceConfig(BaseModel):
    primary: Literal["yfinance", "stooq", "mysource"] = Field(...)  # Add "mysource"
```

### Step 5: Test Your Adapter (5 minutes)

Create a quick test:

```python
# tests/test_my_source_adapter.py
from datetime import date
import pytest
from adtv_pipeline.adapters import get_adapter

def test_my_source_adapter():
    adapter = get_adapter("mysource")

    df = adapter.fetch_ohlcv(
        tickers=["AAPL"],
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )

    assert len(df) > 0
    assert adapter.validate_output(df)
```

Run:
```bash
pytest tests/test_my_source_adapter.py -v
```

### Step 6: Use Your Adapter

Update your config file:

```yaml
data_source:
  primary: "mysource"  # Use your new adapter
```

Or use it programmatically:

```python
from adtv_pipeline.adapters import get_adapter

adapter = get_adapter("mysource")
df = adapter.fetch_ohlcv(["AAPL"], date(2024, 1, 1), date(2024, 12, 31))
```

## Output Schema Reference

Your `fetch_ohlcv()` must return a DataFrame with these columns:

| Column | Type | Required | Description |
|--------|------|----------|-------------|
| date | datetime64[ns] | Yes | Trading date |
| ticker | str | Yes | Ticker symbol |
| open | float | Yes | Opening price |
| high | float | Yes | High price |
| low | float | Yes | Low price |
| close | float | Yes | Closing price |
| volume | float/int | Yes | Trading volume |
| adj_close | float | No | Adjusted close price |

## Common Patterns

### REST API with Pagination

```python
def _fetch_single_ticker(self, ticker, start_date, end_date):
    all_data = []
    page = 1

    while True:
        response = requests.get(
            f"{self.base_url}/ohlcv/{ticker}",
            params={"start": start_date, "end": end_date, "page": page},
        )
        data = response.json()

        if not data:
            break

        all_data.extend(data)
        page += 1

    return self._transform_to_df(all_data, ticker)
```

### Rate Limiting

```python
import time

def _fetch_single_ticker(self, ticker, start_date, end_date):
    time.sleep(0.5)  # Respect rate limits
    # ... fetch data ...
```

### CSV Download Source

```python
def _fetch_single_ticker(self, ticker, start_date, end_date):
    url = f"https://example.com/download/{ticker}.csv"
    df = pd.read_csv(url)

    # Rename columns to standard format
    df = df.rename(columns={
        "Date": "date",
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Volume": "volume",
    })
    df["ticker"] = ticker
    df["date"] = pd.to_datetime(df["date"])

    return df
```

## Checklist

- [ ] Created adapter file in `src/adtv_pipeline/adapters/`
- [ ] Implemented `fetch_ohlcv()` method
- [ ] Set unique `SOURCE_NAME` class attribute
- [ ] Registered adapter in `__init__.py`
- [ ] Tested with real data
- [ ] Updated config schema (optional)

## Need Help?

- See `yfinance_adapter.py` for a complete production example
- See `stooq_adapter.py` for a stub/template
- Check `adapters/base.py` for the full interface specification

## Time Estimate

| Task | Time |
|------|------|
| Create file | 1 min |
| Copy template | 2 min |
| Implement fetch logic | 10-15 min |
| Register adapter | 2 min |
| Test | 5 min |
| **Total** | **~20-25 min** |
