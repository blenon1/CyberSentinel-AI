from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from cybersentinel.connectors import get_storage_client
from cybersentinel.core.exceptions import ETLError
from cybersentinel.core.logger import get_logger
from cybersentinel.etl.feature_engineering import FeatureEngineeringPipeline

logger = get_logger(__name__)


class ProcessedToGoldPipeline:
    """Lit silver/batch/ du datalake, applique le feature engineering, écrit en gold/ du warehouse."""

    def __init__(self, gold_dir: str | Path = "data/gold") -> None:
        self._dl = get_storage_client(zone="datalake")
        self._wh = get_storage_client(zone="warehouse")
        self._fe = FeatureEngineeringPipeline()
        self._gold_dir = Path(gold_dir)
        self._gold_dir.mkdir(parents=True, exist_ok=True)

    def run(self, source_prefix: str = "silver/batch/") -> list[str]:
        keys = [k for k in self._dl.list_files(source_prefix) if k.endswith(".parquet")]
        if not keys:
            logger.warning("Aucun fichier Parquet dans '%s' — ETL ignoré", source_prefix)
            return []

        frames: list[pd.DataFrame] = []
        for key in keys:
            local_tmp = Path(f"/tmp/{Path(key).name}")
            self._dl.download_file(key, local_tmp)
            frames.append(pd.read_parquet(local_tmp))

        df_all = pd.concat(frames, ignore_index=True)
        logger.info("Gold pipeline : %d lignes chargées depuis silver/batch/", len(df_all))

        df_gold = self._fe.fit_transform(df_all)

        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        out_key = f"gold/mart_features_{ts}.parquet"
        local_out = Path(f"/tmp/gold_{ts}.parquet")
        df_gold.to_parquet(local_out, index=False, compression="snappy")
        self._wh.upload_file(local_out, out_key)

        # Copie locale pour les trainers
        local_gold = self._gold_dir / f"mart_features_{ts}.parquet"
        df_gold.to_parquet(local_gold, index=False, compression="snappy")

        logger.info("Gold produit : %s (%d lignes × %d colonnes)", out_key, len(df_gold), len(df_gold.columns))
        return [out_key]
