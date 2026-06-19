from __future__ import annotations

import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)

# Colonnes numériques du dataset CICIDS2017 utilisées pour le ML
NUMERIC_FEATURES = [
    "flow_duration", "total_fwd_packets", "total_bwd_packets",
    "total_length_fwd_packets", "total_length_bwd_packets",
    "fwd_packet_length_max", "fwd_packet_length_min", "fwd_packet_length_mean",
    "bwd_packet_length_max", "flow_bytes_per_s", "flow_packets_per_s",
    "flow_iat_mean", "syn_flag_count", "ack_flag_count",
    "fin_flag_count", "rst_flag_count",
]


class FeatureEngineeringPipeline:
    """Transforme les données processed en features ML-ready."""

    def __init__(self, features: list[str] | None = None) -> None:
        self._features = features or NUMERIC_FEATURES
        self._label_encoder = LabelEncoder()

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df = self._clean_numeric(df)
        df = self._add_derived_features(df)
        df = self._encode_labels(df)
        df = self._encode_protocol(df)
        logger.info("Feature engineering : %d lignes × %d features", len(df), len(df.columns))
        return df

    def _clean_numeric(self, df: pd.DataFrame) -> pd.DataFrame:
        num_cols = [c for c in self._features if c in df.columns]
        df[num_cols] = df[num_cols].replace([np.inf, -np.inf], np.nan)
        df[num_cols] = df[num_cols].fillna(df[num_cols].median())
        return df

    def _add_derived_features(self, df: pd.DataFrame) -> pd.DataFrame:
        if "total_fwd_packets" in df.columns and "total_bwd_packets" in df.columns:
            total = df["total_fwd_packets"] + df["total_bwd_packets"]
            df["packet_ratio"] = df["total_fwd_packets"] / total.replace(0, np.nan)
            df["packet_ratio"] = df["packet_ratio"].fillna(0.5)

        if "flow_bytes_per_s" in df.columns and "flow_packets_per_s" in df.columns:
            df["bytes_per_packet"] = (
                df["flow_bytes_per_s"] / df["flow_packets_per_s"].replace(0, np.nan)
            ).fillna(0)

        if "syn_flag_count" in df.columns and "ack_flag_count" in df.columns:
            df["syn_ack_ratio"] = (
                df["syn_flag_count"] / (df["ack_flag_count"] + 1)
            )
        return df

    def _encode_labels(self, df: pd.DataFrame) -> pd.DataFrame:
        if "label" not in df.columns:
            return df
        encoded: np.ndarray = np.asarray(self._label_encoder.fit_transform(df["label"].astype(str)))
        df["label_encoded"] = encoded
        df["is_attack"] = (df["label"] != "BENIGN").astype(int)
        return df

    def _encode_protocol(self, df: pd.DataFrame) -> pd.DataFrame:
        if "protocol" not in df.columns:
            return df
        proto_dummies = pd.get_dummies(df["protocol"], prefix="proto", dtype=int)
        df = pd.concat([df, proto_dummies], axis=1)
        return df

    @property
    def feature_names(self) -> list[str]:
        base = list(self._features)
        derived = ["packet_ratio", "bytes_per_packet", "syn_ack_ratio"]
        return [f for f in base + derived if f]
