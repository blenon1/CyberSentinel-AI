from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from cybersentinel.connectors import get_storage_client
from cybersentinel.core.exceptions import ETLError
from cybersentinel.core.logger import get_logger
from cybersentinel.etl.data_quality_auditor import DataQualityAuditor

logger = get_logger(__name__)


class RawToProcessedPipeline:
    """Lit les Parquets bronze/ du datalake, applique la qualité, écrit en silver/batch/."""

    def __init__(
        self,
        processed_dir: str | Path = "data/processed",
        quarantine_dir: str | Path = "data/quarantine",
    ) -> None:
        self._dl = get_storage_client(zone="datalake")
        self._auditor = DataQualityAuditor(quarantine_dir=quarantine_dir)
        self._processed_dir = Path(processed_dir)
        self._processed_dir.mkdir(parents=True, exist_ok=True)

    def run(self, source_prefix: str = "bronze/") -> list[str]:
        """Traite tous les Parquet du préfixe bronze/ (batch + cicids2017). Retourne les clés produites."""
        keys = [k for k in self._dl.list_files(source_prefix) if k.endswith(".parquet")]
        if not keys:
            logger.warning("Aucun fichier Parquet dans '%s' — ETL ignoré", source_prefix)
            return []

        produced: list[str] = []
        for key in keys:
            try:
                produced.append(self._process_file(key))
            except Exception as exc:
                logger.error("Erreur traitement %s : %s", key, exc)

        logger.info("RawToProcessed : %d fichiers produits", len(produced))
        return produced

    def _process_file(self, key: str) -> str:
        local_tmp = Path(f"/tmp/{Path(key).name}")
        self._dl.download_file(key, local_tmp)

        df = pd.read_parquet(local_tmp)
        logger.info("Fichier chargé : %s (%d lignes)", key, len(df))

        df_valid, _, report = self._auditor.audit(df, dataset_name=Path(key).stem)

        # Quarantaine → datalake quarantine/
        qdir = Path("data/quarantine")
        for qfile in qdir.glob(f"{Path(key).stem}_*.parquet"):
            self._dl.upload_file(qfile, f"quarantine/{qfile.name}")

        # Écriture silver/batch/ → datalake
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        out_key = f"silver/batch/{Path(key).stem}_{ts}.parquet"
        local_out = Path(f"/tmp/processed_{Path(key).name}")
        df_valid.to_parquet(local_out, index=False, compression="snappy")
        self._dl.upload_file(local_out, out_key)

        logger.info("Processed : %s (score qualité %.1f%%)", out_key, report.quality_score * 100)
        return out_key
