"""Configuration module for ADTV Pipeline.

This module provides configuration loading, validation, and schema definitions.

Example:
    ```python
    from adtv_pipeline.config import load_config, PipelineSettings

    # Load from file
    config = load_config("config.yaml")

    # Access settings
    print(config.universe.tickers)
    print(config.adtv.rolling_windows)
    ```
"""

from .loader import (
    ConfigurationError,
    load_config,
    load_config_from_dict,
    save_config,
    validate_config,
)
from .schema import (
    ADTVConfig,
    DataSourceConfig,
    DateRangeConfig,
    LoggingConfig,
    OutputConfig,
    PipelineConfig,
    PipelineSettings,
    QCChecksConfig,
    QCConfig,
    QCThresholds,
    RemediationConfig,
    UniverseConfig,
)

__all__ = [
    # Loader functions
    "load_config",
    "load_config_from_dict",
    "save_config",
    "validate_config",
    "ConfigurationError",
    # Schema classes
    "PipelineSettings",
    "PipelineConfig",
    "UniverseConfig",
    "DateRangeConfig",
    "ADTVConfig",
    "DataSourceConfig",
    "QCConfig",
    "QCChecksConfig",
    "QCThresholds",
    "RemediationConfig",
    "OutputConfig",
    "LoggingConfig",
]
