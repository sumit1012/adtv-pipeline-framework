# Assets Directory

This directory contains screenshots and images used in the documentation.

## Required Screenshots

To complete the documentation, add the following screenshots:

1. **dashboard_overview.png** - Streamlit dashboard showing the main analysis view
2. **ticker_chart_aapl.png** - Single ticker chart showing ADTV with volume overlay
3. **qc_summary_chart.png** - QC summary bar chart by ticker
4. **cli_output.png** - Terminal output showing a successful pipeline run

## Generating Screenshots

```bash
# 1. Run the pipeline to generate data
make demo

# 2. Generate static charts
adtv plot-all outputs/run_*  # Uses latest run

# 3. Launch dashboard for interactive screenshots
adtv dashboard outputs/run_*

# 4. Take screenshots and save to this directory
```

## Screenshot Guidelines

- Use a clean terminal theme for CLI screenshots
- Crop to show relevant content only
- Recommended width: 800-1200px
- Use PNG format for clarity
