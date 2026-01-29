"""Logging configuration for the ADTV Pipeline.

Provides consistent logging setup across all pipeline components.
Supports both console and file logging with timestamped log files.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


def setup_logging(
    level: str = "INFO",
    log_to_file: bool = True,
    log_dir: Path | str | None = None,
    log_filename: str | None = None,
) -> logging.Logger:
    """Configure logging for pipeline runs.

    Sets up logging with:
    - Console output (always)
    - File output (optional, timestamped)
    - Consistent format across all loggers

    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR).
        log_to_file: Whether to also log to a file.
        log_dir: Directory for log files. If None and log_to_file=True,
                uses current directory.
        log_filename: Custom log filename. If None, generates timestamped name.

    Returns:
        Configured root logger.

    Example:
        ```python
        logger = setup_logging(level="DEBUG", log_to_file=True, log_dir="./logs")
        logger.info("Pipeline started")
        ```
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    # Create formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Clear existing handlers to avoid duplicates
    root_logger.handlers.clear()

    # Console handler (always active)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File handler (optional)
    if log_to_file:
        if log_dir is None:
            log_dir = Path(".")
        else:
            log_dir = Path(log_dir)

        log_dir.mkdir(parents=True, exist_ok=True)

        if log_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_filename = f"pipeline_{timestamp}.log"

        log_file = log_dir / log_filename

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

        root_logger.info(f"Logging to file: {log_file}")

    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("yfinance").setLevel(logging.WARNING)

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the given name.

    Convenience function for getting module-specific loggers.

    Args:
        name: Logger name (typically __name__).

    Returns:
        Logger instance.

    Example:
        ```python
        logger = get_logger(__name__)
        logger.info("Processing data")
        ```
    """
    return logging.getLogger(name)


class PipelineLogContext:
    """Context manager for pipeline run logging.

    Provides structured logging for pipeline runs with
    automatic start/end logging and timing.

    Example:
        ```python
        with PipelineLogContext("ADTV Pipeline") as ctx:
            # Pipeline code here
            ctx.log_stage("Fetching data")
            # ...
            ctx.log_stage("Computing ADTV")
            # ...
        # Automatically logs completion with duration
        ```
    """

    def __init__(self, name: str):
        """Initialize the log context.

        Args:
            name: Name for this pipeline run.
        """
        self.name = name
        self.logger = logging.getLogger("adtv_pipeline")
        self.start_time: Optional[datetime] = None
        self.stage_count = 0

    def __enter__(self):
        """Enter the context."""
        self.start_time = datetime.now()
        self.logger.info("=" * 60)
        self.logger.info(f"Starting: {self.name}")
        self.logger.info(f"Start time: {self.start_time.isoformat()}")
        self.logger.info("=" * 60)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit the context."""
        end_time = datetime.now()
        duration = end_time - self.start_time if self.start_time else None

        self.logger.info("=" * 60)
        if exc_type is not None:
            self.logger.error(f"Failed: {self.name}")
            self.logger.error(f"Error: {exc_val}")
        else:
            self.logger.info(f"Completed: {self.name}")

        if duration:
            self.logger.info(f"Duration: {duration.total_seconds():.2f} seconds")

        self.logger.info("=" * 60)

        # Don't suppress exceptions
        return False

    def log_stage(self, stage_name: str) -> None:
        """Log the start of a pipeline stage.

        Args:
            stage_name: Name of the stage.
        """
        self.stage_count += 1
        self.logger.info("-" * 40)
        self.logger.info(f"Stage {self.stage_count}: {stage_name}")
        self.logger.info("-" * 40)

    def log_metric(self, name: str, value) -> None:
        """Log a metric value.

        Args:
            name: Metric name.
            value: Metric value.
        """
        self.logger.info(f"  {name}: {value}")
