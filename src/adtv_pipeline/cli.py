"""ADTV Pipeline CLI interface.

Provides a command-line interface for running the pipeline and
querying results using Typer.

Commands:
    run              Run the full pipeline
    validate-config  Validate a configuration file
    query            Query pipeline outputs with DuckDB
    list-runs        List previous pipeline runs
    compare-runs     Compare two runs for reproducibility
    plot             Generate visualizations from pipeline outputs
"""

import sys
from pathlib import Path
from typing import Optional, List

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from adtv_pipeline.config import load_config, validate_config
from adtv_pipeline.pipeline import ADTVPipeline
from adtv_pipeline.storage import DuckDBInterface
from adtv_pipeline.utils import setup_logging

# Create Typer app
app = typer.Typer(
    name="adtv",
    help="ADTV Production Pipeline - Config-driven volume analytics",
    add_completion=False,
    no_args_is_help=True,
)

# Rich console for formatted output
console = Console()


@app.command()
def run(
    config_path: Path = typer.Argument(
        ...,
        help="Path to pipeline configuration YAML file",
        exists=True,
    ),
    log_level: str = typer.Option(
        "INFO",
        "--log-level",
        "-l",
        help="Logging level (DEBUG, INFO, WARNING, ERROR)",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Validate config and show what would be done, without running",
    ),
):
    """Run the full ADTV pipeline: fetch → QC → compute → store.

    Example:
        adtv run config.yaml
        adtv run config.yaml --log-level DEBUG
    """
    try:
        # Load and validate config
        config = load_config(config_path)
    except Exception as e:
        console.print(f"[red]Error loading config:[/red] {e}")
        raise typer.Exit(1)

    if dry_run:
        console.print(Panel.fit(
            f"[bold]Dry Run Mode[/bold]\n\n"
            f"Pipeline: {config.pipeline.name}\n"
            f"Tickers: {len(config.universe.tickers)} ({', '.join(config.universe.tickers[:5])}...)\n"
            f"Date range: {config.date_range.start_date} to {config.date_range.end_date}\n"
            f"Windows: {config.adtv.rolling_windows}\n"
            f"Source: {config.data_source.primary}\n"
            f"Output: {config.output.base_path}",
            title="Configuration Valid",
            border_style="green",
        ))
        return

    # Setup logging
    effective_level = config.logging.level if log_level == "INFO" else log_level
    setup_logging(
        level=effective_level,
        log_to_file=config.logging.log_to_file,
        log_dir=Path(config.output.base_path),
    )

    # Run pipeline
    pipeline = ADTVPipeline(config)
    result = pipeline.run(config_path=config_path)

    # Display results
    if result.success:
        console.print()
        console.print(Panel.fit(
            f"[bold green]Pipeline completed successfully[/bold green]\n\n"
            f"Run directory: {result.run_dir}\n"
            f"Total time: {result.metrics.get('total_time_seconds', 'N/A')}s\n"
            f"Rows processed: {result.metrics.get('rows_fetched', 'N/A')}\n"
            f"Tickers: {result.metrics.get('tickers_processed', 'N/A')}\n"
            f"QC issues: {result.metrics.get('qc_issues_flagged', 'N/A')}",
            title="Success",
            border_style="green",
        ))
    else:
        console.print()
        console.print(Panel.fit(
            f"[bold red]Pipeline failed[/bold red]\n\n"
            f"Error: {result.error}\n"
            f"Run directory: {result.run_dir}",
            title="Error",
            border_style="red",
        ))
        raise typer.Exit(1)


@app.command("validate-config")
def validate_config_cmd(
    config_path: Path = typer.Argument(
        ...,
        help="Path to configuration file to validate",
        exists=True,
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Show detailed configuration",
    ),
):
    """Validate a configuration file without running the pipeline.

    Example:
        adtv validate-config config.yaml
        adtv validate-config config.yaml --verbose
    """
    is_valid, message = validate_config(config_path)

    if is_valid:
        console.print(f"[green]✓ {message}[/green]")

        if verbose:
            config = load_config(config_path)

            table = Table(title="Configuration Details")
            table.add_column("Setting", style="cyan")
            table.add_column("Value")

            table.add_row("Pipeline Name", config.pipeline.name)
            table.add_row("Tickers", str(len(config.universe.tickers)))
            table.add_row("Ticker List", ", ".join(config.universe.tickers[:10]) +
                         ("..." if len(config.universe.tickers) > 10 else ""))
            table.add_row("Start Date", str(config.date_range.start_date))
            table.add_row("End Date", str(config.date_range.end_date))
            table.add_row("ADTV Windows", str(config.adtv.rolling_windows))
            table.add_row("Min Periods", str(config.adtv.min_periods))
            table.add_row("Data Source", config.data_source.primary)
            table.add_row("Output Path", config.output.base_path)
            table.add_row("Compression", config.output.compression)
            table.add_row("QC: Missing Volume", str(config.qc.checks.missing_volume))
            table.add_row("QC: Zero Volume", str(config.qc.checks.zero_volume))
            table.add_row("QC: Spike Detection", str(config.qc.checks.spike_detection))
            table.add_row("Remediation: Missing", config.qc.remediation.missing_volume)
            table.add_row("Remediation: Zero", config.qc.remediation.zero_volume)
            table.add_row("Remediation: Spike", config.qc.remediation.spike)

            console.print(table)
    else:
        console.print(f"[red]✗ {message}[/red]")
        raise typer.Exit(1)


