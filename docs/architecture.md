# Architecture Overview

This document describes the architecture of the ADTV Production Pipeline.

## High-Level Architecture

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

## Module Structure

```
src/adtv_pipeline/
├── __init__.py           # Package exports
├── cli.py                # Typer CLI interface
├── config/               # Configuration management
│   ├── schema.py         # Pydantic models
│   └── loader.py         # YAML loading
├── adapters/             # Data source adapters
│   ├── base.py           # Abstract base class
│   ├── yfinance_adapter.py
│   └── stooq_adapter.py
├── qc/                   # Quality control
│   ├── checks.py         # QC check functions
│   └── remediation.py    # Remediation rules
├── compute/              # ADTV computation
│   └── adtv.py           # Rolling calculations
├── storage/              # Output handling
│   ├── parquet_writer.py # Parquet output
│   └── duckdb_interface.py # SQL queries
├── pipeline/             # Orchestration
│   └── orchestrator.py   # Main pipeline class
└── utils/                # Utilities
    ├── logging_config.py # Logging setup
    └── reproducibility.py # Manifests, hashing
```

## Data Flow

### 1. Configuration Phase

```
YAML File → ConfigLoader → PipelineSettings (Pydantic)
                              │
                              ▼
                    Validated configuration object
```

The configuration is loaded from YAML and validated using Pydantic models. This ensures:
- Type safety
- Default value handling
- Early error detection

### 2. Data Fetch Phase

```
PipelineSettings.universe.tickers
        │
        ▼
DataSourceAdapter.fetch_ohlcv()
        │
        ▼
Raw OHLCV DataFrame
```

The adapter pattern allows different data sources:
- `YFinanceAdapter`: Production adapter using Yahoo Finance
- `StooqAdapter`: Stub demonstrating the pattern
- Custom adapters: Easily added (see docs/adding_new_source.md)

### 3. QC Phase

```
Raw DataFrame
     │
     ▼
┌─────────────────────────────────────┐
│  run_all_checks()                   │
│  ├── check_missing_volume()         │
│  ├── check_zero_volume()            │
│  └── check_volume_spikes()          │
└─────────────────────────────────────┘
     │
     ▼
DataFrame with QC flags
     │
     ▼
┌─────────────────────────────────────┐
│  apply_remediation()                │
│  ├── flag (keep data)               │
│  ├── drop (remove rows)             │
│  ├── interpolate (fill gaps)        │
│  └── cap (limit spikes)             │
└─────────────────────────────────────┘
     │
     ▼
Remediated DataFrame
```

### 4. Compute Phase

```
Remediated DataFrame
        │
        ▼
compute_adtv(windows=[20, 60])
        │
        ├── Per-ticker rolling mean
        ├── Handle min_periods
        └── Sort by [ticker, date]
        │
        ▼
DataFrame with ADTV columns
```

### 5. Storage Phase

```
Final DataFrame
        │
        ├──▶ adtv_timeseries.parquet (main output)
        ├──▶ qc_flags.parquet
        ├──▶ qc_summary.parquet
        ├──▶ adtv_summary.parquet
        ├──▶ analytics.duckdb
        └──▶ run_manifest.json
```

## Key Design Decisions

### 1. Adapter Pattern for Data Sources

**Why**: Allows easy addition of new data sources without modifying core logic.

**Implementation**:
```python
class DataSourceAdapter(ABC):
    @abstractmethod
    def fetch_ohlcv(self, tickers, start_date, end_date) -> pd.DataFrame:
        pass
```

### 2. Pydantic for Configuration

**Why**: Type safety, validation, and documentation in one place.

**Benefits**:
- Automatic type conversion
- Clear error messages
- Default value handling
- JSON/YAML serialization

### 3. Flag-based QC (Default)

**Why**: Preserves all data while marking issues.

**Rationale**:
- Safer than dropping data
- Allows downstream analysis of issues
- User can decide how to handle

### 4. Parquet + DuckDB for Storage

**Why**: Efficient columnar storage with SQL query capability.

**Benefits**:
- Parquet: Compressed, fast reads, wide tool support
- DuckDB: In-process SQL, direct Parquet querying

### 5. Run Manifests for Reproducibility

**Why**: Track inputs, outputs, and enable verification.

**Contents**:
- Config hash
- Output file hashes
- Timing metrics
- Row counts

## Extension Points

### Adding a New Data Source

See: `docs/adding_new_source.md`

1. Create adapter class inheriting from `DataSourceAdapter`
2. Implement `fetch_ohlcv()` method
3. Register in adapter registry

### Adding a New QC Check

1. Add check function in `qc/checks.py`
2. Add flag column (e.g., `qc_my_check`)
3. Update `run_all_checks()` to include it
4. Optionally add remediation rule

### Adding a New Output Format

1. Create writer class in `storage/`
2. Update `PipelineOutputWriter` to use it
3. Add configuration options

## Performance Considerations

### Memory Usage

- Data is processed in-memory (suitable for typical universe sizes)
- For very large universes, consider chunking by ticker

### I/O Optimization

- yfinance batch downloads multiple tickers at once
- Parquet compression reduces disk usage
- DuckDB queries Parquet directly (no loading into memory)

### Parallelization Potential

Currently single-threaded. Potential improvements:
- Parallel ticker fetching (with rate limiting)
- Parallel QC checks per ticker
- Async I/O for network requests

## Error Handling Strategy

1. **Data Fetch Errors**: Log warning, continue with available tickers
2. **QC Errors**: Flag data, don't fail pipeline
3. **Storage Errors**: Fail pipeline, preserve partial outputs
4. **Config Errors**: Fail fast with clear message

## Testing Strategy

```
tests/
├── test_config.py         # Unit: config validation
├── test_qc.py             # Unit: QC checks
├── test_adtv.py           # Unit: ADTV calculation
├── test_adapters.py       # Unit + Integration: adapters
└── test_pipeline_integration.py  # Integration: full pipeline
```

- Unit tests: Fast, no network
- Integration tests: Marked `@pytest.mark.slow`, use real data
