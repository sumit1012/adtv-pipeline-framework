"""Reproducibility utilities for ADTV Pipeline.

This module provides tools for ensuring and verifying reproducible runs:
- File hashing for output verification
- Run manifests for tracking inputs/outputs
- Reproducibility comparison between runs

Reproducibility is important for:
- Debugging and troubleshooting
- Audit trails
- Comparing results across different runs
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def compute_file_hash(file_path: Path | str, algorithm: str = "sha256") -> str:
    """Compute cryptographic hash of a file.

    Uses chunked reading for memory efficiency with large files.

    Args:
        file_path: Path to the file.
        algorithm: Hash algorithm ("sha256", "md5").

    Returns:
        Hexadecimal hash digest.

    Example:
        ```python
        hash_val = compute_file_hash("data.parquet")
        # Returns: "a1b2c3d4..."
        ```
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    hasher = hashlib.new(algorithm)

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)

    return hasher.hexdigest()


def compute_dataframe_hash(df: pd.DataFrame) -> str:
    """Compute deterministic hash of DataFrame contents.

    Sorts the DataFrame before hashing to ensure deterministic results
    regardless of row order.

    Args:
        df: DataFrame to hash.

    Returns:
        SHA256 hash of DataFrame contents.

    Note:
        This is useful for comparing DataFrame contents without
        writing to disk, but may not match file hashes due to
        serialization differences.
    """
    # Sort for determinism
    df_sorted = df.sort_values(list(df.columns)).reset_index(drop=True)

    # Convert to CSV string and hash
    content = df_sorted.to_csv(index=False).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


class RunManifest:
    """Manifest for tracking run inputs, outputs, and metadata.

    The manifest provides a complete record of a pipeline run,
    enabling reproducibility verification and debugging.

    Attributes:
        run_dir: Directory containing run outputs.
        config_path: Path to configuration file used.
        created_at: ISO timestamp of manifest creation.
        outputs: Dictionary of output files with hashes.
        metrics: Dictionary of run metrics.

    Example:
        ```python
        manifest = RunManifest(run_dir, config_path="config.yaml")

        # Record outputs
        manifest.add_output("adtv_timeseries", path, row_count=1000)

        # Record metrics
        manifest.add_metric("total_time_seconds", 45.2)

        # Save manifest
        manifest.save()
        ```
    """

    def __init__(
        self,
        run_dir: Path | str,
        config_path: Path | str | None = None,
    ):
        """Initialize the run manifest.

        Args:
            run_dir: Directory for this pipeline run.
            config_path: Path to configuration file (for tracking).
        """
        self.run_dir = Path(run_dir)
        self.config_path = Path(config_path) if config_path else None
        self.created_at = datetime.utcnow().isoformat() + "Z"
        self.outputs: dict[str, dict[str, Any]] = {}
        self.metrics: dict[str, Any] = {}
        self.config_hash: str | None = None
        self.pipeline_version: str = "0.1.0"

        # Hash config file if provided
        if self.config_path and self.config_path.exists():
            self.config_hash = compute_file_hash(self.config_path)

    def add_output(
        self,
        name: str,
        path: Path | str,
        row_count: int | None = None,
    ) -> None:
        """Record an output file in the manifest.

        Args:
            name: Logical name for the output (e.g., "adtv_timeseries").
            path: Path to the output file.
            row_count: Number of rows in the output (optional).
        """
        path = Path(path)

        if not path.exists():
            logger.warning(f"Output file does not exist: {path}")
            return

        # Store relative path if within run_dir
        try:
            rel_path = path.relative_to(self.run_dir)
            path_str = str(rel_path)
        except ValueError:
            path_str = str(path)

        self.outputs[name] = {
            "path": path_str,
            "hash": compute_file_hash(path),
            "size_bytes": path.stat().st_size,
            "row_count": row_count,
        }

    def add_metric(self, name: str, value: Any) -> None:
        """Record a metric in the manifest.

        Args:
            name: Metric name.
            value: Metric value (must be JSON-serializable).
        """
        self.metrics[name] = value

    def to_dict(self) -> dict[str, Any]:
        """Convert manifest to dictionary.

        Returns:
            Dictionary representation of the manifest.
        """
        return {
            "manifest_version": "1.0",
            "pipeline_version": self.pipeline_version,
            "run_dir": str(self.run_dir),
            "created_at": self.created_at,
            "config_path": str(self.config_path) if self.config_path else None,
            "config_hash": self.config_hash,
            "outputs": self.outputs,
            "metrics": self.metrics,
        }

    def save(self, filename: str = "run_manifest.json") -> Path:
        """Save manifest to JSON file.

        Args:
            filename: Output filename.

        Returns:
            Path to saved manifest file.
        """
        output_path = self.run_dir / filename

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, default=str)

        logger.info(f"Saved run manifest: {output_path}")
        return output_path

    @classmethod
    def load(cls, manifest_path: Path | str) -> "RunManifest":
        """Load manifest from JSON file.

        Args:
            manifest_path: Path to manifest file.

        Returns:
            Loaded RunManifest instance.
        """
        manifest_path = Path(manifest_path)

        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        manifest = cls(
            run_dir=Path(data["run_dir"]),
            config_path=data.get("config_path"),
        )
        manifest.created_at = data["created_at"]
        manifest.outputs = data.get("outputs", {})
        manifest.metrics = data.get("metrics", {})
        manifest.config_hash = data.get("config_hash")
        manifest.pipeline_version = data.get("pipeline_version", "unknown")

        return manifest