@app.command()
def query(
    run_dir: Path = typer.Argument(
        ...,
        help="Path to pipeline run directory",
        exists=True,
    ),
    sql: Optional[str] = typer.Option(
        None,
        "--sql",
        "-s",
        help="SQL query to execute",
    ),
    ticker: Optional[str] = typer.Option(
        None,
        "--ticker",
        "-t",
        help="Get ADTV for a specific ticker",
    ),
    latest: bool = typer.Option(
        False,
        "--latest",
        help="Show latest ADTV for all tickers",
    ),
    qc_summary: bool = typer.Option(
        False,
        "--qc-summary",
        help="Show QC summary by ticker",
    ),
    limit: int = typer.Option(
        20,
        "--limit",
        "-n",
        help="Limit number of rows displayed",
    ),
):
    """Query pipeline outputs using DuckDB SQL.

    Examples:
        adtv query outputs/run_xxx --latest
        adtv query outputs/run_xxx --ticker AAPL
        adtv query outputs/run_xxx --qc-summary
        adtv query outputs/run_xxx --sql "SELECT * FROM adtv_timeseries LIMIT 10"
    """
    try:
        db = DuckDBInterface(run_dir)
    except Exception as e:
        console.print(f"[red]Error opening database:[/red] {e}")
        raise typer.Exit(1)

    try:
        if sql:
            result = db.query(sql)
            _print_dataframe_table(result, "Query Results", limit)

        elif ticker:
            result = db.get_adtv_by_ticker(ticker.upper())
            _print_dataframe_table(result, f"ADTV for {ticker.upper()}", limit)

        elif latest:
            result = db.get_latest_adtv()
            _print_dataframe_table(result, "Latest ADTV Values", limit)

        elif qc_summary:
            result = db.get_qc_summary()
            _print_dataframe_table(result, "QC Summary by Ticker", limit)

        else:
            # Show help
            tables = db.get_tables()
            stats = db.get_statistics()

            console.print(Panel.fit(
                f"[bold]Available Tables:[/bold]\n" +
                "\n".join(f"  • {t}" for t in tables) +
                f"\n\n[bold]Statistics:[/bold]\n" +
                f"  Rows: {stats.get('adtv_timeseries_rows', 'N/A')}\n" +
                f"  Tickers: {stats.get('num_tickers', 'N/A')}\n" +
                f"  Date range: {stats.get('date_range', {}).get('start', 'N/A')} to "
                f"{stats.get('date_range', {}).get('end', 'N/A')}\n\n"
                "[bold]Example queries:[/bold]\n"
                "  adtv query . --latest\n"
                "  adtv query . --ticker AAPL\n"
                "  adtv query . --qc-summary\n"
                "  adtv query . --sql \"SELECT * FROM adtv_timeseries LIMIT 10\"",
                title=f"Database: {run_dir.name}",
                border_style="blue",
            ))

    finally:
        db.close()


