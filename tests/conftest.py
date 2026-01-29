"""Pytest fixtures for ADTV pipeline tests.

This module provides shared fixtures used across all test modules.
"""

import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from adtv_pipeline.config import PipelineSettings


@pytest.fixture
def sample_ohlcv_data() -> pd.DataFrame:
    """Generate sample OHLCV data for testing.

    Creates 100 business days of data for 3 tickers with realistic
    volume distributions.
    """
    np.random.seed(42)  # For reproducibility

    dates = pd.date_range("2024-01-01", periods=100, freq="B")  # Business days
    tickers = ["AAPL", "MSFT", "GOOGL"]

    records = []
    for ticker in tickers:
        base_price = np.random.uniform(100, 500)
        base_volume = np.random.uniform(1_000_000, 10_000_000)

        for i, d in enumerate(dates):
            # Add some random walk to price
            price = base_price * (1 + np.random.uniform(-0.02, 0.02))
            volume = base_volume * (1 + np.random.uniform(-0.3, 0.3))

            records.append({
                "date": d,
                "ticker": ticker,
                "open": price * 0.99,
                "high": price * 1.01,
                "low": price * 0.98,
                "close": price,
                "volume": int(volume),
            })

    df = pd.DataFrame(records)
    df["volume"] = df["volume"].astype(float)  # Match expected dtype
    return df


@pytest.fixture
def sample_ohlcv_with_issues(sample_ohlcv_data) -> pd.DataFrame:
    """Sample OHLCV data with QC issues injected.

    Issues added:
    - 2 missing volume (NaN)
    - 1 zero volume
    - 1 volume spike (10x mean)
    """
    df = sample_ohlcv_data.copy()

    # Add missing volume (NaN)
    df.loc[5, "volume"] = np.nan
    df.loc[15, "volume"] = np.nan

    # Add zero volume
    df.loc[10, "volume"] = 0

    # Add volume spike (10x the mean)
    mean_vol = df["volume"].mean()
    df.loc[50, "volume"] = mean_vol * 10

    return df


@pytest.fixture
def minimal_config() -> PipelineSettings:
    """Minimal valid configuration for testing."""
    return PipelineSettings(
        universe={"tickers": ["AAPL", "MSFT"]},
        date_range={
            "start_date": "2024-01-01",
            "end_date": "2024-01-31",
        },
    )


@pytest.fixture
def full_config() -> PipelineSettings:
    """Full configuration with all options specified."""
    return PipelineSettings(
        pipeline={"name": "test_pipeline", "version": "0.1.0"},
        universe={"tickers": ["AAPL", "MSFT", "GOOGL"]},
        date_range={
            "start_date": "2024-01-01",
            "end_date": "2024-03-31",
        },
        adtv={
            "rolling_windows": [20, 60],
            "min_periods": 10,
        },
        data_source={
            "primary": "yfinance",
            "cache_enabled": False,
        },
        qc={
            "checks": {
                "missing_volume": True,
                "zero_volume": True,
                "spike_detection": True,
                "stale_data": False,
            },
            "thresholds": {
                "spike_std_multiplier": 3.0,
                "max_missing_pct": 10.0,
            },
            "remediation": {
                "missing_volume": "flag",
                "zero_volume": "flag",
                "spike": "flag",
            },
        },
        output={
            "base_path": "./test_outputs",
            "compression": "snappy",
            "create_duckdb": True,
        },
        logging={
            "level": "WARNING",  # Reduce noise in tests
            "log_to_file": False,
        },
    )


@pytest.fixture
def temp_output_dir():
    """Temporary directory for test outputs.

    Automatically cleaned up after test completes.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_config_file(temp_output_dir) -> Path:
    """Create a sample config file for testing."""
    config_content = """
pipeline:
  name: "test_config"
  version: "1.0.0"

universe:
  tickers:
    - AAPL
    - MSFT

date_range:
  start_date: "2024-01-01"
  end_date: "2024-01-31"

adtv:
  rolling_windows: [20, 60]
  min_periods: 10

data_source:
  primary: "yfinance"

qc:
  checks:
    missing_volume: true
    zero_volume: true
    spike_detection: true
  remediation:
    missing_volume: "flag"
    zero_volume: "flag"
    spike: "flag"

output:
  base_path: "{output_path}"
  compression: "snappy"
  create_duckdb: true

logging:
  level: "WARNING"
  log_to_file: false
""".format(output_path=str(temp_output_dir))

    config_path = temp_output_dir / "test_config.yaml"
    config_path.write_text(config_content)
    return config_path
