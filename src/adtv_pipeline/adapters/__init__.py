"""Data source adapters for the ADTV Pipeline.

This module provides the adapter framework for connecting to different
market data sources. The adapter pattern allows easy onboarding of new
data providers while maintaining a consistent interface.

Available Adapters:
    - YFinanceAdapter: Production adapter using Yahoo Finance (via yfinance)
    - StooqAdapter: Stub adapter demonstrating the onboarding pattern

Usage:
    ```python
    from adtv_pipeline.adapters import get_adapter

    # Get adapter by name
    adapter = get_adapter("yfinance")

    # Fetch data
    df = adapter.fetch_ohlcv(
        tickers=["AAPL", "MSFT"],
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
    )
    ```

Adding New Adapters:
    See docs/adding_new_source.md for a complete guide.
"""

from .base import DataFetchError, DataSourceAdapter
from .stooq_adapter import StooqAdapter
from .yfinance_adapter import YFinanceAdapter

# Registry of available adapters
ADAPTER_REGISTRY: dict[str, type[DataSourceAdapter]] = {
    "yfinance": YFinanceAdapter,
    "stooq": StooqAdapter,
}


def get_adapter(source_name: str) -> DataSourceAdapter:
    """Get an adapter instance by source name.

    Args:
        source_name: Name of the data source (e.g., "yfinance", "stooq").

    Returns:
        Instantiated adapter for the specified source.

    Raises:
        ValueError: If the source name is not recognized.

    Example:
        ```python
        adapter = get_adapter("yfinance")
        df = adapter.fetch_ohlcv(["AAPL"], date(2024, 1, 1), date(2024, 12, 31))
        ```
    """
    source_name = source_name.lower()

    if source_name not in ADAPTER_REGISTRY:
        available = ", ".join(sorted(ADAPTER_REGISTRY.keys()))
        raise ValueError(
            f"Unknown data source: '{source_name}'. "
            f"Available sources: {available}"
        )

    adapter_class = ADAPTER_REGISTRY[source_name]
    return adapter_class()


def list_adapters() -> list[str]:
    """List all available adapter names.

    Returns:
        List of registered adapter names.
    """
    return sorted(ADAPTER_REGISTRY.keys())


def register_adapter(name: str, adapter_class: type[DataSourceAdapter]) -> None:
    """Register a new adapter in the registry.

    This allows dynamic registration of custom adapters without
    modifying this module.

    Args:
        name: Name to register the adapter under.
        adapter_class: Adapter class (must inherit from DataSourceAdapter).

    Raises:
        TypeError: If adapter_class doesn't inherit from DataSourceAdapter.

    Example:
        ```python
        from adtv_pipeline.adapters import register_adapter, DataSourceAdapter

        class MyCustomAdapter(DataSourceAdapter):
            SOURCE_NAME = "custom"
            def fetch_ohlcv(self, tickers, start_date, end_date):
                # Implementation
                pass

        register_adapter("custom", MyCustomAdapter)
        ```
    """
    if not issubclass(adapter_class, DataSourceAdapter):
        raise TypeError(
            f"Adapter class must inherit from DataSourceAdapter, "
            f"got {adapter_class.__name__}"
        )

    ADAPTER_REGISTRY[name.lower()] = adapter_class


__all__ = [
    # Base classes
    "DataSourceAdapter",
    "DataFetchError",
    # Concrete adapters
    "YFinanceAdapter",
    "StooqAdapter",
    # Factory functions
    "get_adapter",
    "list_adapters",
    "register_adapter",
    # Registry
    "ADAPTER_REGISTRY",
]