@app.command("list-runs")
def list_runs(
    output_dir: Path = typer.Option(
        Path("./outputs"),
        "--output-dir",
        "-o",
        help="Base output directory to search",
    ),
    limit: int = typer.Option(
        10,
        "--limit",
        "-n",
        help="Number of runs to show",
    ),
):
    """List previous pipeline runs.

    Example:
        adtv list-runs
        adtv list-runs --output-dir ./my_outputs --limit 20
    """
    if not output_dir.exists():
        console.print(f"[yellow]Output directory does not exist:[/yellow] {output_dir}")
        return

    # Find run directories
    runs = sorted(output_dir.glob("run_*"), key=lambda p: p.name, reverse=True)

    if not runs:
        console.print("[yellow]No pipeline runs found.[/yellow]")
        return

    table = Table(title=f"Pipeline Runs in {output_dir}")
    table.add_column("Run Directory", style="cyan")
    table.add_column("Files")
    table.add_column("Size (MB)", justify="right")
    table.add_column("Has Manifest", justify="center")

    for run_dir in runs[:limit]:
        parquet_files = list(run_dir.glob("*.parquet"))
        manifest_exists = (run_dir / "run_manifest.json").exists()

        # Calculate total size
        total_size = sum(f.stat().st_size for f in run_dir.iterdir() if f.is_file())
        size_mb = total_size / (1024 * 1024)

        table.add_row(
            run_dir.name,
            str(len(parquet_files)),
            f"{size_mb:.2f}",
            "✓" if manifest_exists else "✗",
        )

    console.print(table)

    if len(runs) > limit:
        console.print(f"\n[dim]Showing {limit} of {len(runs)} runs. Use --limit to see more.[/dim]")


@app.command("compare-runs")
def compare_runs(
    run1: Path = typer.Argument(..., help="First run directory", exists=True),
    run2: Path = typer.Argument(..., help="Second run directory", exists=True),
):
    """Compare two pipeline runs for reproducibility.

    Example:
        adtv compare-runs outputs/run_1 outputs/run_2
    """
    from adtv_pipeline.utils import RunManifest, verify_reproducibility

    manifest1_path = run1 / "run_manifest.json"
    manifest2_path = run2 / "run_manifest.json"

    if not manifest1_path.exists():
        console.print(f"[red]Manifest not found:[/red] {manifest1_path}")
        raise typer.Exit(1)

    if not manifest2_path.exists():
        console.print(f"[red]Manifest not found:[/red] {manifest2_path}")
        raise typer.Exit(1)

    m1 = RunManifest.load(manifest1_path)
    m2 = RunManifest.load(manifest2_path)

    result = verify_reproducibility(m1, m2)

    # Display results
    table = Table(title="Reproducibility Comparison")
    table.add_column("Check", style="cyan")
    table.add_column("Result")
    table.add_column("Details")

    # Config match
    config_status = "[green]✓ Match[/green]" if result["config_match"] else "[red]✗ Mismatch[/red]"
    table.add_row("Config Hash", config_status, "")

    # Output matches
    for output_name, matches in result.get("output_matches", {}).items():
        status = "[green]✓ Match[/green]" if matches else "[red]✗ Mismatch[/red]"
        table.add_row(f"Output: {output_name}", status, "")

    console.print(table)

    # Overall result
    if result["is_reproducible"]:
        console.print("\n[bold green]✓ Runs are reproducible![/bold green]")
    else:
        console.print("\n[bold red]✗ Runs are NOT reproducible[/bold red]")
        if result.get("mismatched_outputs"):
            console.print(f"  Mismatched outputs: {result['mismatched_outputs']}")


def _print_dataframe_table(df, title: str, limit: int = 20):
    """Print a DataFrame as a rich table."""
    if df.empty:
        console.print(f"[yellow]No data found for: {title}[/yellow]")
        return

    table = Table(title=title)

    # Add columns
    for col in df.columns:
        table.add_column(str(col))

    # Add rows (limited)
    for _, row in df.head(limit).iterrows():
        table.add_row(*[_format_value(v) for v in row])

    console.print(table)

    if len(df) > limit:
        console.print(f"\n[dim]Showing {limit} of {len(df)} rows. Use --limit to see more.[/dim]")


def _format_value(value) -> str:
    """Format a value for display."""
    if value is None:
        return "[dim]null[/dim]"
    if isinstance(value, float):
        if value != value:  # NaN check
            return "[dim]NaN[/dim]"
        return f"{value:,.2f}"
    if isinstance(value, bool):
        return "[green]✓[/green]" if value else "[red]✗[/red]"
    return str(value)


# =============================================================================
# Visualization Commands
# =============================================================================

