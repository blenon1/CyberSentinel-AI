from __future__ import annotations

from pathlib import Path

import pandas as pd

from cybersentinel.connectors import get_storage_client
from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.warehouse.duckdb_client import DuckDBClient

logger = get_logger(__name__)

ML_FEATURE_COLS = [
    "timestamp",
    "flow_duration", "total_fwd_packets", "total_bwd_packets",
    "total_length_fwd_packets", "total_length_bwd_packets",
    "fwd_packet_length_max", "fwd_packet_length_min", "fwd_packet_length_mean",
    "bwd_packet_length_max", "flow_bytes_per_s", "flow_packets_per_s",
    "flow_iat_mean", "syn_flag_count", "ack_flag_count",
    "fin_flag_count", "rst_flag_count",
    "packet_ratio", "bytes_per_packet", "syn_ack_ratio",
    "is_attack", "label_encoded", "label",
]


class MartMLBuilder:
    """Construit mart_ml.parquet depuis les données gold — optimisé pour l'entraînement ML."""

    def __init__(self, output_dir: str | Path = "data/gold") -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._storage = get_storage_client(zone="warehouse")
        cfg = get_settings().storage
        self._duck = DuckDBClient(
            minio_endpoint=cfg.minio_endpoint,
            minio_access_key=cfg.minio_access_key,
            minio_secret_key=cfg.minio_secret_key,
        )

    def build(self, gold_prefix: str = "gold/") -> Path:
        keys = [k for k in self._storage.list_files(gold_prefix)
                if k.endswith(".parquet") and "mart_" not in Path(k).name]
        if not keys:
            # Fallback : lecture locale
            local_files = list(self._output_dir.glob("mart_features_*.parquet"))
            if not local_files:
                raise FileNotFoundError("Aucun fichier gold trouvé pour construire mart_ml")
            df = pd.concat([pd.read_parquet(f) for f in local_files], ignore_index=True)
        else:
            frames = []
            for key in keys:
                tmp = Path(f"/tmp/{Path(key).name}")
                self._storage.download_file(key, tmp)
                frames.append(pd.read_parquet(tmp))
            df = pd.concat(frames, ignore_index=True)

        available = [c for c in ML_FEATURE_COLS if c in df.columns]
        df_mart = df[available].dropna(subset=["is_attack"]).reset_index(drop=True)

        out_path = self._output_dir / "mart_ml.parquet"
        df_mart.to_parquet(out_path, index=False, compression="snappy")
        self._storage.upload_file(out_path, "marts/mart_ml.parquet")

        logger.info("mart_ml.parquet : %d lignes × %d features → %s", len(df_mart), len(available), out_path)
        return out_path
