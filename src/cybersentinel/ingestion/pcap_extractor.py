from __future__ import annotations

from pathlib import Path

import pandas as pd

from cybersentinel.core.exceptions import IngestionError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)

# Mapping colonnes brutes CICIDS2017 → noms normalisés
CICIDS_COLUMN_MAP = {
    " Destination Port": "dst_port",
    " Flow Duration": "flow_duration",
    " Total Fwd Packets": "total_fwd_packets",
    " Total Backward Packets": "total_bwd_packets",
    " Total Length of Fwd Packets": "total_length_fwd_packets",
    " Total Length of Bwd Packets": "total_length_bwd_packets",
    " Fwd Packet Length Max": "fwd_packet_length_max",
    " Fwd Packet Length Min": "fwd_packet_length_min",
    " Fwd Packet Length Mean": "fwd_packet_length_mean",
    " Bwd Packet Length Max": "bwd_packet_length_max",
    " Flow Bytes/s": "flow_bytes_per_s",
    " Flow Packets/s": "flow_packets_per_s",
    " Flow IAT Mean": "flow_iat_mean",
    " SYN Flag Count": "syn_flag_count",
    " ACK Flag Count": "ack_flag_count",
    " FIN Flag Count": "fin_flag_count",
    " RST Flag Count": "rst_flag_count",
    " Label": "label",
}


class PcapExtractor:
    """Lit les fichiers CSV CICIDS2017, normalise les colonnes et retourne un DataFrame."""

    def __init__(self, raw_dir: str | Path = "data/raw") -> None:
        self._raw_dir = Path(raw_dir)

    def extract_csv(self, filename: str) -> pd.DataFrame:
        path = self._raw_dir / filename
        if not path.exists():
            raise IngestionError(f"Fichier introuvable : {path}")

        logger.info("Lecture CSV : %s", path)
        try:
            df = pd.read_csv(path, low_memory=False)
        except Exception as exc:
            raise IngestionError(f"Erreur lecture CSV {path}: {exc}") from exc

        # Renommer les colonnes connues
        df = df.rename(columns={k: v for k, v in CICIDS_COLUMN_MAP.items() if k in df.columns})
        df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

        # Normaliser le label
        if "label" in df.columns:
            df["label"] = df["label"].str.strip()
            df["is_attack"] = df["label"] != "BENIGN"

        logger.info("Extrait %d lignes, %d colonnes depuis %s", len(df), len(df.columns), filename)
        return df

    def extract_all(self) -> pd.DataFrame:
        """Concatène tous les CSV du dossier raw/."""
        frames = []
        for csv_file in sorted(self._raw_dir.glob("*.csv")):
            try:
                frames.append(self.extract_csv(csv_file.name))
            except IngestionError as exc:
                logger.warning("Skipping %s : %s", csv_file.name, exc)

        if not frames:
            raise IngestionError(f"Aucun CSV trouvé dans {self._raw_dir}")

        df = pd.concat(frames, ignore_index=True)
        logger.info("Total extrait : %d lignes", len(df))
        return df
