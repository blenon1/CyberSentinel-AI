"""Tests unitaires — FeatureEngineeringPipeline."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cybersentinel.etl.feature_engineering import FeatureEngineeringPipeline


def _make_df(n: int = 50) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame({
        "src_ip": [f"192.168.1.{i}" for i in range(n)],
        "dst_ip": [f"10.0.0.{i}" for i in range(n)],
        "protocol": rng.choice(["TCP", "UDP", "ICMP"], n),
        "flow_duration": rng.integers(0, 1_000_000, n).astype(float),
        "total_fwd_packets": rng.integers(1, 100, n).astype(float),
        "total_bwd_packets": rng.integers(1, 50, n).astype(float),
        "total_length_fwd_packets": rng.uniform(0, 10000, n),
        "total_length_bwd_packets": rng.uniform(0, 8000, n),
        "fwd_packet_length_max": rng.uniform(0, 1500, n),
        "fwd_packet_length_min": rng.uniform(0, 100, n),
        "fwd_packet_length_mean": rng.uniform(0, 1000, n),
        "bwd_packet_length_max": rng.uniform(0, 1500, n),
        "flow_bytes_per_s": rng.uniform(0, 1_000_000, n),
        "flow_packets_per_s": rng.uniform(0, 10_000, n),
        "flow_iat_mean": rng.uniform(0, 100_000, n),
        "syn_flag_count": rng.integers(0, 10, n).astype(float),
        "ack_flag_count": rng.integers(0, 100, n).astype(float),
        "fin_flag_count": rng.integers(0, 5, n).astype(float),
        "rst_flag_count": rng.integers(0, 3, n).astype(float),
        "label": rng.choice(["BENIGN", "DoS Hulk", "PortScan"], n),
        "is_attack": rng.choice([True, False], n),
    })


@pytest.fixture
def pipeline():
    return FeatureEngineeringPipeline()


class TestFeatureEngineeringPipeline:
    def test_output_has_more_columns_than_input(self, pipeline):
        df = _make_df()
        result = pipeline.fit_transform(df)
        assert len(result.columns) > len(df.columns)

    def test_derived_features_created(self, pipeline):
        df = _make_df()
        result = pipeline.fit_transform(df)
        assert "packet_ratio" in result.columns
        assert "bytes_per_packet" in result.columns
        assert "syn_ack_ratio" in result.columns

    def test_label_encoded_column(self, pipeline):
        df = _make_df()
        result = pipeline.fit_transform(df)
        assert "label_encoded" in result.columns
        assert result["label_encoded"].dtype in [int, np.int64, np.int32]

    def test_protocol_one_hot(self, pipeline):
        df = _make_df()
        result = pipeline.fit_transform(df)
        proto_cols = [c for c in result.columns if c.startswith("proto_")]
        assert len(proto_cols) >= 1

    def test_no_inf_in_output(self, pipeline):
        df = _make_df()
        df.loc[0, "flow_bytes_per_s"] = np.inf
        result = pipeline.fit_transform(df)
        numeric = result.select_dtypes(include=[np.number])
        assert not np.any(np.isinf(numeric.values))

    def test_no_nan_in_numeric_output(self, pipeline):
        df = _make_df()
        df.loc[5, "flow_duration"] = np.nan
        result = pipeline.fit_transform(df)
        numeric = result.select_dtypes(include=[np.number])
        assert not numeric.isna().any().any()

    def test_is_attack_binary(self, pipeline):
        df = _make_df()
        result = pipeline.fit_transform(df)
        assert set(result["is_attack"].unique()).issubset({0, 1})
