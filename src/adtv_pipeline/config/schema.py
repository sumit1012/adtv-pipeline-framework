"""Pydantic models for configuration validation.

This module defines the schema for pipeline configuration using Pydantic v2.
All configuration is validated at load time, ensuring type safety and
catching configuration errors early.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class PipelineConfig(BaseModel):
    """Pipeline metadata configuration."""

    name: str = Field(default="adtv_daily_run", description="Pipeline run name")
    version: str = Field(default="1.0.0", description="Pipeline version")


class UniverseConfig(BaseModel):
    """Instrument universe configuration."""

    tickers: list[str] = Field(..., min_length=1, description="List of ticker symbols")

    @field_validator("tickers")
    @classmethod
    def uppercase_tickers(cls, v: list[str]) -> list[str]:
        """Convert all tickers to uppercase and strip whitespace."""
        return [t.upper().strip() for t in v if t.strip()]

    @field_validator("tickers")
    @classmethod
    def validate_ticker_format(cls, v: list[str]) -> list[str]:
        """Validate ticker format (alphanumeric with optional dots/dashes)."""
        import re

        pattern = re.compile(r"^[A-Z0-9.\-]+$")
        for ticker in v:
            if not pattern.match(ticker):
                raise ValueError(f"Invalid ticker format: {ticker}")
        return v


class DateRangeConfig(BaseModel):
    """Date range for data fetch."""

    start_date: date = Field(..., description="Start date (inclusive)")
    end_date: date | Literal["today"] = Field(
        default="today", description="End date (inclusive), or 'today' for current date"
    )

    @field_validator("end_date", mode="before")
    @classmethod
    def parse_end_date(cls, v):
        """Parse 'today' string to current date."""
        if v == "today":
            return date.today()
        if isinstance(v, str):
            return date.fromisoformat(v)
        return v

    @model_validator(mode="after")
    def validate_date_range(self):
        """Ensure start_date is before end_date."""
        if self.start_date > self.end_date:
            raise ValueError(f"start_date ({self.start_date}) must be before end_date ({self.end_date})")
        return self


class ADTVConfig(BaseModel):
    """ADTV calculation parameters."""

    rolling_windows: list[int] = Field(
        default=[20, 60],
        description="Rolling window sizes in trading days",
    )
    min_periods: int = Field(
        default=10,
        ge=1,
        description="Minimum observations required for valid ADTV calculation",
    )

    @field_validator("rolling_windows")
    @classmethod
    def validate_windows(cls, v: list[int]) -> list[int]:
        """Validate window sizes are positive and reasonable."""
        for window in v:
            if window < 1:
                raise ValueError(f"Window size must be >= 1, got {window}")
            if window > 252:  # More than 1 trading year
                raise ValueError(f"Window size {window} is unusually large (> 252 days)")
        return sorted(set(v))  # Remove duplicates and sort


class DataSourceConfig(BaseModel):
    """Data source configuration."""

    primary: Literal["yfinance", "stooq"] = Field(
        default="yfinance",
        description="Primary data source to use",
    )
    cache_enabled: bool = Field(
        default=True,
        description="Enable local caching of fetched data",
    )
    cache_ttl_hours: int = Field(
        default=24,
        ge=1,
        description="Cache time-to-live in hours",
    )


class QCThresholds(BaseModel):
    """QC threshold parameters."""

    spike_std_multiplier: float = Field(
        default=3.0,
        gt=0,
        description="Number of standard deviations to define a volume spike",
    )
    max_missing_pct: float = Field(
        default=10.0,
        ge=0,
        le=100,
        description="Maximum acceptable percentage of missing data per ticker",
    )
    spike_lookback: int = Field(
        default=20,
        ge=5,
        description="Lookback period for spike detection rolling stats",
    )


class QCChecksConfig(BaseModel):
    """QC checks to enable/disable."""

    missing_volume: bool = Field(default=True, description="Check for missing (NaN) volume")
    zero_volume: bool = Field(default=True, description="Check for zero volume days")
    spike_detection: bool = Field(default=True, description="Check for volume spikes/outliers")
    stale_data: bool = Field(
        default=False,
        description="Check for stale data (OPTIONAL - not fully implemented)",
    )


class RemediationConfig(BaseModel):
    """Remediation rules for QC failures.

    Available actions:
    - 'flag': Keep data but mark with QC flag (safest, recommended)
    - 'drop': Remove rows with this issue
    - 'interpolate': Linear interpolation (missing volume only)
    - 'cap': Cap at threshold (spikes only)
    """

    missing_volume: Literal["flag", "drop", "interpolate"] = Field(
        default="flag",
        description="Action for missing volume",
    )
    zero_volume: Literal["flag", "drop"] = Field(
        default="flag",
        description="Action for zero volume",
    )
    spike: Literal["flag", "drop", "cap"] = Field(
        default="flag",
        description="Action for volume spikes",
    )


class QCConfig(BaseModel):
    """Quality control configuration."""

    checks: QCChecksConfig = Field(default_factory=QCChecksConfig)
    thresholds: QCThresholds = Field(default_factory=QCThresholds)
    remediation: RemediationConfig = Field(default_factory=RemediationConfig)


class OutputConfig(BaseModel):
    """Output configuration."""

    base_path: str = Field(
        default="./outputs",
        description="Base directory for pipeline outputs",
    )
    format: Literal["parquet"] = Field(
        default="parquet",
        description="Output file format",
    )
    compression: Literal["snappy", "gzip", "none"] = Field(
        default="snappy",
        description="Parquet compression codec",
    )
    create_duckdb: bool = Field(
        default=True,
        description="Create DuckDB database file for SQL queries",
    )


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Logging level",
    )
    log_to_file: bool = Field(
        default=True,
        description="Also write logs to file in output directory",
    )


class PipelineSettings(BaseModel):
    """Root configuration model for the ADTV pipeline.

    This is the main configuration object that contains all settings
    for running the pipeline. Load from YAML using config.loader.load_config().

    Example:
        ```python
        from adtv_pipeline.config.loader import load_config
        config = load_config("config.yaml")
        print(config.universe.tickers)
        ```
    """

    pipeline: PipelineConfig = Field(default_factory=PipelineConfig)
    universe: UniverseConfig
    date_range: DateRangeConfig
    adtv: ADTVConfig = Field(default_factory=ADTVConfig)
    data_source: DataSourceConfig = Field(default_factory=DataSourceConfig)
    qc: QCConfig = Field(default_factory=QCConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    model_config = {
        "extra": "forbid",  # Raise error on unknown fields
    }
