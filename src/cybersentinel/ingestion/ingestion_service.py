from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from cybersentinel.connectors import get_storage_client
from cybersentinel.connectors.mongo_connector import MongoConnector
from cybersentinel.connectors.postgres_connector import PostgresConnector
from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.ingestion.log_simulator import LogSimulator
from cybersentinel.ingestion.pcap_extractor import PcapExtractor

logger = get_logger(__name__)


class IngestionService:
    """Orchestre l'ingestion : CSV CICIDS2017 + logs simulés → Mongo / Postgres / MinIO."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._storage = get_storage_client()
        self._mongo = MongoConnector(self._settings.mongo)
        self._postgres = PostgresConnector(self._settings.postgres)
        self._extractor = PcapExtractor()
        self._simulator = LogSimulator(
            interval_seconds=1.0,
            batch_size=100,
        )

    # ── CSV CICIDS2017 ──────────────────────────────────────────────────────

    def ingest_csv(self, filename: str) -> int:
        """Lit un CSV CICIDS2017, l'envoie dans Mongo et datalake bronze/cicids2017/."""
        df = self._extractor.extract_csv(filename)
        records: list[dict[str, object]] = [
            {str(k): v for k, v in row.items()}
            for row in df.where(pd.notna(df), None).to_dict(orient="records")
        ]

        with self._mongo as mongo:
            n = mongo.insert_many("raw_logs", records)
        logger.info("MongoDB : %d documents insérés (collection raw_logs)", n)

        parquet_path = Path(f"/tmp/{filename}.parquet")
        df.to_parquet(parquet_path, index=False)
        key = f"bronze/cicids2017/{filename}.parquet"
        self._storage.upload_file(parquet_path, key)
        logger.info("Datalake bronze : fichier uploadé → %s", key)

        return n

    def ingest_all_csvs(self) -> int:
        raw_dir = Path("data/raw")
        total = 0
        for csv_file in sorted(raw_dir.glob("*.csv")):
            total += self.ingest_csv(csv_file.name)
        return total

    # ── Logs simulés ───────────────────────────────────────────────────────

    def ingest_simulated_batch(self, size: int = 100) -> int:
        batch = self._simulator.generate_batch(size)

        with self._mongo as mongo:
            n = mongo.insert_many("simulated_logs", batch)

        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")

        # JSON brut → datalake bronze/stream/ (données telles quelles, immuables)
        json_key = f"bronze/stream/{ts}.json"
        self._storage.upload_bytes(
            json.dumps(batch, default=str).encode(),
            json_key,
            content_type="application/json",
        )

        # Parquet pour le pipeline ETL batch → datalake bronze/batch/
        df = pd.DataFrame([{k: v for k, v in r.items() if k != "_id"} for r in batch])
        parquet_path = Path(f"/tmp/simulated_{ts}.parquet")
        df.to_parquet(parquet_path, index=False)
        parquet_key = f"bronze/batch/{ts}.parquet"
        self._storage.upload_file(parquet_path, parquet_key)

        logger.info("Batch simulé : %d événements → Mongo + Datalake (%s + %s)", n, json_key, parquet_key)
        return n

    # ── Postgres (données structurées / agrégées) ────────────────────────

    def ingest_stats_to_postgres(self, df: pd.DataFrame) -> None:
        """Insère des statistiques agrégées dans PostgreSQL."""
        query = """
            INSERT INTO ingestion_stats (timestamp, total_records, attack_count, benign_count)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT DO NOTHING
        """
        ts = datetime.now(timezone.utc)
        attack_count = int(df["is_attack"].sum()) if "is_attack" in df.columns else 0
        records = [(ts, len(df), attack_count, len(df) - attack_count)]

        with self._postgres as pg:
            pg.execute_many(query, records)
        logger.info("PostgreSQL : statistiques d'ingestion insérées")
