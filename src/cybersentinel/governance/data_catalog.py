from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class DatasetEntry:
    name: str
    description: str
    source: str
    layer: str  # raw | processed | gold
    format: str  # parquet | csv | json
    location: str
    contains_pii: bool = False
    pii_fields: list[str] = field(default_factory=list)
    row_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tags: list[str] = field(default_factory=list)


class DataCatalog:
    """Registre des datasets — documenter, chercher et exporter en JSON."""

    def __init__(self, catalog_path: str | Path = "docs/data_catalog.json") -> None:
        self._path = Path(catalog_path)
        self._entries: dict[str, DatasetEntry] = {}
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            with open(self._path) as f:
                raw = json.load(f)
            self._entries = {k: DatasetEntry(**v) for k, v in raw.items()}
            logger.info("Catalogue chargé : %d datasets", len(self._entries))

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w") as f:
            json.dump({k: asdict(v) for k, v in self._entries.items()}, f, indent=2)
        logger.info("Catalogue sauvegardé : %s", self._path)

    def register(self, entry: DatasetEntry) -> None:
        self._entries[entry.name] = entry
        logger.info("Dataset enregistré : %s [%s]", entry.name, entry.layer)

    def get(self, name: str) -> DatasetEntry | None:
        return self._entries.get(name)

    def list_by_layer(self, layer: str) -> list[DatasetEntry]:
        return [e for e in self._entries.values() if e.layer == layer]

    def list_pii(self) -> list[DatasetEntry]:
        return [e for e in self._entries.values() if e.contains_pii]

    def initialize_cicids_catalog(self) -> None:
        entries = [
            DatasetEntry("cicids2017_raw", "Fichiers CSV bruts CICIDS2017", "UNB", "raw", "csv",
                         "data/raw/", contains_pii=True, pii_fields=["src_ip", "dst_ip"],
                         tags=["cicids2017", "network", "raw"]),
            DatasetEntry("cicids2017_processed", "Données nettoyées et validées", "ETL pipeline",
                         "processed", "parquet", "data/processed/", contains_pii=True,
                         pii_fields=["src_ip", "dst_ip"], tags=["cicids2017", "clean"]),
            DatasetEntry("mart_ml", "Features ML-ready pour entraînement", "Gold pipeline",
                         "gold", "parquet", "data/gold/mart_ml.parquet", contains_pii=False,
                         tags=["ml", "features", "gold"]),
            DatasetEntry("mart_business", "Agrégats horaires pour dashboard", "Gold pipeline",
                         "gold", "parquet", "data/gold/mart_business.parquet", contains_pii=False,
                         tags=["business", "dashboard", "gold"]),
        ]
        for e in entries:
            self.register(e)
        self.save()
