# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2024-01-29

### Added

- Initial release of ADTV Production Pipeline
- **Configuration System**
  - YAML-based configuration with Pydantic validation
  - Support for ticker universe, date ranges, ADTV windows
  - QC thresholds and remediation rules configuration
  - Output path and compression settings

- **Data Source Adapters**
  - Abstract `DataSourceAdapter` base class
  - `YFinanceAdapter` for Yahoo Finance data (production)
  - `StooqAdapter` stub demonstrating adapter pattern
  - Adapter registry with `get_adapter()` factory function

- **Quality Control**
  - Missing volume detection (`qc_missing_volume`)
  - Zero volume detection (`qc_zero_volume`)
  - Volume spike detection (`qc_spike`)
  - Optional stale data detection (`qc_stale`)
  - Combined `qc_has_issue` flag

- **Remediation Rules**
  - `flag`: Keep data, preserve QC flag (default)
  - `drop`: Remove flagged rows
  - `interpolate`: Linear interpolation for missing values
  - `cap`: Cap spike values at threshold

- **ADTV Computation**
  - Rolling ADTV calculation with configurable windows
  - Support for multiple windows (default: 20, 60 days)
  - Minimum periods handling
  - Lagged ADTV for backtesting
  - ADTV summary statistics

- **Storage Layer**
  - Parquet output with configurable compression
  - DuckDB integration for SQL queries
  - Timestamped run directories
  - Run manifests for reproducibility

- **CLI Interface**
  - `adtv run` - Execute full pipeline
  - `adtv validate-config` - Validate configuration
  - `adtv query` - Query outputs with DuckDB
  - `adtv list-runs` - List previous runs
  - `adtv compare-runs` - Compare runs for reproducibility
  - `adtv plot` - Generate visualizations
  - `adtv plot-all` - Generate all standard charts
  - `adtv dashboard` - Launch interactive Streamlit dashboard

- **Static Visualization (Matplotlib)**
  - `ADTVVisualizer` class for programmatic chart generation
  - Multi-panel dashboard with overview metrics
  - Per-ticker ADTV analysis charts with volume bars
  - QC summary bar charts by ticker
  - Volume distribution histograms (linear and log scale)
  - ADTV comparison charts across tickers
  - ADTV momentum ratio (20D/60D) analysis
  - QC flags timeline visualization
  - Convenience functions for quick plotting
  - Support for PNG, PDF, SVG output formats

- **Interactive Dashboard (Streamlit + Plotly)**
  - Web-based interactive dashboard
  - Real-time ticker and date range filtering
  - Interactive Plotly charts with zoom/pan/hover
  - ADTV Analysis tab with volume overlay and momentum ratio
  - QC Analysis tab with flag breakdown and timeline
  - Volume Analysis tab with distribution and heatmap
  - Data Explorer tab with filtering and CSV export
  - Key metrics summary cards
  - Optional dependency (`pip install streamlit plotly`)

- **Documentation**
  - README with quick start guide
  - Architecture documentation
  - QC rules documentation
  - "Add new source in <30 mins" guide

- **Testing**
  - Unit tests for config, QC, ADTV computation
  - Adapter tests
  - Integration tests for full pipeline
  - pytest fixtures for test data

### Technical Details

- Python 3.10+ required
- Core dependencies: pandas, numpy, pydantic, typer, rich, duckdb, pyarrow, yfinance, matplotlib
- Optional dashboard: streamlit, plotly (`pip install adtv-pipeline[dashboard]`)
- MIT License
