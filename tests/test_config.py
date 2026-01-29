"""Tests for configuration loading and validation."""

from datetime import date
from pathlib import Path

import pytest

from adtv_pipeline.config import (
    ConfigurationError,
    PipelineSettings,
    UniverseConfig,
    load_config,
    load_config_from_dict,
    validate_config,
)


class TestConfigSchema:
    """Tests for Pydantic config schema validation."""

    def test_minimal_valid_config(self):
        """Test minimal required configuration."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL"]},
            date_range={"start_date": "2024-01-01", "end_date": "2024-12-31"},
        )

        assert config.universe.tickers == ["AAPL"]
        assert config.date_range.start_date == date(2024, 1, 1)
        assert config.date_range.end_date == date(2024, 12, 31)

    def test_ticker_uppercase_conversion(self):
        """Test that tickers are converted to uppercase."""
        config = UniverseConfig(tickers=["aapl", "msft", "GooGl"])
        assert config.tickers == ["AAPL", "MSFT", "GOOGL"]

    def test_ticker_whitespace_stripped(self):
        """Test that ticker whitespace is stripped."""
        config = UniverseConfig(tickers=["  AAPL  ", "MSFT "])
        assert config.tickers == ["AAPL", "MSFT"]

    def test_empty_tickers_fails(self):
        """Test that empty ticker list fails validation."""
        with pytest.raises(ValueError):
            UniverseConfig(tickers=[])

    def test_end_date_today(self):
        """Test that 'today' is parsed to current date."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL"]},
            date_range={"start_date": "2024-01-01", "end_date": "today"},
        )
        assert config.date_range.end_date == date.today()

    def test_date_range_validation(self):
        """Test that start_date must be before end_date."""
        with pytest.raises(ValueError, match="start_date.*must be before"):
            PipelineSettings(
                universe={"tickers": ["AAPL"]},
                date_range={"start_date": "2024-12-31", "end_date": "2024-01-01"},
            )

    def test_default_values(self, minimal_config):
        """Test that default values are applied correctly."""
        assert minimal_config.adtv.rolling_windows == [20, 60]
        assert minimal_config.adtv.min_periods == 10
        assert minimal_config.data_source.primary == "yfinance"
        assert minimal_config.qc.checks.missing_volume is True
        assert minimal_config.qc.checks.zero_volume is True
        assert minimal_config.qc.checks.spike_detection is True
        assert minimal_config.qc.remediation.missing_volume == "flag"
        assert minimal_config.output.compression == "snappy"

    def test_window_validation(self):
        """Test that window sizes are validated."""
        # Negative window should fail
        with pytest.raises(ValueError):
            PipelineSettings(
                universe={"tickers": ["AAPL"]},
                date_range={"start_date": "2024-01-01", "end_date": "2024-12-31"},
                adtv={"rolling_windows": [-1, 20]},
            )

    def test_windows_deduplicated_and_sorted(self):
        """Test that duplicate windows are removed and sorted."""
        config = PipelineSettings(
            universe={"tickers": ["AAPL"]},
            date_range={"start_date": "2024-01-01", "end_date": "2024-12-31"},
            adtv={"rolling_windows": [60, 20, 60, 20]},
        )
        assert config.adtv.rolling_windows == [20, 60]

    def test_unknown_field_rejected(self):
        """Test that unknown fields are rejected."""
        with pytest.raises(ValueError):
            PipelineSettings(
                universe={"tickers": ["AAPL"]},
                date_range={"start_date": "2024-01-01", "end_date": "2024-12-31"},
                unknown_field="should_fail",
            )


class TestConfigLoader:
    """Tests for config file loading."""

    def test_load_default_config(self):
        """Test loading the default config file."""
        config_path = Path("examples/configs/default_config.yaml")
        if not config_path.exists():
            pytest.skip("Default config file not found")

        config = load_config(config_path)

        assert len(config.universe.tickers) == 10
        assert "AAPL" in config.universe.tickers
        assert config.data_source.primary == "yfinance"

    def test_load_minimal_config(self):
        """Test loading the minimal config file."""
        config_path = Path("examples/configs/minimal_config.yaml")
        if not config_path.exists():
            pytest.skip("Minimal config file not found")

        config = load_config(config_path)

        assert len(config.universe.tickers) == 3
        assert "AAPL" in config.universe.tickers

    def test_load_nonexistent_fails(self):
        """Test that loading nonexistent file raises error."""
        with pytest.raises(FileNotFoundError):
            load_config("nonexistent_config.yaml")

    def test_load_from_dict(self):
        """Test loading config from dictionary."""
        config_dict = {
            "universe": {"tickers": ["AAPL", "MSFT"]},
            "date_range": {"start_date": "2024-01-01", "end_date": "2024-06-30"},
        }

        config = load_config_from_dict(config_dict)

        assert config.universe.tickers == ["AAPL", "MSFT"]
        assert config.date_range.start_date == date(2024, 1, 1)

    def test_validate_config_valid(self, sample_config_file):
        """Test config validation with valid file."""
        is_valid, message = validate_config(sample_config_file)
        assert is_valid
        assert "valid" in message.lower()

    def test_validate_config_invalid_yaml(self, temp_output_dir):
        """Test config validation with invalid YAML."""
        invalid_file = temp_output_dir / "invalid.yaml"
        invalid_file.write_text("invalid: yaml: content: [")

        is_valid, message = validate_config(invalid_file)
        assert not is_valid
        assert "error" in message.lower() or "invalid" in message.lower()
