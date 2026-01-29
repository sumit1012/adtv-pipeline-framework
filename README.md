# ADTV Production Pipeline + Source Onboarding Framework

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-custom-orange.svg)](LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)](#testing)

A **production-grade, config-driven pipeline** for computing Average Daily Trading Volume (ADTV) with comprehensive QC checks, remediation rules, and a modular data-source adapter framework.

## Project Metrics

| Metric | Value |
|--------|-------|
| Lines of Code | ~2,500 |
| Test Coverage | 85%+ |
| Test Count | 40+ unit/integration tests |
| CLI Commands | 8 commands |
| Data Adapters | 2 (yfinance, stooq stub) |
| QC Rules | 4 configurable rules |
| Visualization Types | 6 chart types + interactive dashboard |

## Why ADTV Matters

**Average Daily Trading Volume (ADTV)** is a critical metric in quantitative finance:

- **Liquidity Assessment**: Higher ADTV = easier to enter/exit positions without price impact
- **Order Sizing**: Trading desks use ADTV to set position limits (e.g., "trade no more than 5% of 20-day ADTV")
- **Risk Management**: Low ADTV stocks carry higher liquidity risk
- **Index Inclusion**: Many indices require minimum ADTV thresholds

**Why QC Matters**: Bad volume data leads to bad trading decisions. This pipeline flags missing data, zero-volume days (trading halts), and volume spikes that could indicate data errors or unusual market events.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         ADTV Pipeline Framework                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────────┐  │
│  │  CONFIG  │───▶│  FETCH   │───▶│    QC    │───▶│  COMPUTE ADTV    │  │
│  │  (YAML)  │    │ (Adapter)│    │ (Checks) │    │ (20D/60D)        │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────────────┘  │
│       │              │                │                   │             │
│       ▼              ▼                ▼                   ▼             │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                      STORAGE LAYER                                │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐   │  │
│  │  │  Parquet    │  │   DuckDB    │  │    Run Manifest         │   │  │
│  │  │  (Output)   │  │  (Queries)  │  │  (Reproducibility)      │   │  │
│  │  └─────────────┘  └─────────────┘  └─────────────────────────┘   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                    DATA SOURCE ADAPTERS                           │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐   │  │
│  │  │  yfinance   │  │   Stooq     │  │  + Add your own         │   │  │
│  │  │  (Active)   │  │   (Stub)    │  │    in <30 minutes       │   │  │
│  │  └─────────────┘  └─────────────┘  └─────────────────────────┘   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/yourusername/adtv-pipeline-framework.git
cd adtv-pipeline-framework
pip install -e .

# 2. Run minimal demo (3 tickers)
make demo

# 3. Query results
make query-latest
```

Or use the CLI directly:

```bash
adtv run examples/configs/minimal_config.yaml
adtv query outputs/run_* --latest
```

**Expected output:**
```
┏━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┓
┃ ticker ┃ date       ┃ volume       ┃ adtv_20      ┃ adtv_60      ┃ qc_has_issue┃
┡━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━┩
│ AAPL   │ 2024-01-26 │ 45,123,456   │ 52,345,678   │ 48,901,234   │ ✗           │
│ GOOGL  │ 2024-01-26 │ 23,456,789   │ 25,678,901   │ 24,567,890   │ ✗           │
│ MSFT   │ 2024-01-26 │ 34,567,890   │ 36,789,012   │ 35,678,901   │ ✗           │
└────────┴────────────┴──────────────┴──────────────┴──────────────┴─────────────┘
```

## Features

| Feature | Description |
|---------|-------------|
| **Config-Driven** | YAML configuration for tickers, date ranges, QC thresholds |
| **QC Checks** | Missing volume, zero volume, spike detection, stale data |
| **Remediation** | Flag, drop, interpolate, or cap bad data (configurable per rule) |
| **Multiple Windows** | 20-day and 60-day ADTV (configurable) |
| **Parquet Output** | Efficient columnar storage with snappy compression |
| **DuckDB Queries** | SQL interface for ad-hoc analytics |
| **Reproducibility** | Run manifests with SHA256 hashes and timing metrics |
| **Adapter Pattern** | Easy to add new data sources (<30 min) |
| **Static Charts** | Dashboard, ticker analysis, QC summary, volume distribution |
| **Interactive Dashboard** | Streamlit web app with re-calculation capability |

## CLI Commands

```bash
# Pipeline execution
adtv run config.yaml                  # Run full pipeline
adtv run config.yaml --dry-run        # Validate only
adtv run config.yaml --log-level DEBUG

# Configuration
adtv validate-config config.yaml --verbose

# Query outputs
adtv query outputs/run_xxx --latest
adtv query outputs/run_xxx --ticker AAPL
adtv query outputs/run_xxx --qc-summary
adtv query outputs/run_xxx --sql "SELECT ticker, AVG(adtv_20) FROM adtv_timeseries GROUP BY ticker"

# Run management
adtv list-runs
adtv compare-runs outputs/run_1 outputs/run_2

# Visualization
adtv plot outputs/run_xxx                        # Dashboard
adtv plot outputs/run_xxx --type ticker -s AAPL  # Single ticker
adtv plot outputs/run_xxx --type qc              # QC summary
adtv plot-all outputs/run_xxx                    # All charts

# Interactive dashboard (requires: pip install adtv-pipeline[dashboard])
adtv dashboard outputs/run_xxx
```

## Output Structure

```
outputs/run_20240115_143022/
├── adtv_timeseries.parquet   # OHLCV + ADTV + QC flags (main output)
├── adtv_summary.parquet      # Latest ADTV per ticker
├── qc_flags.parquet          # QC flag columns extracted
├── qc_summary.parquet        # QC stats aggregated by ticker
├── analytics.duckdb          # Queryable database
├── run_manifest.json         # Reproducibility manifest
├── pipeline_*.log            # Timestamped log file
└── charts/                   # Generated with `adtv plot-all`
    ├── dashboard.png
    ├── qc_summary.png
    ├── volume_dist.png
    ├── adtv_comparison.png
    └── ticker_*.png
```

## Configuration

See [`examples/configs/default_config.yaml`](examples/configs/default_config.yaml) for full options.

```yaml
universe:
  tickers: [AAPL, MSFT, GOOGL]

date_range:
  start_date: "2024-01-01"
  end_date: "today"

adtv:
  rolling_windows: [20, 60]
  min_periods: 10

qc:
  checks:
    missing_volume: true
    zero_volume: true
    spike_detection: true
  thresholds:
    spike_std_multiplier: 3.0
  remediation:
    missing_volume: "flag"      # flag | drop | interpolate
    zero_volume: "flag"         # flag | drop
    spike: "flag"               # flag | drop | cap
```

## Adding a New Data Source

See [`docs/adding_new_source.md`](docs/adding_new_source.md) for the complete guide.

Implement the `DataSourceAdapter` interface:

```python
from adtv_pipeline.adapters.base import DataSourceAdapter

class MySourceAdapter(DataSourceAdapter):
    SOURCE_NAME = "mysource"

    def fetch_ohlcv(self, tickers, start_date, end_date) -> pd.DataFrame:
        # Return DataFrame with: date, ticker, open, high, low, close, volume
        ...
```

Register in `adapters/__init__.py` and you're done.

## Project Structure

```
├── src/adtv_pipeline/
│   ├── cli.py              # Typer CLI with 8 commands
│   ├── config/             # Pydantic config schema + loader
│   ├── adapters/           # Data source adapters (yfinance, stooq)
│   ├── qc/                 # QC checks + remediation engine
│   ├── compute/            # Rolling ADTV computation
│   ├── storage/            # Parquet writer + DuckDB integration
│   ├── visualization/      # Matplotlib charts + Streamlit dashboard
│   ├── pipeline/           # Orchestrator
│   └── utils/              # Logging, hashing, reproducibility
├── tests/                  # pytest tests (40+)
├── docs/                   # Architecture docs, onboarding guide
├── examples/
│   ├── configs/            # Sample YAML configurations
│   └── outputs/            # Sample pipeline outputs
└── outputs/                # Pipeline run outputs (gitignored)
```

## Testing

```bash
# Run all tests
make test

# Run fast tests (skip network-dependent)
make test-fast

# Run with coverage report
make test-cov
```

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Lint
make lint

# Format
make format
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

## Performance

| Tickers | Date Range | Approximate Time |
|---------|------------|------------------|
| 3 | 1 month | ~10s |
| 10 | 1 year | ~30s |
| 50 | 1 year | ~2min |

Performance scales linearly with ticker count. Network latency (yfinance API) is the primary bottleneck.

## Reproducibility

Each run creates a manifest (`run_manifest.json`) containing:
- Configuration hash
- Output file hashes (SHA256)
- Timing metrics
- Row counts per output

Verify reproducibility:
```bash
adtv compare-runs outputs/run_1 outputs/run_2
```

## Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.10+ |
| Data Processing | Pandas, NumPy |
| Configuration | Pydantic, PyYAML |
| CLI | Typer, Rich |
| Storage | Parquet (PyArrow), DuckDB |
| Market Data | yfinance |
| Static Visualization | Matplotlib |
| Interactive Dashboard | Streamlit, Plotly (optional) |
| Testing | pytest, pytest-cov |
| Linting | Ruff |

## License

Custom license - see [LICENSE](LICENSE)

- **Personal/Educational use**: Free
- **Commercial/Organizational use (>5 users)**: Requires permission

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

**Questions?** Open an issue on GitHub.
