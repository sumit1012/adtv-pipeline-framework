"""ADTV Visualization Charts.

Provides comprehensive visualization capabilities for ADTV analysis:
- Time series plots with ADTV overlays
- QC flag visualization
- Volume distribution analysis
- Multi-ticker comparison dashboards
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Union, List

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# Lazy import matplotlib to avoid startup penalty
_plt = None
_mpl = None


def _get_matplotlib():
    """Lazy load matplotlib."""
    global _plt, _mpl
    if _plt is None:
        try:
            import matplotlib
            matplotlib.use('Agg')  # Non-interactive backend for file output
            import matplotlib.pyplot as plt
            import matplotlib.dates as mdates
            _plt = plt
            _mpl = matplotlib
        except ImportError:
            raise ImportError(
                "Matplotlib is required for visualization. "
                "Install it with: pip install matplotlib"
            )
    return _plt


def _setup_style():
    """Setup consistent plot styling."""
    plt = _get_matplotlib()

    # Use a clean style
    plt.style.use('seaborn-v0_8-whitegrid')

    # Custom color palette
    colors = {
        'primary': '#2E86AB',      # Blue
        'secondary': '#A23B72',    # Purple
        'success': '#28A745',      # Green
        'warning': '#FFC107',      # Yellow
        'danger': '#DC3545',       # Red
        'volume': '#6C757D',       # Gray
        'adtv_20': '#2E86AB',      # Blue
        'adtv_60': '#E94F37',      # Orange-red
        'qc_flag': '#DC3545',      # Red
    }
    return colors


class ADTVVisualizer:
    """Main visualization class for ADTV analysis.

    Provides methods to create various charts from pipeline output data.

    Usage:
        >>> viz = ADTVVisualizer(df)
        >>> viz.plot_ticker("AAPL", output_path="aapl_chart.png")
        >>> viz.create_dashboard(output_path="dashboard.png")
    """

    def __init__(self, data: pd.DataFrame):
        """Initialize visualizer with ADTV data.

        Args:
            data: DataFrame with columns: ticker, date, volume, adtv_20, adtv_60, qc_*
        """
        self.data = data.copy()
        self.colors = _setup_style()

        # Ensure date is datetime
        if 'date' in self.data.columns:
            self.data['date'] = pd.to_datetime(self.data['date'])

    @classmethod
    def from_parquet(cls, parquet_path: Union[str, Path]) -> 'ADTVVisualizer':
        """Create visualizer from parquet file.

        Args:
            parquet_path: Path to adtv_timeseries.parquet

        Returns:
            ADTVVisualizer instance
        """
        df = pd.read_parquet(parquet_path)
        return cls(df)

    @classmethod
    def from_run_dir(cls, run_dir: Union[str, Path]) -> 'ADTVVisualizer':
        """Create visualizer from a pipeline run directory.

        Args:
            run_dir: Path to run directory (e.g., outputs/run_20240115_143022/)

        Returns:
            ADTVVisualizer instance
        """
        run_dir = Path(run_dir)
        parquet_path = run_dir / "adtv_timeseries.parquet"

        if not parquet_path.exists():
            raise FileNotFoundError(f"ADTV data not found: {parquet_path}")

        return cls.from_parquet(parquet_path)

    def get_tickers(self) -> List[str]:
        """Get list of available tickers."""
        return sorted(self.data['ticker'].unique().tolist())

    def plot_ticker(
        self,
        ticker: str,
        output_path: Optional[Union[str, Path]] = None,
        show_qc: bool = True,
        figsize: tuple = (14, 10),
    ) -> None:
        """Plot ADTV analysis for a single ticker.

        Creates a multi-panel chart showing:
        - Volume bars with ADTV lines
        - QC flags (if enabled)
        - Rolling statistics

        Args:
            ticker: Ticker symbol to plot
            output_path: Path to save figure (if None, displays interactively)
            show_qc: Whether to show QC flag markers
            figsize: Figure size (width, height)
        """
        plt = _get_matplotlib()

        ticker_data = self.data[self.data['ticker'] == ticker.upper()].copy()

        if ticker_data.empty:
            raise ValueError(f"No data found for ticker: {ticker}")

        ticker_data = ticker_data.sort_values('date')

        # Determine subplot layout based on QC columns
        has_qc = 'qc_has_issue' in ticker_data.columns and show_qc
        n_panels = 3 if has_qc else 2

        fig, axes = plt.subplots(n_panels, 1, figsize=figsize, sharex=True)
        fig.suptitle(f'ADTV Analysis: {ticker.upper()}', fontsize=16, fontweight='bold')

        # Panel 1: Volume with ADTV overlay
        ax1 = axes[0]
        self._plot_volume_panel(ax1, ticker_data)

        # Panel 2: ADTV comparison (20D vs 60D)
        ax2 = axes[1]
        self._plot_adtv_panel(ax2, ticker_data)

        # Panel 3: QC flags (if applicable)
        if has_qc:
            ax3 = axes[2]
            self._plot_qc_panel(ax3, ticker_data)

        # Format x-axis
        import matplotlib.dates as mdates
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        axes[-1].xaxis.set_major_locator(mdates.AutoDateLocator())
        plt.xticks(rotation=45)

        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            logger.info(f"Saved ticker chart to: {output_path}")
            plt.close()
        else:
            plt.show()

    def _plot_volume_panel(self, ax, data: pd.DataFrame):
        """Plot volume bars with ADTV overlay."""
        # Volume bars
        ax.bar(data['date'], data['volume'], alpha=0.4, color=self.colors['volume'],
               label='Daily Volume', width=0.8)

        # ADTV lines
        if 'adtv_20' in data.columns:
            ax.plot(data['date'], data['adtv_20'], color=self.colors['adtv_20'],
                   linewidth=2, label='ADTV-20')

        if 'adtv_60' in data.columns:
            ax.plot(data['date'], data['adtv_60'], color=self.colors['adtv_60'],
                   linewidth=2, label='ADTV-60')

        ax.set_ylabel('Volume')
        ax.set_title('Daily Volume with ADTV Overlay')
        ax.legend(loc='upper left')
        ax.yaxis.set_major_formatter(lambda x, p: f'{x/1e6:.1f}M' if x >= 1e6 else f'{x/1e3:.0f}K')
        ax.grid(True, alpha=0.3)

    def _plot_adtv_panel(self, ax, data: pd.DataFrame):
        """Plot ADTV comparison and ratio."""
        if 'adtv_20' in data.columns and 'adtv_60' in data.columns:
            # Plot both ADTV lines
            ax.plot(data['date'], data['adtv_20'], color=self.colors['adtv_20'],
                   linewidth=2, label='ADTV-20')
            ax.plot(data['date'], data['adtv_60'], color=self.colors['adtv_60'],
                   linewidth=2, label='ADTV-60')

            # Fill between to show momentum
            ax.fill_between(
                data['date'],
                data['adtv_20'],
                data['adtv_60'],
                where=data['adtv_20'] > data['adtv_60'],
                alpha=0.3,
                color=self.colors['success'],
                label='20D > 60D (Increasing)'
            )
            ax.fill_between(
                data['date'],
                data['adtv_20'],
                data['adtv_60'],
                where=data['adtv_20'] <= data['adtv_60'],
                alpha=0.3,
                color=self.colors['danger'],
                label='20D ≤ 60D (Decreasing)'
            )

        ax.set_ylabel('ADTV')
        ax.set_title('ADTV Comparison (20-Day vs 60-Day)')
        ax.legend(loc='upper left')
        ax.yaxis.set_major_formatter(lambda x, p: f'{x/1e6:.1f}M' if x >= 1e6 else f'{x/1e3:.0f}K')
        ax.grid(True, alpha=0.3)

    def _plot_qc_panel(self, ax, data: pd.DataFrame):
        """Plot QC flags timeline."""
        qc_columns = [col for col in data.columns if col.startswith('qc_') and col != 'qc_has_issue']

        if not qc_columns:
            ax.text(0.5, 0.5, 'No QC flags available', ha='center', va='center', transform=ax.transAxes)
            return

        # Create stacked QC visualization
        y_positions = {}
        colors_map = {
            'qc_missing_volume': '#FFC107',  # Yellow
            'qc_zero_volume': '#17A2B8',     # Cyan
            'qc_spike': '#DC3545',            # Red
            'qc_stale': '#6C757D',            # Gray
        }

        for i, col in enumerate(qc_columns):
            y_positions[col] = i
            flagged_dates = data[data[col] == True]['date']

            if not flagged_dates.empty:
                ax.scatter(
                    flagged_dates,
                    [i] * len(flagged_dates),
                    marker='|',
                    s=100,
                    color=colors_map.get(col, self.colors['danger']),
                    label=col.replace('qc_', '').replace('_', ' ').title()
                )

        ax.set_yticks(range(len(qc_columns)))
        ax.set_yticklabels([col.replace('qc_', '').replace('_', ' ').title() for col in qc_columns])
        ax.set_ylabel('QC Check')
        ax.set_title('QC Flags Timeline')
        ax.legend(loc='upper right')
        ax.set_ylim(-0.5, len(qc_columns) - 0.5)
        ax.grid(True, alpha=0.3, axis='x')

    def plot_qc_summary(
        self,
        output_path: Optional[Union[str, Path]] = None,
        figsize: tuple = (12, 8),
    ) -> None:
        """Plot QC summary across all tickers.

        Creates a bar chart showing QC flag counts per ticker.

        Args:
            output_path: Path to save figure
            figsize: Figure size
        """
        plt = _get_matplotlib()

        qc_columns = [col for col in self.data.columns if col.startswith('qc_') and col != 'qc_has_issue']

        if not qc_columns:
            logger.warning("No QC columns found in data")
            return

        # Aggregate QC stats by ticker
        qc_stats = self.data.groupby('ticker')[qc_columns].sum().reset_index()

        fig, ax = plt.subplots(figsize=figsize)

        x = np.arange(len(qc_stats))
        width = 0.8 / len(qc_columns)

        colors_list = ['#FFC107', '#17A2B8', '#DC3545', '#6C757D']

        for i, col in enumerate(qc_columns):
            offset = (i - len(qc_columns) / 2 + 0.5) * width
            ax.bar(
                x + offset,
                qc_stats[col],
                width,
                label=col.replace('qc_', '').replace('_', ' ').title(),
                color=colors_list[i % len(colors_list)]
            )

        ax.set_xlabel('Ticker')
        ax.set_ylabel('Number of Flags')
        ax.set_title('QC Flags Summary by Ticker')
        ax.set_xticks(x)
        ax.set_xticklabels(qc_stats['ticker'])
        ax.legend()
        ax.grid(True, alpha=0.3, axis='y')

        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            logger.info(f"Saved QC summary chart to: {output_path}")
            plt.close()
        else:
            plt.show()

    def plot_volume_distribution(
        self,
        ticker: Optional[str] = None,
        output_path: Optional[Union[str, Path]] = None,
        figsize: tuple = (12, 8),
    ) -> None:
        """Plot volume distribution histogram.

        Args:
            ticker: Specific ticker (None for all tickers)
            output_path: Path to save figure
            figsize: Figure size
        """
        plt = _get_matplotlib()

        if ticker:
            data = self.data[self.data['ticker'] == ticker.upper()]
            title = f'Volume Distribution: {ticker.upper()}'
        else:
            data = self.data
            title = 'Volume Distribution: All Tickers'

        fig, axes = plt.subplots(1, 2, figsize=figsize)

        # Left: Histogram
        ax1 = axes[0]
        volumes = data['volume'].dropna()
        ax1.hist(volumes, bins=50, color=self.colors['primary'], alpha=0.7, edgecolor='white')
        ax1.axvline(volumes.mean(), color=self.colors['danger'], linestyle='--',
                   linewidth=2, label=f'Mean: {volumes.mean()/1e6:.2f}M')
        ax1.axvline(volumes.median(), color=self.colors['success'], linestyle='--',
                   linewidth=2, label=f'Median: {volumes.median()/1e6:.2f}M')
        ax1.set_xlabel('Volume')
        ax1.set_ylabel('Frequency')
        ax1.set_title('Volume Histogram')
        ax1.legend()
        ax1.xaxis.set_major_formatter(lambda x, p: f'{x/1e6:.0f}M' if x >= 1e6 else f'{x/1e3:.0f}K')

        # Right: Log-scale histogram
        ax2 = axes[1]
        log_volumes = np.log10(volumes[volumes > 0])
        ax2.hist(log_volumes, bins=50, color=self.colors['secondary'], alpha=0.7, edgecolor='white')
        ax2.set_xlabel('Log₁₀(Volume)')
        ax2.set_ylabel('Frequency')
        ax2.set_title('Volume Distribution (Log Scale)')

        fig.suptitle(title, fontsize=14, fontweight='bold')
        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            logger.info(f"Saved volume distribution chart to: {output_path}")
            plt.close()
        else:
            plt.show()

    def plot_adtv_comparison(
        self,
        tickers: Optional[List[str]] = None,
        window: int = 20,
        output_path: Optional[Union[str, Path]] = None,
        figsize: tuple = (14, 8),
    ) -> None:
        """Plot ADTV comparison across multiple tickers.

        Args:
            tickers: List of tickers to compare (None for all)
            window: ADTV window to plot (20 or 60)
            output_path: Path to save figure
            figsize: Figure size
        """
        plt = _get_matplotlib()

        adtv_col = f'adtv_{window}'
        if adtv_col not in self.data.columns:
            raise ValueError(f"Column {adtv_col} not found in data")

        if tickers is None:
            tickers = self.get_tickers()
        else:
            tickers = [t.upper() for t in tickers]

        fig, ax = plt.subplots(figsize=figsize)

        colors = plt.cm.tab10(np.linspace(0, 1, len(tickers)))

        for i, ticker in enumerate(tickers):
            ticker_data = self.data[self.data['ticker'] == ticker].sort_values('date')
            if not ticker_data.empty:
                ax.plot(
                    ticker_data['date'],
                    ticker_data[adtv_col],
                    label=ticker,
                    color=colors[i],
                    linewidth=1.5
                )

        ax.set_xlabel('Date')
        ax.set_ylabel(f'ADTV-{window}')
        ax.set_title(f'ADTV-{window} Comparison Across Tickers')
        ax.legend(bbox_to_anchor=(1.02, 1), loc='upper left')
        ax.yaxis.set_major_formatter(lambda x, p: f'{x/1e6:.1f}M' if x >= 1e6 else f'{x/1e3:.0f}K')
        ax.grid(True, alpha=0.3)

        import matplotlib.dates as mdates
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        plt.xticks(rotation=45)

        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            logger.info(f"Saved ADTV comparison chart to: {output_path}")
            plt.close()
        else:
            plt.show()

    def create_dashboard(
        self,
        output_path: Optional[Union[str, Path]] = None,
        figsize: tuple = (16, 12),
    ) -> None:
        """Create a comprehensive dashboard with multiple visualizations.

        Includes:
        - Latest ADTV by ticker (bar chart)
        - QC summary by ticker
        - Volume distribution
        - ADTV trend comparison

        Args:
            output_path: Path to save figure
            figsize: Figure size
        """
        plt = _get_matplotlib()

        fig = plt.figure(figsize=figsize)
        fig.suptitle('ADTV Pipeline Dashboard', fontsize=18, fontweight='bold', y=0.98)

        # Create grid layout
        gs = fig.add_gridspec(2, 2, hspace=0.3, wspace=0.3)

        # Panel 1: Latest ADTV by ticker (top-left)
        ax1 = fig.add_subplot(gs[0, 0])
        self._plot_latest_adtv_bar(ax1)

        # Panel 2: QC Summary (top-right)
        ax2 = fig.add_subplot(gs[0, 1])
        self._plot_qc_pie(ax2)

        # Panel 3: Volume over time (bottom-left)
        ax3 = fig.add_subplot(gs[1, 0])
        self._plot_volume_timeseries(ax3)

        # Panel 4: ADTV ratio analysis (bottom-right)
        ax4 = fig.add_subplot(gs[1, 1])
        self._plot_adtv_ratio(ax4)

        plt.tight_layout(rect=[0, 0, 1, 0.96])

        if output_path:
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            logger.info(f"Saved dashboard to: {output_path}")
            plt.close()
        else:
            plt.show()

    def _plot_latest_adtv_bar(self, ax):
        """Plot latest ADTV values as bar chart."""
        # Get latest values per ticker
        latest = self.data.sort_values('date').groupby('ticker').last().reset_index()

        x = np.arange(len(latest))
        width = 0.35

        if 'adtv_20' in latest.columns:
            ax.bar(x - width/2, latest['adtv_20'], width, label='ADTV-20', color=self.colors['adtv_20'])
        if 'adtv_60' in latest.columns:
            ax.bar(x + width/2, latest['adtv_60'], width, label='ADTV-60', color=self.colors['adtv_60'])

        ax.set_xlabel('Ticker')
        ax.set_ylabel('ADTV')
        ax.set_title('Latest ADTV by Ticker')
        ax.set_xticks(x)
        ax.set_xticklabels(latest['ticker'])
        ax.legend()
        ax.yaxis.set_major_formatter(lambda x, p: f'{x/1e6:.0f}M' if x >= 1e6 else f'{x/1e3:.0f}K')
        ax.grid(True, alpha=0.3, axis='y')

    def _plot_qc_pie(self, ax):
        """Plot QC summary as pie chart."""
        if 'qc_has_issue' not in self.data.columns:
            ax.text(0.5, 0.5, 'No QC data available', ha='center', va='center', transform=ax.transAxes)
            ax.set_title('Data Quality')
            return

        clean = (~self.data['qc_has_issue']).sum()
        flagged = self.data['qc_has_issue'].sum()

        if clean + flagged == 0:
            ax.text(0.5, 0.5, 'No data', ha='center', va='center', transform=ax.transAxes)
            return

        sizes = [clean, flagged]
        labels = [f'Clean\n({clean:,})', f'Flagged\n({flagged:,})']
        colors = [self.colors['success'], self.colors['danger']]
        explode = (0, 0.05)

        ax.pie(sizes, explode=explode, labels=labels, colors=colors, autopct='%1.1f%%',
               shadow=False, startangle=90)
        ax.set_title('Data Quality Overview')

    def _plot_volume_timeseries(self, ax):
        """Plot aggregated volume over time."""
        # Aggregate daily volume across all tickers
        daily_vol = self.data.groupby('date')['volume'].sum().reset_index()
        daily_vol = daily_vol.sort_values('date')

        ax.fill_between(daily_vol['date'], 0, daily_vol['volume'], alpha=0.4, color=self.colors['volume'])
        ax.plot(daily_vol['date'], daily_vol['volume'], color=self.colors['primary'], linewidth=1)

        ax.set_xlabel('Date')
        ax.set_ylabel('Total Volume')
        ax.set_title('Total Universe Volume Over Time')
        ax.yaxis.set_major_formatter(lambda x, p: f'{x/1e9:.1f}B' if x >= 1e9 else f'{x/1e6:.0f}M')
        ax.grid(True, alpha=0.3)

        import matplotlib.dates as mdates
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator())

    def _plot_adtv_ratio(self, ax):
        """Plot ADTV 20/60 ratio distribution."""
        if 'adtv_20' not in self.data.columns or 'adtv_60' not in self.data.columns:
            ax.text(0.5, 0.5, 'Need both ADTV-20 and ADTV-60', ha='center', va='center', transform=ax.transAxes)
            ax.set_title('ADTV Ratio Analysis')
            return

        # Calculate ratio (20-day / 60-day)
        valid_data = self.data[(self.data['adtv_60'] > 0) & (self.data['adtv_20'].notna())].copy()
        valid_data['ratio'] = valid_data['adtv_20'] / valid_data['adtv_60']

        ax.hist(valid_data['ratio'], bins=50, color=self.colors['primary'], alpha=0.7, edgecolor='white')
        ax.axvline(1.0, color=self.colors['danger'], linestyle='--', linewidth=2, label='Ratio = 1.0')
        ax.axvline(valid_data['ratio'].median(), color=self.colors['success'], linestyle='--',
                  linewidth=2, label=f"Median: {valid_data['ratio'].median():.2f}")

        ax.set_xlabel('ADTV-20 / ADTV-60 Ratio')
        ax.set_ylabel('Frequency')
        ax.set_title('ADTV Momentum Ratio Distribution')
        ax.legend()
        ax.grid(True, alpha=0.3)


# Convenience functions for quick plotting

def plot_adtv_timeseries(
    data: pd.DataFrame,
    ticker: str,
    output_path: Optional[Union[str, Path]] = None,
    **kwargs
) -> None:
    """Quick function to plot ADTV timeseries for a ticker.

    Args:
        data: DataFrame with ADTV data
        ticker: Ticker symbol
        output_path: Path to save figure
        **kwargs: Additional arguments passed to ADTVVisualizer.plot_ticker
    """
    viz = ADTVVisualizer(data)
    viz.plot_ticker(ticker, output_path=output_path, **kwargs)


def plot_qc_summary(
    data: pd.DataFrame,
    output_path: Optional[Union[str, Path]] = None,
    **kwargs
) -> None:
    """Quick function to plot QC summary.

    Args:
        data: DataFrame with ADTV and QC data
        output_path: Path to save figure
        **kwargs: Additional arguments
    """
    viz = ADTVVisualizer(data)
    viz.plot_qc_summary(output_path=output_path, **kwargs)


def plot_volume_distribution(
    data: pd.DataFrame,
    ticker: Optional[str] = None,
    output_path: Optional[Union[str, Path]] = None,
    **kwargs
) -> None:
    """Quick function to plot volume distribution.

    Args:
        data: DataFrame with volume data
        ticker: Specific ticker (None for all)
        output_path: Path to save figure
        **kwargs: Additional arguments
    """
    viz = ADTVVisualizer(data)
    viz.plot_volume_distribution(ticker=ticker, output_path=output_path, **kwargs)


def plot_adtv_comparison(
    data: pd.DataFrame,
    tickers: Optional[List[str]] = None,
    window: int = 20,
    output_path: Optional[Union[str, Path]] = None,
    **kwargs
) -> None:
    """Quick function to plot ADTV comparison.

    Args:
        data: DataFrame with ADTV data
        tickers: List of tickers to compare
        window: ADTV window (20 or 60)
        output_path: Path to save figure
        **kwargs: Additional arguments
    """
    viz = ADTVVisualizer(data)
    viz.plot_adtv_comparison(tickers=tickers, window=window, output_path=output_path, **kwargs)


def create_dashboard(
    data: pd.DataFrame,
    output_path: Optional[Union[str, Path]] = None,
    **kwargs
) -> None:
    """Quick function to create comprehensive dashboard.

    Args:
        data: DataFrame with ADTV and QC data
        output_path: Path to save figure
        **kwargs: Additional arguments
    """
    viz = ADTVVisualizer(data)
    viz.create_dashboard(output_path=output_path, **kwargs)
