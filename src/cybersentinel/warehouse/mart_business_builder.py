from __future__ import annotations

from pathlib import Path

import pandas as pd

from cybersentinel.connectors import get_storage_client
from cybersentinel.core.logger import get_logger
from cybersentinel.warehouse.duckdb_client import DuckDBClient

logger = get_logger(__name__)

BUSINESS_SQL = """
SELECT
    DATE_TRUNC('hour', TRY_CAST(timestamp AS TIMESTAMP)) AS hour_bucket,
    label,
    is_attack,
    COUNT(*)                                              AS event_count,
    AVG(flow_duration)                                    AS avg_flow_duration,
    AVG(flow_bytes_per_s)                                 AS avg_bytes_per_s,
    AVG(flow_packets_per_s)                               AS avg_packets_per_s,
    SUM(CASE WHEN is_attack THEN 1 ELSE 0 END)            AS attack_count,
    SUM(CASE WHEN NOT is_attack THEN 1 ELSE 0 END)        AS benign_count
FROM src
GROUP BY 1, 2, 3
ORDER BY 1 DESC
"""


class MartBusinessBuilder:
    """Construit mart_business.parquet : agrégats horaires pour le dashboard."""

    def __init__(self, output_dir: str | Path = "data/gold") -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._storage = get_storage_client(zone="warehouse")
        self._duck = DuckDBClient()

    def build(self, source_path: str | Path | None = None) -> Path:
        if source_path is None:
            source_path = self._output_dir / "mart_ml.parquet"

        df_src = pd.read_parquet(source_path)

        with self._duck as duck:
            duck.conn.register("src", df_src)
            df_business = duck.query(BUSINESS_SQL)

        out_path = self._output_dir / "mart_business.parquet"
        df_business.to_parquet(out_path, index=False, compression="snappy")
        self._storage.upload_file(out_path, "marts/mart_business.parquet")

        logger.info(
            "mart_business.parquet : %d lignes agrégées → %s",
            len(df_business), out_path,
        )
        return out_path
