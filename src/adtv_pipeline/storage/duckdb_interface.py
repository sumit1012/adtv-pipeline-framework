"""DuckDB interface for querying pipeline outputs.

DuckDB provides fast analytical SQL queries directly on Parquet files,
making it ideal for ad-hoc analysis and reporting on pipeline outputs.

Features:
- Direct Parquet querying (no ETL needed)
- SQL interface for complex analytics
- In-memory or persistent database options
"""

import logging
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

logger = logging.getLogger(__name__)


class DuckDBInterface:
    """Interface for querying pipeline outputs via DuckDB.

    Provides convenient methods for common queries and direct SQL access.

    Example:
        ```python
        db = DuckDBInterface(run_dir="outputs/run_20240115_143022")

        # Use convenience methods
        df = db.get_latest_adtv()
        df = db.get_adtv_by_ticker("AAPL")

        # Or run custom SQL
        df = db.query("SELECT * FROM adtv_timeseries WHERE adtv_20 > 1000000")

        db.close()
        ```
    """

    def __init__(
        self,
        run_dir: Path | str | None = None,
        db_path: str = ":memory:",
    ):
        """Initialize DuckDB connection.

        Args:
            run_dir: Path to pipeline run output directory.
                    If provided, Parquet files are registered as views.
            db_path: DuckDB database path.
                    Use ":memory:" for in-memory database (default).
                    Use a file path for persistent database.
        """
        self.run_dir = Path(run_dir) if run_dir else None
        self.db_path = db_path
        self.conn = duckdb.connect(db_path)

        if self.run_dir:
            self._register_parquet_files()

    def _register_parquet_files(self) -> None:
        """Register Parquet files in run directory as views."""
        if not self.run_dir or not self.run_dir.exists():
            logger.warning(f"Run directory does not exist: {self.run_dir}")
            return

        parquet_files = list(self.run_dir.glob("*.parquet"))

        if not parquet_files:
            logger.warning(f"No Parquet files found in {self.run_dir}")
            return

        for pq_file in parquet_files:
            view_name = pq_file.stem  # filename without extension
            try:
                self.conn.execute(f"""
                    CREATE OR REPLACE VIEW {view_name} AS
                    SELECT * FROM read_parquet('{pq_file}')
                """)
                logger.debug(f"Registered view: {view_name}")
            except Exception as e:
                logger.warning(f"Failed to register {pq_file}: {e}")

        logger.info(f"Registered {len(parquet_files)} views from {self.run_dir}")

    def query(self, sql: str) -> pd.DataFrame:
        """Execute SQL query and return results as DataFrame.

        Args:
            sql: SQL query string.

        Returns:
            Query results as DataFrame.

        Example:
            ```python
            df = db.query("SELECT * FROM adtv_timeseries LIMIT 10")
            ```
        """
        try:
            return self.conn.execute(sql).fetchdf()
        except Exception as e:
            logger.error(f"Query failed: {e}")
            raise

    def get_tables(self) -> list[str]:
        """List available tables/views.

        Returns:
            List of table/view names.
        """
        result = self.query("SHOW TABLES")
        return result["name"].tolist() if not result.empty else []

    def get_adtv_by_ticker(
        self,
        ticker: str,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """Query ADTV timeseries for a specific ticker.

        Args:
            ticker: Ticker symbol (will be uppercased).
            start_date: Optional start date filter (YYYY-MM-DD).
            end_date: Optional end date filter (YYYY-MM-DD).

        Returns:
            DataFrame with ADTV data for the ticker.
        """
        ticker = ticker.upper()

        sql = f"""
            SELECT date, ticker, volume, adtv_20, adtv_60, qc_has_issue
            FROM adtv_timeseries
            WHERE ticker = '{ticker}'
        """

        if start_date:
            sql += f" AND date >= '{start_date}'"
        if end_date:
            sql += f" AND date <= '{end_date}'"

        sql += " ORDER BY date"

        return self.query(sql)

    def get_latest_adtv(self) -> pd.DataFrame:
        """Get latest ADTV values for all tickers.

        Returns:
            DataFrame with latest ADTV per ticker.
        """
        return self.query("""
            SELECT ticker, date, volume, adtv_20, adtv_60, qc_has_issue
            FROM adtv_timeseries
            WHERE date = (SELECT MAX(date) FROM adtv_timeseries)
            ORDER BY ticker
        """)

    def get_adtv_range(
        self,
        start_date: str,
        end_date: str,
        tickers: list[str] | None = None,
    ) -> pd.DataFrame:
        """Get ADTV data for a date range.

        Args:
            start_date: Start date (YYYY-MM-DD).
            end_date: End date (YYYY-MM-DD).
            tickers: Optional list of tickers to filter.

        Returns:
            DataFrame with ADTV data.
        """
        sql = f"""
            SELECT date, ticker, volume, adtv_20, adtv_60, qc_has_issue
            FROM adtv_timeseries
            WHERE date >= '{start_date}'
              AND date <= '{end_date}'
        """

        if tickers:
            ticker_list = ", ".join(f"'{t.upper()}'" for t in tickers)
            sql += f" AND ticker IN ({ticker_list})"

        sql += " ORDER BY ticker, date"

        return self.query(sql)

    def get_qc_summary(self) -> pd.DataFrame:
        """Get QC summary statistics by ticker.

        Returns:
            DataFrame with QC flag counts and percentages per ticker.
        """
        return self.query("""
            SELECT
                ticker,
                COUNT(*) as total_rows,
                SUM(CASE WHEN qc_has_issue THEN 1 ELSE 0 END) as flagged_rows,
                ROUND(100.0 * SUM(CASE WHEN qc_has_issue THEN 1 ELSE 0 END) / COUNT(*), 2) as flagged_pct,
                SUM(CASE WHEN qc_missing_volume THEN 1 ELSE 0 END) as missing_count,
                SUM(CASE WHEN qc_zero_volume THEN 1 ELSE 0 END) as zero_count,
                SUM(CASE WHEN qc_spike THEN 1 ELSE 0 END) as spike_count
            FROM adtv_timeseries
            GROUP BY ticker
            ORDER BY flagged_pct DESC
        """)

    def get_qc_flag_counts(self) -> pd.DataFrame:
        """Get overall QC flag counts.

        Returns:
            DataFrame with total counts for each QC flag type.
        """
        return self.query("""
            SELECT
                COUNT(*) as total_rows,
                SUM(CASE WHEN qc_missing_volume THEN 1 ELSE 0 END) as missing_volume_count,
                SUM(CASE WHEN qc_zero_volume THEN 1 ELSE 0 END) as zero_volume_count,
                SUM(CASE WHEN qc_spike THEN 1 ELSE 0 END) as spike_count,
                SUM(CASE WHEN qc_has_issue THEN 1 ELSE 0 END) as total_issues
            FROM adtv_timeseries
        """)

    def get_high_volume_days(
        self,
        adtv_multiplier: float = 2.0,
        window: int = 20,
    ) -> pd.DataFrame:
        """Find days where volume exceeded ADTV by a multiplier.

        Useful for identifying unusual trading activity.

        Args:
            adtv_multiplier: Minimum volume/ADTV ratio to include.
            window: ADTV window to use (20 or 60).

        Returns:
            DataFrame with high volume days.
        """
        adtv_col = f"adtv_{window}"

        return self.query(f"""
            SELECT
                date,
                ticker,
                volume,
                {adtv_col},
                ROUND(volume / NULLIF({adtv_col}, 0), 2) as volume_adtv_ratio
            FROM adtv_timeseries
            WHERE volume > {adtv_multiplier} * {adtv_col}
              AND {adtv_col} > 0
            ORDER BY volume_adtv_ratio DESC
            LIMIT 100
        """)

    def get_statistics(self) -> dict[str, Any]:
        """Get overall database statistics.

        Returns:
            Dictionary with database statistics.
        """
        stats: dict[str, Any] = {}

        # Row counts
        for table in self.get_tables():
            try:
                result = self.query(f"SELECT COUNT(*) as cnt FROM {table}")
                stats[f"{table}_rows"] = int(result["cnt"].iloc[0])
            except Exception:
                pass

        # Date range
        try:
            result = self.query("""
                SELECT
                    MIN(date) as min_date,
                    MAX(date) as max_date,
                    COUNT(DISTINCT ticker) as num_tickers
                FROM adtv_timeseries
            """)
            stats["date_range"] = {
                "start": str(result["min_date"].iloc[0]),
                "end": str(result["max_date"].iloc[0]),
            }
            stats["num_tickers"] = int(result["num_tickers"].iloc[0])
        except Exception:
            pass

        return stats

    def close(self) -> None:
        """Close database connection."""
        self.conn.close()
        logger.debug("DuckDB connection closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


def create_analytics_db(
    run_dir: Path | str,
    db_path: Path | str | None = None,
) -> Path:
    """Create persistent DuckDB file from pipeline run outputs.

    This creates a standalone .duckdb file that can be queried
    without the original Parquet files.

    Args:
        run_dir: Path to pipeline run directory.
        db_path: Output database path. Default: run_dir/analytics.duckdb

    Returns:
        Path to created database file.

    Example:
        ```python
        db_path = create_analytics_db("outputs/run_20240115_143022")
        # Creates: outputs/run_20240115_143022/analytics.duckdb
        ```
    """
    run_dir = Path(run_dir)

    if db_path is None:
        db_path = run_dir / "analytics.duckdb"
    else:
        db_path = Path(db_path)

    # Remove existing database
    if db_path.exists():
        db_path.unlink()

    # Create connection to new database
    conn = duckdb.connect(str(db_path))

    # Load each Parquet file into a table
    parquet_files = list(run_dir.glob("*.parquet"))

    for pq_file in parquet_files:
        table_name = pq_file.stem

        try:
            conn.execute(f"""
                CREATE TABLE {table_name} AS
                SELECT * FROM read_parquet('{pq_file}')
            """)
            logger.info(f"Created table: {table_name}")
        except Exception as e:
            logger.warning(f"Failed to create table {table_name}: {e}")

    conn.close()

    logger.info(f"Created analytics database: {db_path}")
    return db_path


def query_parquet_direct(
    file_path: Path | str,
    sql: str,
) -> pd.DataFrame:
    """Query a Parquet file directly without creating a database.

    Useful for one-off queries.

    Args:
        file_path: Path to Parquet file.
        sql: SQL query. Use 'data' as the table name.

    Returns:
        Query results as DataFrame.

    Example:
        ```python
        df = query_parquet_direct(
            "outputs/run_xxx/adtv_timeseries.parquet",
            "SELECT * FROM data WHERE ticker = 'AAPL' LIMIT 10"
        )
        ```
    """
    conn = duckdb.connect(":memory:")
    conn.execute(f"CREATE VIEW data AS SELECT * FROM read_parquet('{file_path}')")
    result = conn.execute(sql).fetchdf()
    conn.close()
    return result
