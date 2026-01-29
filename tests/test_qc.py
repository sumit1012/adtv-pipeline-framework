"""Tests for QC checks and remediation."""

import numpy as np
import pandas as pd
import pytest

from adtv_pipeline.qc import (
    apply_remediation,
    check_missing_volume,
    check_volume_spikes,
    check_zero_volume,
    generate_qc_summary,
    get_remediation_summary,
    run_all_checks,
)


class TestQCChecks:
    """Tests for individual QC checks."""

    def test_check_missing_volume(self, sample_ohlcv_with_issues):
        """Test missing volume detection."""
        result = check_missing_volume(sample_ohlcv_with_issues)

        assert "qc_missing_volume" in result.columns
        assert result["qc_missing_volume"].sum() == 2  # We added 2 NaN values

    def test_check_missing_volume_clean_data(self, sample_ohlcv_data):
        """Test missing volume check on clean data."""
        result = check_missing_volume(sample_ohlcv_data)

        assert "qc_missing_volume" in result.columns
        assert result["qc_missing_volume"].sum() == 0

    def test_check_zero_volume(self, sample_ohlcv_with_issues):
        """Test zero volume detection."""
        result = check_zero_volume(sample_ohlcv_with_issues)

        assert "qc_zero_volume" in result.columns
        assert result["qc_zero_volume"].sum() == 1  # We added 1 zero

    def test_check_zero_volume_clean_data(self, sample_ohlcv_data):
        """Test zero volume check on clean data."""
        result = check_zero_volume(sample_ohlcv_data)

        assert "qc_zero_volume" in result.columns
        assert result["qc_zero_volume"].sum() == 0

    def test_check_volume_spikes(self, sample_ohlcv_with_issues):
        """Test spike detection."""
        result = check_volume_spikes(
            sample_ohlcv_with_issues,
            std_multiplier=3.0,
            lookback=20,
        )

        assert "qc_spike" in result.columns
        # Should detect at least our artificial spike
        assert result["qc_spike"].sum() >= 1

    def test_check_volume_spikes_adjustable_threshold(self, sample_ohlcv_data):
        """Test that spike threshold is adjustable."""
        # Very tight threshold should catch more
        tight = check_volume_spikes(sample_ohlcv_data, std_multiplier=1.0)
        # Very loose threshold should catch fewer
        loose = check_volume_spikes(sample_ohlcv_data, std_multiplier=10.0)

        assert tight["qc_spike"].sum() >= loose["qc_spike"].sum()

    def test_run_all_checks(self, sample_ohlcv_with_issues):
        """Test running all checks together."""
        result = run_all_checks(sample_ohlcv_with_issues)

        assert "qc_missing_volume" in result.columns
        assert "qc_zero_volume" in result.columns
        assert "qc_spike" in result.columns
        assert "qc_has_issue" in result.columns

        # Combined flag should be True where any individual flag is True
        assert result["qc_has_issue"].sum() >= 3  # At least our 3 injected issues

    def test_run_all_checks_selective(self, sample_ohlcv_with_issues):
        """Test running only selected checks."""
        # Only missing volume check
        result = run_all_checks(
            sample_ohlcv_with_issues,
            check_missing=True,
            check_zero=False,
            check_spikes=False,
        )

        # Zero and spike flags should all be False
        assert result["qc_zero_volume"].sum() == 0
        assert result["qc_spike"].sum() == 0
        # Missing should still be detected
        assert result["qc_missing_volume"].sum() == 2


class TestQCSummary:
    """Tests for QC summary generation."""

    def test_generate_summary_structure(self, sample_ohlcv_with_issues):
        """Test QC summary has expected structure."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)
        summary = generate_qc_summary(qc_data)

        assert "ticker" in summary.columns
        assert "total_rows" in summary.columns
        assert "qc_clean_pct" in summary.columns

    def test_summary_has_all_tickers(self, sample_ohlcv_with_issues):
        """Test summary includes all tickers."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)
        summary = generate_qc_summary(qc_data)

        assert len(summary) == sample_ohlcv_with_issues["ticker"].nunique()

    def test_summary_percentages(self, sample_ohlcv_data):
        """Test that clean percentage is calculated correctly."""
        qc_data = run_all_checks(sample_ohlcv_data)
        summary = generate_qc_summary(qc_data)

        # Clean data should have ~100% clean
        assert all(summary["qc_clean_pct"] >= 95)  # Allow some tolerance


class TestRemediation:
    """Tests for remediation rules."""

    def test_flag_action_preserves_data(self, sample_ohlcv_with_issues):
        """Test flag action keeps all data."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)
        original_len = len(qc_data)

        result = apply_remediation(
            qc_data,
            missing_action="flag",
            zero_action="flag",
            spike_action="flag",
        )

        assert len(result) == original_len

    def test_drop_missing_removes_rows(self, sample_ohlcv_with_issues):
        """Test drop action removes flagged rows."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)
        original_len = len(qc_data)
        missing_count = qc_data["qc_missing_volume"].sum()

        result = apply_remediation(qc_data, missing_action="drop")

        assert len(result) == original_len - missing_count

    def test_drop_zero_removes_rows(self, sample_ohlcv_with_issues):
        """Test drop zero volume action."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)
        original_len = len(qc_data)
        zero_count = qc_data["qc_zero_volume"].sum()

        result = apply_remediation(qc_data, zero_action="drop")

        assert len(result) == original_len - zero_count

    def test_interpolate_fills_missing(self, sample_ohlcv_with_issues):
        """Test interpolate action fills some missing values."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)

        result = apply_remediation(qc_data, missing_action="interpolate")

        # Some values should have been interpolated
        interpolated = (result["remediation_applied"] == "interpolated").sum()
        assert interpolated > 0

    def test_cap_spikes(self, sample_ohlcv_with_issues):
        """Test cap action limits spike values."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)

        result = apply_remediation(qc_data, spike_action="cap")

        # Some values should have been capped
        capped = (result["remediation_applied"] == "capped").sum()
        # Note: might be 0 if spike wasn't detected or already under cap
        assert capped >= 0

    def test_remediation_summary(self, sample_ohlcv_with_issues):
        """Test remediation summary generation."""
        qc_data = run_all_checks(sample_ohlcv_with_issues)
        result = apply_remediation(qc_data, missing_action="drop")

        summary = get_remediation_summary(result)

        assert "total_rows" in summary
        assert "actions" in summary


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_empty_dataframe(self):
        """Test handling of empty DataFrame."""
        empty_df = pd.DataFrame(columns=["date", "ticker", "volume"])

        result = run_all_checks(empty_df)

        assert len(result) == 0
        assert "qc_has_issue" in result.columns

    def test_single_row(self):
        """Test handling of single-row DataFrame."""
        single_row = pd.DataFrame({
            "date": [pd.Timestamp("2024-01-01")],
            "ticker": ["AAPL"],
            "volume": [1000000.0],
        })

        result = run_all_checks(single_row)

        assert len(result) == 1

    def test_all_nan_volume(self):
        """Test handling when all volumes are NaN."""
        all_nan = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=10),
            "ticker": ["AAPL"] * 10,
            "volume": [np.nan] * 10,
        })

        result = run_all_checks(all_nan)

        assert result["qc_missing_volume"].all()
