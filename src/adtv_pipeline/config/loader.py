"""Configuration loading and validation.

This module provides functions for loading pipeline configuration from
YAML files and validating against the Pydantic schema.
"""

from pathlib import Path
from typing import Any

import yaml

from .schema import PipelineSettings


class ConfigurationError(Exception):
    """Raised when configuration loading or validation fails."""

    pass


def load_config(config_path: str | Path) -> PipelineSettings:
    """Load and validate configuration from a YAML file.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        Validated PipelineSettings object.

    Raises:
        ConfigurationError: If the file cannot be loaded or validation fails.
        FileNotFoundError: If the config file does not exist.

    Example:
        ```python
        config = load_config("examples/configs/default_config.yaml")
        print(f"Tickers: {config.universe.tickers}")
        ```
    """
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    if not config_path.is_file():
        raise ConfigurationError(f"Configuration path is not a file: {config_path}")

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            raw_config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigurationError(f"Invalid YAML syntax in {config_path}: {e}") from e

    if raw_config is None:
        raise ConfigurationError(f"Configuration file is empty: {config_path}")

    try:
        return PipelineSettings(**raw_config)
    except Exception as e:
        raise ConfigurationError(f"Configuration validation failed: {e}") from e


def load_config_from_dict(config_dict: dict[str, Any]) -> PipelineSettings:
    """Load and validate configuration from a dictionary.

    Useful for programmatic configuration or testing.

    Args:
        config_dict: Dictionary containing configuration values.

    Returns:
        Validated PipelineSettings object.

    Raises:
        ConfigurationError: If validation fails.
    """
    try:
        return PipelineSettings(**config_dict)
    except Exception as e:
        raise ConfigurationError(f"Configuration validation failed: {e}") from e


def save_config(settings: PipelineSettings, config_path: str | Path) -> Path:
    """Save configuration to a YAML file.

    Args:
        settings: PipelineSettings object to save.
        config_path: Output file path.

    Returns:
        Path to the saved configuration file.
    """
    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert to dict with JSON-serializable values
    config_dict = settings.model_dump(mode="json")

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)

    return config_path


def validate_config(config_path: str | Path) -> tuple[bool, str]:
    """Validate a configuration file without loading it fully.

    Args:
        config_path: Path to the configuration file.

    Returns:
        Tuple of (is_valid, message).
    """
    try:
        config = load_config(config_path)
        return True, f"Configuration valid: {config.pipeline.name}"
    except FileNotFoundError as e:
        return False, f"File not found: {e}"
    except ConfigurationError as e:
        return False, f"Validation error: {e}"
    except Exception as e:
        return False, f"Unexpected error: {e}"