@app.command()
def plot(
    run_dir: Path = typer.Argument(
        ...,
        help="Path to pipeline run directory",
        exists=True,
    ),
    chart_type: str = typer.Option(
        "dashboard",
        "--type",
        "-t",
        help="Chart type: dashboard, ticker, qc, volume, comparison",
    ),
    ticker: Optional[str] = typer.Option(
        None,
        "--ticker",
        "-s",
        help="Ticker symbol (required for 'ticker' chart type)",
    ),
    tickers: Optional[str] = typer.Option(
        None,
        "--tickers",
        help="Comma-separated list of tickers for comparison",
    ),
    window: int = typer.Option(
        20,
        "--window",
        "-w",
        help="ADTV window for comparison chart (20 or 60)",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file path (PNG/PDF/SVG). If not specified, saves to run_dir/charts/",
    ),
    show: bool = typer.Option(
        False,
        "--show",
        help="Display chart interactively (requires GUI support)",
    ),
):
    """Generate visualizations from pipeline outputs.

    Chart Types:
      dashboard  - Comprehensive 4-panel dashboard (default)
      ticker     - Detailed analysis for a single ticker (requires --ticker)
      qc         - QC summary bar chart by ticker
      volume     - Volume distribution histogram
      comparison - ADTV comparison across tickers

    Examples:
        adtv plot outputs/run_xxx                           # Dashboard
        adtv plot outputs/run_xxx --type ticker -s AAPL     # Single ticker
        adtv plot outputs/run_xxx --type qc                 # QC summary
        adtv plot outputs/run_xxx --type comparison --tickers AAPL,MSFT,GOOGL
        adtv plot outputs/run_xxx --type dashboard -o dashboard.png
    """
    try:
        from adtv_pipeline.visualization import ADTVVisualizer
    except ImportError as e:
        console.print(f"[red]Visualization requires matplotlib:[/red] {e}")
        console.print("Install with: pip install matplotlib")
        raise typer.Exit(1)

    # Load visualizer from run directory
    try:
        viz = ADTVVisualizer.from_run_dir(run_dir)
    except FileNotFoundError as e:
        console.print(f"[red]Error loading data:[/red] {e}")
        raise typer.Exit(1)

    # Determine output path
    if output is None and not show:
        charts_dir = run_dir / "charts"
        charts_dir.mkdir(exist_ok=True)
        output = charts_dir / f"{chart_type}.png"

    output_path = output if not show else None

    # Generate the requested chart
    chart_type = chart_type.lower()

    try:
        if chart_type == "dashboard":
            viz.create_dashboard(output_path=output_path)
            console.print(f"[green]✓ Dashboard saved to:[/green] {output_path}")

        elif chart_type == "ticker":
            if not ticker:
                console.print("[red]Error:[/red] --ticker is required for 'ticker' chart type")
                console.print(f"Available tickers: {', '.join(viz.get_tickers())}")
                raise typer.Exit(1)
            viz.plot_ticker(ticker.upper(), output_path=output_path)
            console.print(f"[green]✓ Ticker chart saved to:[/green] {output_path}")

        elif chart_type == "qc":
            viz.plot_qc_summary(output_path=output_path)
            console.print(f"[green]✓ QC summary chart saved to:[/green] {output_path}")

        elif chart_type == "volume":
            viz.plot_volume_distribution(ticker=ticker, output_path=output_path)
            console.print(f"[green]✓ Volume distribution chart saved to:[/green] {output_path}")

        elif chart_type == "comparison":
            ticker_list = tickers.split(",") if tickers else None
            viz.plot_adtv_comparison(tickers=ticker_list, window=window, output_path=output_path)
            console.print(f"[green]✓ ADTV comparison chart saved to:[/green] {output_path}")

        else:
            console.print(f"[red]Unknown chart type:[/red] {chart_type}")
            console.print("Available types: dashboard, ticker, qc, volume, comparison")
            raise typer.Exit(1)

    except ValueError as e:
        console.print(f"[red]Error generating chart:[/red] {e}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Unexpected error:[/red] {e}")
        raise typer.Exit(1)