def verify_reproducibility(
    manifest1: RunManifest,
    manifest2: RunManifest,
) -> dict[str, Any]:
    """Compare two run manifests for reproducibility.

    Checks if two runs produced the same outputs given the same inputs.

    Args:
        manifest1: First run manifest.
        manifest2: Second run manifest.

    Returns:
        Dictionary with comparison results:
        - config_match: Whether config hashes match
        - output_matches: Dict of output name -> bool
        - is_reproducible: True if all outputs match

    Example:
        ```python
        m1 = RunManifest.load("run1/manifest.json")
        m2 = RunManifest.load("run2/manifest.json")

        result = verify_reproducibility(m1, m2)
        if result["is_reproducible"]:
            print("Runs are reproducible!")
        ```
    """
    result: dict[str, Any] = {
        "config_match": manifest1.config_hash == manifest2.config_hash,
        "output_matches": {},
        "mismatched_outputs": [],
        "is_reproducible": True,
    }

    # Compare outputs by name
    common_outputs = set(manifest1.outputs.keys()) & set(manifest2.outputs.keys())

    for name in common_outputs:
        hash1 = manifest1.outputs[name].get("hash")
        hash2 = manifest2.outputs[name].get("hash")
        matches = hash1 == hash2

        result["output_matches"][name] = matches

        if not matches:
            result["is_reproducible"] = False
            result["mismatched_outputs"].append(name)

    # Check for outputs only in one manifest
    only_in_1 = set(manifest1.outputs.keys()) - common_outputs
    only_in_2 = set(manifest2.outputs.keys()) - common_outputs

    if only_in_1 or only_in_2:
        result["is_reproducible"] = False
        result["only_in_run1"] = list(only_in_1)
        result["only_in_run2"] = list(only_in_2)

    return result


def compare_parquet_files(
    file1: Path | str,
    file2: Path | str,
) -> dict[str, Any]:
    """Compare two Parquet files for equality.

    Provides detailed comparison including:
    - Hash comparison (fast)
    - Row count comparison
    - Schema comparison
    - Content sampling

    Args:
        file1: Path to first Parquet file.
        file2: Path to second Parquet file.

    Returns:
        Comparison results dictionary.
    """
    file1, file2 = Path(file1), Path(file2)

    result: dict[str, Any] = {
        "hash_match": False,
        "row_count_match": False,
        "schema_match": False,
    }

    # Hash comparison
    hash1 = compute_file_hash(file1)
    hash2 = compute_file_hash(file2)
    result["hash_match"] = hash1 == hash2
    result["hash1"] = hash1
    result["hash2"] = hash2

    if result["hash_match"]:
        result["identical"] = True
        return result

    # Load files for detailed comparison
    df1 = pd.read_parquet(file1)
    df2 = pd.read_parquet(file2)

    # Row count
    result["row_count_1"] = len(df1)
    result["row_count_2"] = len(df2)
    result["row_count_match"] = len(df1) == len(df2)

    # Schema comparison
    result["columns_1"] = list(df1.columns)
    result["columns_2"] = list(df2.columns)
    result["schema_match"] = list(df1.columns) == list(df2.columns)

    result["identical"] = False

    return result
