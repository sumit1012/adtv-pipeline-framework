# Quality Control (QC) Rules Documentation

This document describes the QC checks and remediation rules implemented in the ADTV Pipeline.

## Overview

Quality control is critical for reliable ADTV calculations. Bad volume data leads to bad trading decisions. The pipeline implements several QC checks that can be enabled/disabled via configuration.

## QC Checks

### 1. Missing Volume Check

**Flag**: `qc_missing_volume`

**Description**: Identifies rows where volume is NaN (null/missing).

**Common Causes**:
- Data source gaps
- Ticker not traded on that date
- Failed data retrieval
- Corporate actions (ticker changes)

**Detection Logic**:
```python
df["qc_missing_volume"] = df["volume"].isna()
```

**Impact on ADTV**: Missing values propagate through rolling calculations, potentially affecting multiple future dates.

---

### 2. Zero Volume Check

**Flag**: `qc_zero_volume`

**Description**: Identifies rows where volume is exactly zero.

**Common Causes**:
- Trading halts
- Non-trading days incorrectly included
- Data quality issues
- Thinly traded securities

**Detection Logic**:
```python
df["qc_zero_volume"] = (df["volume"] == 0) & df["volume"].notna()
```

**Note**: Zero volume is different from missing volume. Zero explicitly indicates no trades occurred.

---

### 3. Volume Spike Detection

**Flag**: `qc_spike`

**Description**: Identifies unusual volume spikes that may indicate data errors or unusual market events.

**Detection Logic**:
A spike is flagged when:
```
volume > rolling_mean + (std_multiplier × rolling_std)
```

Default parameters:
- `std_multiplier`: 3.0
- `lookback`: 20 trading days

**Calculation**:
```python
rolling_mean = volume.rolling(window=lookback).mean()
rolling_std = volume.rolling(window=lookback).std()
threshold = rolling_mean + (std_multiplier * rolling_std)
is_spike = volume > threshold
```

**Common Causes**:
- Data errors (extra zeros, wrong decimal)
- Corporate actions (splits, dividends)
- Major news events
- Options expiration
- Index rebalancing

**Note**: Spikes are calculated per-ticker to account for different volume profiles.

---

### 4. Stale Data Check (Optional)

**Flag**: `qc_stale`

**Description**: Identifies potentially stale data where volume remains exactly unchanged for multiple consecutive days.

**Detection Logic**:
Flags rows where volume is unchanged for `max_unchanged_days` or more consecutive days.

**Default**: Disabled (set `stale_data: false` in config)

**Warning**: May produce false positives for thinly-traded securities.

---

## Combined Flag

**Flag**: `qc_has_issue`

**Description**: True if ANY of the individual QC flags is True.

```python
qc_has_issue = qc_missing_volume | qc_zero_volume | qc_spike | qc_stale
```

## Remediation Rules

Remediation determines what to do with flagged data.

### Available Actions

| Action | Description | Use Case |
|--------|-------------|----------|
| `flag` | Keep data, preserve flag | Default, safest option |
| `drop` | Remove flagged rows | When bad data must be excluded |
| `interpolate` | Linear interpolation | Fill small gaps (missing only) |
| `cap` | Cap at threshold | Limit spike impact (spikes only) |

### Configuration

```yaml
qc:
  remediation:
    missing_volume: "flag"    # Options: flag, drop, interpolate
    zero_volume: "flag"       # Options: flag, drop
    spike: "flag"             # Options: flag, drop, cap
```

### Remediation Details

#### Flag (Default)
- Keeps all data intact
- QC flags remain for downstream analysis
- Safest option - no data loss
- Allows user to decide handling

#### Drop
- Removes rows with the flagged issue
- Reduces data but ensures quality
- Use when bad data would corrupt analysis
- **Warning**: May create gaps in timeseries

#### Interpolate (Missing Volume Only)
- Uses linear interpolation to fill gaps
- Limited to 3 consecutive NaN values
- Larger gaps remain as NaN
- **Warning**: Introduces synthetic data

#### Cap (Spikes Only)
- Caps volume at: `rolling_mean + (3.0 × rolling_std)`
- Preserves row but limits extreme values
- Useful for reducing outlier impact
- **Warning**: Modifies original values

## QC Summary Statistics

The pipeline generates QC summary tables:

### Per-Ticker Summary

| Column | Description |
|--------|-------------|
| ticker | Ticker symbol |
| total_rows | Total data points |
| qc_missing_volume_count | Count of missing |
| qc_missing_volume_pct | Percent missing |
| qc_zero_volume_count | Count of zeros |
| qc_zero_volume_pct | Percent zeros |
| qc_spike_count | Count of spikes |
| qc_spike_pct | Percent spikes |
| qc_clean_pct | Percent clean rows |

### Example Output

```
| ticker | total_rows | qc_clean_pct | missing_pct | zero_pct | spike_pct |
|--------|------------|--------------|-------------|----------|-----------|
| AAPL   | 252        | 98.5%        | 0.4%        | 0%       | 1.1%      |
| MSFT   | 252        | 99.2%        | 0%          | 0%       | 0.8%      |
| GOOGL  | 252        | 97.8%        | 1.2%        | 0.4%     | 0.6%      |
```

## Best Practices

### 1. Start with Flag-Only
```yaml
qc:
  remediation:
    missing_volume: "flag"
    zero_volume: "flag"
    spike: "flag"
```
Review QC summary before applying more aggressive remediation.

### 2. Review QC Summary Before Production
```bash
adtv query outputs/run_xxx --qc-summary
```

### 3. Adjust Thresholds Based on Data
- High-volume stocks: Lower `spike_std_multiplier` (e.g., 2.5)
- Low-volume stocks: Higher `spike_std_multiplier` (e.g., 4.0)

### 4. Document Remediation Choices
Include rationale in your pipeline configuration comments.

### 5. Monitor QC Trends
Track QC metrics over time to detect data source degradation.

## Querying QC Data

### DuckDB Queries

```sql
-- Get all flagged rows for a ticker
SELECT * FROM adtv_timeseries
WHERE ticker = 'AAPL' AND qc_has_issue = true;

-- Count flags by type
SELECT
    SUM(CASE WHEN qc_missing_volume THEN 1 ELSE 0 END) as missing,
    SUM(CASE WHEN qc_zero_volume THEN 1 ELSE 0 END) as zero,
    SUM(CASE WHEN qc_spike THEN 1 ELSE 0 END) as spike
FROM adtv_timeseries;

-- Tickers with most issues
SELECT ticker, COUNT(*) as issues
FROM adtv_timeseries
WHERE qc_has_issue = true
GROUP BY ticker
ORDER BY issues DESC;
```

### CLI Queries

```bash
# QC summary
adtv query outputs/run_xxx --qc-summary

# Custom SQL
adtv query outputs/run_xxx --sql "SELECT * FROM qc_flags WHERE qc_spike"
```