@app.command("plot-all")
def plot_all(
    run_dir: Path = typer.Argument(
        ...,
        help="Path to pipeline run directory",
        exists=True,
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output-dir",
        "-o",
        help="Output directory for charts (default: run_dir/charts/)",
    ),
):
    """Generate all standard visualizations for a pipeline run.

    Creates:
      - dashboard.png      - Comprehensive overview
      - qc_summary.png     - QC flags by ticker
      - volume_dist.png    - Volume distribution
      - adtv_comparison.png - ADTV comparison across tickers
      - ticker_*.png       - Detailed chart for each ticker

    Example:
        adtv plot-all outputs/run_xxx
        adtv plot-all outputs/run_xxx -o ./my_charts
    """
    try:
        from adtv_pipeline.visualization import ADTVVisualizer
    except ImportError as e:
        console.print(f"[red]Visualization requires matplotlib:[/red] {e}")
        console.print("Install with: pip install matplotlib")
        raise typer.Exit(1)

    # Load visualizer
    try:
        viz = ADTVVisualizer.from_run_dir(run_dir)
    except FileNotFoundError as e:
        console.print(f"[red]Error loading data:[/red] {e}")
        raise typer.Exit(1)

    # Setup output directory
    charts_dir = output_dir or (run_dir / "charts")
    charts_dir.mkdir(exist_ok=True)

    console.print(f"[bold]Generating visualizations...[/bold]")
    console.print(f"Output directory: {charts_dir}")
    console.print()

    # Track results
    generated = []
    failed = []

    # 1. Dashboard
    try:
        viz.create_dashboard(output_path=charts_dir / "dashboard.png")
        generated.append("dashboard.png")
    except Exception as e:
        failed.append(("dashboard.png", str(e)))

    # 2. QC Summary
    try:
        viz.plot_qc_summary(output_path=charts_dir / "qc_summary.png")
        generated.append("qc_summary.png")
    except Exception as e:
        failed.append(("qc_summary.png", str(e)))

    # 3. Volume Distribution
    try:
        viz.plot_volume_distribution(output_path=charts_dir / "volume_dist.png")
        generated.append("volume_dist.png")
    except Exception as e:
        failed.append(("volume_dist.png", str(e)))

    # 4. ADTV Comparison
    try:
        viz.plot_adtv_comparison(output_path=charts_dir / "adtv_comparison.png")
        generated.append("adtv_comparison.png")
    except Exception as e:
        failed.append(("adtv_comparison.png", str(e)))

    # 5. Individual ticker charts
    for ticker in viz.get_tickers():
        try:
            viz.plot_ticker(ticker, output_path=charts_dir / f"ticker_{ticker}.png")
            generated.append(f"ticker_{ticker}.png")
        except Exception as e:
            failed.append((f"ticker_{ticker}.png", str(e)))

    # Report results
    console.print()
    if generated:
        console.print(f"[green]✓ Generated {len(generated)} charts:[/green]")
        for chart in generated:
            console.print(f"  • {chart}")

    if failed:
        console.print(f"\n[yellow]⚠ Failed to generate {len(failed)} charts:[/yellow]")
        for chart, error in failed:
            console.print(f"  • {chart}: {error}")

    console.print(f"\n[bold]Charts saved to:[/bold] {charts_dir}")


@app.command()
def dashboard(
    run_dir: Path = typer.Argument(
        ...,
        help="Path to pipeline run directory",
        exists=True,
    ),
    port: int = typer.Option(
        8501,
        "--port",
        "-p",
        help="Port for the Streamlit server",
    ),
    browser: bool = typer.Option(
        True,
        "--browser/--no-browser",
        help="Open browser automatically",
    ),
):
    """Launch an interactive Streamlit dashboard for exploring pipeline outputs.

    The dashboard provides:
      - Interactive ADTV time series charts
      - QC analysis with filtering
      - Volume distribution analysis
      - Data explorer with export

    Requires: pip install streamlit plotly

    Examples:
        adtv dashboard outputs/run_xxx
        adtv dashboard outputs/run_xxx --port 8080
        adtv dashboard outputs/run_xxx --no-browser
    """
    import subprocess
    import shutil

    # Check if streamlit is installed
    if shutil.which("streamlit") is None:
        console.print("[red]Streamlit is not installed.[/red]")
        console.print("Install with: [cyan]pip install streamlit plotly[/cyan]")
        raise typer.Exit(1)

    # Get path to dashboard module
    dashboard_path = Path(__file__).parent / "visualization" / "dashboard.py"

    if not dashboard_path.exists():
        console.print(f"[red]Dashboard module not found:[/red] {dashboard_path}")
        raise typer.Exit(1)

    # Build streamlit command
    cmd = [
        "streamlit", "run",
        str(dashboard_path),
        "--server.port", str(port),
        "--server.headless", str(not browser).lower(),
        "--",
        "--run-dir", str(run_dir.absolute()),
    ]

    console.print(f"[bold]Launching ADTV Dashboard...[/bold]")
    console.print(f"Run directory: {run_dir}")
    console.print(f"URL: [cyan]http://localhost:{port}[/cyan]")
    console.print()
    console.print("[dim]Press Ctrl+C to stop the server[/dim]")
    console.print()

    try:
        # Run streamlit
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        console.print(f"[red]Error running dashboard:[/red] {e}")
        raise typer.Exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]Dashboard stopped.[/yellow]")


# Entry point
if __name__ == "__main__":
    app()
