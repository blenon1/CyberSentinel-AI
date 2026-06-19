"""Tests unitaires — DataQualityAuditor."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cybersentinel.etl.data_quality_auditor import DataQualityAuditor


def _make_df(n: int = 100) -> pd.DataFrame:
    return pd.DataFrame({
        "src_ip": [f"192.168.1.{i % 255}" for i in range(n)],
        "dst_ip": [f"10.0.0.{i % 255}" for i in range(n)],
        "protocol": ["TCP"] * n,
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="s").astype(str),
        "flow_duration": np.random.randint(0, 1_000_000, n),
        "total_fwd_packets": np.random.randint(1, 100, n),
        "total_bwd_packets": np.random.randint(1, 50, n),
        "label": (["BENIGN"] * max(0, n - 10)) + (["DoS Hulk"] * min(10, n)),
        "is_attack": ([False] * max(0, n - 10)) + ([True] * min(10, n)),
    })


@pytest.fixture
def auditor(tmp_path):
    return DataQualityAuditor(quarantine_dir=tmp_path / "quarantine")


class TestDataQualityAuditor:
    def test_all_valid_returns_full_df(self, auditor):
        df = _make_df(50)
        valid, quarantine, report = auditor.audit(df)
        assert len(valid) == 50
        assert len(quarantine) == 0
        assert report.quality_score == 1.0

    def test_null_in_required_field_quarantined(self, auditor):
        df = _make_df(10)
        df.loc[0, "src_ip"] = None
        _, quarantine, report = auditor.audit(df)
        assert len(quarantine) == 1
        assert report.quarantine_rows == 1

    def test_infinite_values_quarantined(self, auditor):
        df = _make_df(10)
        df.loc[2, "flow_duration"] = np.inf
        valid = auditor.audit(df)[0]
        assert 2 not in valid.index

    def test_duplicates_removed(self, auditor):
        df = _make_df(10)
        df = pd.concat([df, df.iloc[:3]], ignore_index=True)
        report = auditor.audit(df)[2]
        assert report.duplicate_rows == 3

    def test_missing_required_field_reported(self, auditor):
        df = _make_df(5).drop(columns=["src_ip"])
        _, _, report = auditor.audit(df)
        assert "src_ip" in report.missing_fields

    def test_quality_score_range(self, auditor):
        df = _make_df(20)
        df.loc[:4, "src_ip"] = None
        _, _, report = auditor.audit(df)
        assert 0.0 <= report.quality_score <= 1.0

    def test_quarantine_saved_to_disk(self, auditor, tmp_path):
        df = _make_df(5)
        df.loc[0, "label"] = None
        auditor.audit(df, dataset_name="test_dataset")
        quarantine_files = list((tmp_path / "quarantine").glob("*.parquet"))
        assert len(quarantine_files) > 0
