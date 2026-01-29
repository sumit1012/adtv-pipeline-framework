"""Interactive Streamlit Dashboard for ADTV Pipeline.

Provides a web-based interactive dashboard for exploring ADTV data,
QC metrics, and volume analysis. Includes ability to re-run the pipeline
with custom parameters.

Usage:
    # From CLI
    adtv dashboard outputs/run_xxx

    # Or directly with streamlit
    streamlit run src/adtv_pipeline/visualization/dashboard.py -- --run-dir outputs/run_xxx
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import Optional

import pandas as pd
import numpy as np

# Check for streamlit availability
try:
    import streamlit as st
    STREAMLIT_AVAILABLE = True
except ImportError:
    STREAMLIT_AVAILABLE = False


def check_streamlit():
    """Check if streamlit is available."""
    if not STREAMLIT_AVAILABLE:
        raise ImportError(
            "Streamlit is required for the interactive dashboard. "
            "Install it with: pip install streamlit plotly"
        )


def load_data(run_dir: Path) -> dict:
    """Load all data from a pipeline run directory.

    Args:
        run_dir: Path to the run directory

    Returns:
        Dictionary with loaded DataFrames
    """
    data = {}

    # Load main timeseries
    timeseries_path = run_dir / "adtv_timeseries.parquet"
    if timeseries_path.exists():
        data["timeseries"] = pd.read_parquet(timeseries_path)
        data["timeseries"]["date"] = pd.to_datetime(data["timeseries"]["date"])

    # Load QC summary
    qc_summary_path = run_dir / "qc_summary.parquet"
    if qc_summary_path.exists():
        data["qc_summary"] = pd.read_parquet(qc_summary_path)

    # Load ADTV summary
    adtv_summary_path = run_dir / "adtv_summary.parquet"
    if adtv_summary_path.exists():
        data["adtv_summary"] = pd.read_parquet(adtv_summary_path)

    # Load manifest
    manifest_path = run_dir / "run_manifest.json"
    if manifest_path.exists():
        import json
        with open(manifest_path) as f:
            data["manifest"] = json.load(f)

    return data


def format_volume(value: float) -> str:
    """Format volume for display."""
    if pd.isna(value):
        return "N/A"
    if value >= 1e9:
        return f"{value/1e9:.2f}B"
    if value >= 1e6:
        return f"{value/1e6:.2f}M"
    if value >= 1e3:
        return f"{value/1e3:.1f}K"
    return f"{value:.0f}"


def run_pipeline_with_params(
    tickers: list[str],
    start_date: date,
    end_date: date,
    output_base: Path,
    progress_callback=None,
) -> tuple[bool, str, Optional[Path]]:
    """Run the ADTV pipeline with custom parameters.

    Args:
        tickers: List of ticker symbols
        start_date: Start date for data fetch
        end_date: End date for data fetch
        output_base: Base output directory
        progress_callback: Optional callback for progress updates

    Returns:
        Tuple of (success, message, run_dir)
    """
    try:
        from adtv_pipeline.config import PipelineSettings
        from adtv_pipeline.pipeline import ADTVPipeline

        if progress_callback:
            progress_callback(0.1, "Creating configuration...")

        # Create a minimal config programmatically
        config_dict = {
            "pipeline": {
                "name": "dashboard_recalc",
                "version": "1.0.0",
            },
            "universe": {
                "tickers": tickers,
            },
            "date_range": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            },
            "data_source": {
                "primary": "yfinance",
            },
            "adtv": {
                "rolling_windows": [20, 60],
                "min_periods": 10,
            },
            "qc": {
                "checks": {
                    "missing_volume": True,
                    "zero_volume": True,
                    "spike_detection": True,
                },
                "thresholds": {
                    "spike_std_multiplier": 3.0,
                },
                "remediation": {
                    "missing_volume": "flag",
                    "zero_volume": "flag",
                    "spike": "flag",
                },
            },
            "output": {
                "base_path": str(output_base),
                "format": "parquet",
                "compression": "snappy",
            },
            "logging": {
                "level": "INFO",
                "log_to_file": True,
            },
        }

        if progress_callback:
            progress_callback(0.2, "Validating configuration...")

        # Create config object
        config = PipelineSettings(**config_dict)

        if progress_callback:
            progress_callback(0.3, "Initializing pipeline...")

        # Run pipeline
        pipeline = ADTVPipeline(config)

        if progress_callback:
            progress_callback(0.4, f"Fetching data for {len(tickers)} tickers...")

        result = pipeline.run()

        if progress_callback:
            progress_callback(1.0, "Complete!")

        if result.success:
            return True, f"Pipeline completed successfully! Processed {result.metrics.get('rows_fetched', 'N/A')} rows.", Path(result.run_dir)
        else:
            return False, f"Pipeline failed: {result.error}", None

    except Exception as e:
        return False, f"Error: {str(e)}", None


def create_dashboard(run_dir: Path):
    """Create the Streamlit dashboard.

    Args:
        run_dir: Path to the pipeline run directory
    """
    check_streamlit()

    # Try to import plotly for better charts
    try:
        import plotly.express as px
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        PLOTLY_AVAILABLE = True
    except ImportError:
        PLOTLY_AVAILABLE = False

    # Page config
    st.set_page_config(
        page_title="ADTV Pipeline Dashboard",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Initialize session state for run directory
    if "current_run_dir" not in st.session_state:
        st.session_state.current_run_dir = run_dir

    # Use the current run directory from session state
    active_run_dir = st.session_state.current_run_dir

    # Load data
    if not active_run_dir.exists():
        st.error(f"Run directory not found: {active_run_dir}")
        return

    data = load_data(active_run_dir)

    if "timeseries" not in data:
        st.error(f"No timeseries data found in: {active_run_dir}")
        return

    df = data["timeseries"]
    tickers = sorted(df["ticker"].unique().tolist())

    # =========================================================================
    # Sidebar
    # =========================================================================
    with st.sidebar:
        st.title("📊 ADTV Dashboard")
        st.markdown("---")

        # Run info
        st.subheader("📁 Current Run")
        st.text(f"Directory: {active_run_dir.name}")
        if "manifest" in data:
            manifest = data["manifest"]
            st.text(f"Created: {manifest.get('created_at', 'N/A')[:10]}")
            st.text(f"Rows: {manifest.get('row_counts', {}).get('total_rows', len(df)):,}")

        st.markdown("---")

        # =================================================================
        # RE-CALCULATE SECTION
        # =================================================================
        st.subheader("🔄 Re-Calculate Pipeline")

        with st.expander("Configure New Run", expanded=False):
            # Custom ticker input
            st.markdown("**Tickers**")
            ticker_input_mode = st.radio(
                "Ticker Input Mode",
                ["Select from current", "Enter custom"],
                horizontal=True,
                label_visibility="collapsed",
            )

            if ticker_input_mode == "Select from current":
                recalc_tickers = st.multiselect(
                    "Select Tickers",
                    options=tickers,
                    default=tickers,
                    help="Select tickers to include in recalculation",
                    key="recalc_ticker_select",
                )
            else:
                ticker_text = st.text_area(
                    "Enter Tickers (comma or newline separated)",
                    value=", ".join(tickers),
                    help="Enter ticker symbols separated by commas or newlines",
                    height=100,
                    key="recalc_ticker_text",
                )
                # Parse tickers
                recalc_tickers = [
                    t.strip().upper()
                    for t in ticker_text.replace("\n", ",").split(",")
                    if t.strip()
                ]

            st.markdown("**Date Range**")

            # Date range inputs
            col1, col2 = st.columns(2)
            with col1:
                recalc_start = st.date_input(
                    "Start Date",
                    value=date.today() - timedelta(days=365),
                    max_value=date.today(),
                    key="recalc_start",
                )
            with col2:
                recalc_end = st.date_input(
                    "End Date",
                    value=date.today(),
                    max_value=date.today(),
                    key="recalc_end",
                )

            # Quick date range buttons
            st.markdown("**Quick Ranges:**")
            qr_col1, qr_col2, qr_col3, qr_col4 = st.columns(4)
            with qr_col1:
                if st.button("1M", key="qr_1m", use_container_width=True):
                    st.session_state.recalc_start = date.today() - timedelta(days=30)
                    st.session_state.recalc_end = date.today()
                    st.rerun()
            with qr_col2:
                if st.button("3M", key="qr_3m", use_container_width=True):
                    st.session_state.recalc_start = date.today() - timedelta(days=90)
                    st.session_state.recalc_end = date.today()
                    st.rerun()
            with qr_col3:
                if st.button("6M", key="qr_6m", use_container_width=True):
                    st.session_state.recalc_start = date.today() - timedelta(days=180)
                    st.session_state.recalc_end = date.today()
                    st.rerun()
            with qr_col4:
                if st.button("1Y", key="qr_1y", use_container_width=True):
                    st.session_state.recalc_start = date.today() - timedelta(days=365)
                    st.session_state.recalc_end = date.today()
                    st.rerun()

            # Summary of what will be calculated
            st.markdown("---")
            st.markdown("**Summary:**")
            st.markdown(f"- **Tickers:** {len(recalc_tickers)}")
            if recalc_tickers:
                st.markdown(f"  `{', '.join(recalc_tickers[:5])}{'...' if len(recalc_tickers) > 5 else ''}`")
            st.markdown(f"- **Date Range:** {recalc_start} to {recalc_end}")
            days_span = (recalc_end - recalc_start).days
            st.markdown(f"- **Days:** {days_span}")

            # Validation
            is_valid = True
            validation_errors = []

            if not recalc_tickers:
                is_valid = False
                validation_errors.append("Please enter at least one ticker")

            if recalc_start >= recalc_end:
                is_valid = False
                validation_errors.append("Start date must be before end date")

            if days_span < 20:
                validation_errors.append("Warning: Less than 20 days may not have enough data for ADTV-20")

            for err in validation_errors:
                if "Warning" in err:
                    st.warning(err)
                else:
                    st.error(err)

            # Re-calculate button
            st.markdown("---")
            recalc_button = st.button(
                "🚀 Re-Calculate ADTV",
                type="primary",
                disabled=not is_valid,
                use_container_width=True,
                key="recalc_button",
            )

            if recalc_button:
                # Run the pipeline
                progress_bar = st.progress(0)
                status_text = st.empty()

                def update_progress(pct, msg):
                    progress_bar.progress(pct)
                    status_text.text(msg)

                with st.spinner("Running pipeline..."):
                    success, message, new_run_dir = run_pipeline_with_params(
                        tickers=recalc_tickers,
                        start_date=recalc_start,
                        end_date=recalc_end,
                        output_base=active_run_dir.parent,
                        progress_callback=update_progress,
                    )

                if success:
                    st.success(message)
                    st.session_state.current_run_dir = new_run_dir
                    st.balloons()
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error(message)

        st.markdown("---")

        # =================================================================
        # VIEW FILTERS
        # =================================================================
        st.subheader("🎯 View Filters")

        # Ticker selection for viewing
        selected_tickers = st.multiselect(
            "Select Tickers to View",
            options=tickers,
            default=tickers[:3] if len(tickers) >= 3 else tickers,
            help="Choose tickers to display in charts",
            key="view_tickers",
        )

        # Date range for viewing
        st.markdown("**Date Range Filter**")
        min_date = df["date"].min().date()
        max_date = df["date"].max().date()

        date_range = st.date_input(
            "Filter Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="view_date_range",
        )

        if len(date_range) == 2:
            start_date, end_date = date_range
        else:
            start_date, end_date = min_date, max_date

        st.markdown("---")

        # ADTV window selection
        st.subheader("⚙️ Settings")
        adtv_windows = [col.replace("adtv_", "") for col in df.columns if col.startswith("adtv_")]
        if adtv_windows:
            primary_window = st.selectbox(
                "Primary ADTV Window",
                options=adtv_windows,
                index=0,
                help="Select the ADTV window for main analysis",
                key="primary_window",
            )
        else:
            primary_window = "20"

        show_qc_flags = st.checkbox("Show QC Flags", value=True, key="show_qc")

    # Filter data
    filtered_df = df[
        (df["ticker"].isin(selected_tickers)) &
        (df["date"].dt.date >= start_date) &
        (df["date"].dt.date <= end_date)
    ].copy()

    if filtered_df.empty:
        st.warning("No data matches the selected filters.")
        return

    # =========================================================================
    # Main Content
    # =========================================================================

    # Header
    st.title("📈 ADTV Pipeline Dashboard")
    st.markdown(f"**Run:** `{active_run_dir.name}` | **Tickers:** {len(selected_tickers)} | **Date Range:** {start_date} to {end_date}")

    # =========================================================================
    # Key Metrics Row
    # =========================================================================
    st.markdown("---")
    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            "Total Records",
            f"{len(filtered_df):,}",
            delta=None
        )

    with col2:
        avg_volume = filtered_df["volume"].mean()
        st.metric(
            "Avg Daily Volume",
            format_volume(avg_volume),
        )

    with col3:
        adtv_col = f"adtv_{primary_window}"
        if adtv_col in filtered_df.columns:
            latest_adtv = filtered_df.groupby("ticker")[adtv_col].last().mean()
            st.metric(
                f"Avg ADTV-{primary_window}",
                format_volume(latest_adtv),
            )
        else:
            st.metric(f"Avg ADTV-{primary_window}", "N/A")

    with col4:
        if "qc_has_issue" in filtered_df.columns:
            qc_pct = (filtered_df["qc_has_issue"].sum() / len(filtered_df)) * 100
            st.metric(
                "QC Issues",
                f"{qc_pct:.1f}%",
                delta=f"{filtered_df['qc_has_issue'].sum()} flags",
                delta_color="inverse"
            )
        else:
            st.metric("QC Issues", "N/A")

    with col5:
        date_span = (filtered_df["date"].max() - filtered_df["date"].min()).days
        st.metric(
            "Date Span",
            f"{date_span} days",
        )

    # =========================================================================
    # Tabs for different views
    # =========================================================================
    tab1, tab2, tab3, tab4 = st.tabs(["📈 ADTV Analysis", "🔍 QC Analysis", "📊 Volume Analysis", "📋 Data Explorer"])

    # =========================================================================
    # Tab 1: ADTV Analysis
    # =========================================================================
    with tab1:
        st.subheader("ADTV Time Series")

        if PLOTLY_AVAILABLE:
            # Interactive Plotly chart
            fig = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.1,
                row_heights=[0.7, 0.3],
                subplot_titles=("Volume & ADTV", "ADTV Momentum Ratio")
            )

            colors = px.colors.qualitative.Set1

            for i, ticker in enumerate(selected_tickers):
                ticker_data = filtered_df[filtered_df["ticker"] == ticker].sort_values("date")
                color = colors[i % len(colors)]

                # Volume bars
                fig.add_trace(
                    go.Bar(
                        x=ticker_data["date"],
                        y=ticker_data["volume"],
                        name=f"{ticker} Volume",
                        marker_color=color,
                        opacity=0.3,
                        showlegend=True,
                    ),
                    row=1, col=1
                )

                # ADTV lines
                for window in adtv_windows[:2]:  # Show first two windows
                    adtv_col = f"adtv_{window}"
                    if adtv_col in ticker_data.columns:
                        fig.add_trace(
                            go.Scatter(
                                x=ticker_data["date"],
                                y=ticker_data[adtv_col],
                                name=f"{ticker} ADTV-{window}",
                                line=dict(width=2),
                                showlegend=True,
                            ),
                            row=1, col=1
                        )

                # ADTV ratio (if both windows available)
                if len(adtv_windows) >= 2:
                    col1_name = f"adtv_{adtv_windows[0]}"
                    col2_name = f"adtv_{adtv_windows[1]}"
                    if col1_name in ticker_data.columns and col2_name in ticker_data.columns:
                        ratio = ticker_data[col1_name] / ticker_data[col2_name]
                        fig.add_trace(
                            go.Scatter(
                                x=ticker_data["date"],
                                y=ratio,
                                name=f"{ticker} Ratio",
                                line=dict(width=1.5),
                            ),
                            row=2, col=1
                        )

            # Add ratio = 1 reference line
            fig.add_hline(y=1, line_dash="dash", line_color="gray", row=2, col=1)

            fig.update_layout(
                height=600,
                legend=dict(orientation="h", yanchor="bottom", y=1.02),
                hovermode="x unified",
            )
            fig.update_yaxes(title_text="Volume / ADTV", row=1, col=1)
            fig.update_yaxes(title_text="Ratio", row=2, col=1)

            st.plotly_chart(fig, use_container_width=True)

        else:
            # Fallback to matplotlib
            st.line_chart(
                filtered_df.pivot(index="date", columns="ticker", values=f"adtv_{primary_window}")
            )

        # Latest ADTV comparison
        st.subheader("Latest ADTV by Ticker")

        latest_data = filtered_df.sort_values("date").groupby("ticker").last().reset_index()

        if PLOTLY_AVAILABLE:
            adtv_cols = [f"adtv_{w}" for w in adtv_windows if f"adtv_{w}" in latest_data.columns]

            if adtv_cols:
                fig = go.Figure()
                for col in adtv_cols:
                    fig.add_trace(go.Bar(
                        x=latest_data["ticker"],
                        y=latest_data[col],
                        name=col.replace("adtv_", "ADTV-"),
                    ))

                fig.update_layout(
                    barmode="group",
                    height=400,
                    yaxis_title="ADTV",
                    xaxis_title="Ticker",
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.bar_chart(latest_data.set_index("ticker")[[f"adtv_{w}" for w in adtv_windows if f"adtv_{w}" in latest_data.columns]])

    # =========================================================================
    # Tab 2: QC Analysis
    # =========================================================================
    with tab2:
        st.subheader("Quality Control Analysis")

        qc_columns = [col for col in filtered_df.columns if col.startswith("qc_") and col != "qc_has_issue"]

        if not qc_columns and "qc_has_issue" not in filtered_df.columns:
            st.info("No QC data available in this run.")
        else:
            # QC summary metrics
            qc_col1, qc_col2, qc_col3 = st.columns(3)

            with qc_col1:
                if "qc_missing_volume" in filtered_df.columns:
                    missing_count = filtered_df["qc_missing_volume"].sum()
                    missing_pct = (missing_count / len(filtered_df)) * 100
                    st.metric("Missing Volume", f"{missing_count:,}", f"{missing_pct:.2f}%")

            with qc_col2:
                if "qc_zero_volume" in filtered_df.columns:
                    zero_count = filtered_df["qc_zero_volume"].sum()
                    zero_pct = (zero_count / len(filtered_df)) * 100
                    st.metric("Zero Volume", f"{zero_count:,}", f"{zero_pct:.2f}%")

            with qc_col3:
                if "qc_spike" in filtered_df.columns:
                    spike_count = filtered_df["qc_spike"].sum()
                    spike_pct = (spike_count / len(filtered_df)) * 100
                    st.metric("Volume Spikes", f"{spike_count:,}", f"{spike_pct:.2f}%")

            # QC by ticker chart
            st.markdown("---")
            st.subheader("QC Flags by Ticker")

            if qc_columns:
                qc_by_ticker = filtered_df.groupby("ticker")[qc_columns].sum().reset_index()

                if PLOTLY_AVAILABLE:
                    fig = go.Figure()
                    for col in qc_columns:
                        fig.add_trace(go.Bar(
                            x=qc_by_ticker["ticker"],
                            y=qc_by_ticker[col],
                            name=col.replace("qc_", "").replace("_", " ").title(),
                        ))

                    fig.update_layout(
                        barmode="group",
                        height=400,
                        yaxis_title="Number of Flags",
                        xaxis_title="Ticker",
                    )
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.bar_chart(qc_by_ticker.set_index("ticker")[qc_columns])

            # QC timeline
            st.markdown("---")
            st.subheader("QC Flags Timeline")

            if "qc_has_issue" in filtered_df.columns and show_qc_flags:
                flagged_data = filtered_df[filtered_df["qc_has_issue"]].copy()

                if not flagged_data.empty:
                    if PLOTLY_AVAILABLE:
                        fig = px.scatter(
                            flagged_data,
                            x="date",
                            y="ticker",
                            color="ticker",
                            size="volume",
                            hover_data=qc_columns,
                            title="Flagged Data Points",
                        )
                        fig.update_layout(height=300)
                        st.plotly_chart(fig, use_container_width=True)
                    else:
                        st.dataframe(flagged_data[["date", "ticker", "volume"] + qc_columns].head(100))
                else:
                    st.success("No QC issues found in the selected data!")

    # =========================================================================
    # Tab 3: Volume Analysis
    # =========================================================================
    with tab3:
        st.subheader("Volume Distribution Analysis")

        vol_col1, vol_col2 = st.columns(2)

        with vol_col1:
            st.markdown("#### Volume Histogram")
            if PLOTLY_AVAILABLE:
                fig = px.histogram(
                    filtered_df,
                    x="volume",
                    color="ticker",
                    nbins=50,
                    title="Volume Distribution by Ticker",
                    marginal="box",
                )
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.bar_chart(filtered_df.groupby("ticker")["volume"].mean())

        with vol_col2:
            st.markdown("#### Volume Statistics")

            vol_stats = filtered_df.groupby("ticker")["volume"].agg([
                "mean", "median", "std", "min", "max"
            ]).reset_index()
            vol_stats.columns = ["Ticker", "Mean", "Median", "Std Dev", "Min", "Max"]

            # Format numbers
            for col in ["Mean", "Median", "Std Dev", "Min", "Max"]:
                vol_stats[col] = vol_stats[col].apply(format_volume)

            st.dataframe(vol_stats, use_container_width=True, hide_index=True)

        # Volume heatmap
        st.markdown("---")
        st.subheader("Volume Heatmap")

        if PLOTLY_AVAILABLE:
            # Pivot for heatmap
            heatmap_data = filtered_df.pivot_table(
                index=filtered_df["date"].dt.strftime("%Y-%m"),
                columns="ticker",
                values="volume",
                aggfunc="mean"
            )

            fig = px.imshow(
                heatmap_data.T,
                labels=dict(x="Month", y="Ticker", color="Avg Volume"),
                title="Average Daily Volume by Month",
                color_continuous_scale="Blues",
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)

    # =========================================================================
    # Tab 4: Data Explorer
    # =========================================================================
    with tab4:
        st.subheader("Data Explorer")

        # Column selector
        all_columns = filtered_df.columns.tolist()
        default_cols = ["date", "ticker", "volume", f"adtv_{primary_window}"]
        if "qc_has_issue" in all_columns:
            default_cols.append("qc_has_issue")

        selected_columns = st.multiselect(
            "Select Columns to Display",
            options=all_columns,
            default=[c for c in default_cols if c in all_columns],
            key="explorer_columns",
        )

        # Search/filter
        exp_col1, exp_col2 = st.columns(2)
        with exp_col1:
            ticker_filter = st.selectbox("Filter by Ticker", ["All"] + selected_tickers, key="explorer_ticker")
        with exp_col2:
            qc_filter = st.selectbox("Filter by QC Status", ["All", "Clean Only", "Flagged Only"], key="explorer_qc")

        # Apply filters
        display_df = filtered_df.copy()
        if ticker_filter != "All":
            display_df = display_df[display_df["ticker"] == ticker_filter]
        if qc_filter == "Clean Only" and "qc_has_issue" in display_df.columns:
            display_df = display_df[~display_df["qc_has_issue"]]
        elif qc_filter == "Flagged Only" and "qc_has_issue" in display_df.columns:
            display_df = display_df[display_df["qc_has_issue"]]

        # Display
        if selected_columns:
            st.dataframe(
                display_df[selected_columns].sort_values(["ticker", "date"], ascending=[True, False]),
                use_container_width=True,
                height=500,
            )

        # Download button
        csv_data = display_df.to_csv(index=False)
        st.download_button(
            label="📥 Download Filtered Data as CSV",
            data=csv_data,
            file_name=f"adtv_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
        )

    # =========================================================================
    # Footer
    # =========================================================================
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: gray;'>"
        "ADTV Pipeline Dashboard | Built with Streamlit | "
        "<a href='#' onclick='window.scrollTo(0,0)'>Back to top</a>"
        "</div>",
        unsafe_allow_html=True
    )


def run_dashboard(run_dir: str):
    """Entry point for running the dashboard.

    Args:
        run_dir: Path to the pipeline run directory
    """
    check_streamlit()
    create_dashboard(Path(run_dir))


# Main entry point when running directly with streamlit
if __name__ == "__main__":
    if STREAMLIT_AVAILABLE:
        # Parse command line arguments
        parser = argparse.ArgumentParser(description="ADTV Pipeline Dashboard")
        parser.add_argument("--run-dir", type=str, required=True, help="Path to pipeline run directory")
        args, _ = parser.parse_known_args()

        create_dashboard(Path(args.run_dir))
    else:
        print("Streamlit is not installed. Install with: pip install streamlit plotly")
        sys.exit(1)
