# Sample Pipeline Output

This directory contains sample output from a pipeline run with 10 tickers.

## Files

| File | Description |
|------|-------------|
| `adtv_timeseries.parquet` | Main output with OHLCV + ADTV columns + QC flags |
| `adtv_summary.parquet` | Latest ADTV values per ticker |
| `qc_flags.parquet` | QC flag columns extracted |
| `qc_summary.parquet` | QC statistics aggregated by ticker |
| `run_manifest.json` | Reproducibility manifest with hashes |

## Querying Sample Data

```bash
# View latest ADTV values
adtv query examples/outputs/sample_run --latest

# View QC summary
adtv query examples/outputs/sample_run --qc-summary

# Custom SQL query
adtv query examples/outputs/sample_run --sql "SELECT ticker, AVG(adtv_20) FROM adtv_timeseries GROUP BY ticker"
```

## Generating Fresh Outputs

```bash
# Run minimal demo (3 tickers)
make demo

# Or run full pipeline (10 tickers)
make run

# Copy outputs here
make sample-outputs
```
