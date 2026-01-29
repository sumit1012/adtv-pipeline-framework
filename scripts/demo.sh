#!/bin/bash
# ADTV Pipeline Demo Script
# Run this to verify the installation and see the pipeline in action.

set -e

echo "============================================================"
echo "       ADTV Production Pipeline - Demo"
echo "============================================================"
echo ""

# Check if adtv command is available
if ! command -v adtv &> /dev/null; then
    echo "Error: 'adtv' command not found."
    echo "Please install the package first: pip install -e ."
    exit 1
fi

# 1. Show CLI help
echo "1. CLI Commands Available:"
echo "-----------------------------------------------------------"
adtv --help
echo ""

# 2. Validate configuration
echo "2. Validating Configuration..."
echo "-----------------------------------------------------------"
adtv validate-config examples/configs/minimal_config.yaml --verbose
echo ""

# 3. Show sample outputs (pre-generated)
echo "3. Sample Outputs (pre-generated):"
echo "-----------------------------------------------------------"
echo "Files in examples/outputs/:"
ls -lh examples/outputs/
echo ""

# 4. Query sample data using DuckDB
echo "4. Querying Sample Data with DuckDB:"
echo "-----------------------------------------------------------"
python3 << 'EOF'
import duckdb
import pandas as pd

# Connect to sample data
conn = duckdb.connect(":memory:")

# Create views from sample parquet files
conn.execute("""
    CREATE VIEW adtv_timeseries AS
    SELECT * FROM read_parquet('examples/outputs/sample_adtv_timeseries.parquet')
""")

# Query latest ADTV
print("Latest ADTV values:")
print(conn.execute("""
    SELECT ticker, date, volume, adtv_20, adtv_60
    FROM adtv_timeseries
    WHERE date = (SELECT MAX(date) FROM adtv_timeseries)
    ORDER BY ticker
""").fetchdf().to_string(index=False))
print()

# QC Summary
print("QC Summary:")
qc_summary = pd.read_parquet('examples/outputs/sample_qc_summary.parquet')
print(qc_summary.to_string(index=False))
print()

conn.close()
EOF

echo ""
echo "5. Run Manifest (Reproducibility):"
echo "-----------------------------------------------------------"
cat examples/outputs/sample_run_manifest.json
echo ""

echo ""
echo "============================================================"
echo "Demo Complete!"
echo ""
echo "To run the pipeline with real data:"
echo "  adtv run examples/configs/minimal_config.yaml"
echo ""
echo "To query results:"
echo "  adtv query outputs/run_* --latest"
echo "============================================================"
