from __future__ import annotations

import hashlib
import re

import pandas as pd

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)

_IP_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IP_COLUMNS = ["src_ip", "dst_ip", "source_ip", "destination_ip"]


def _hash_ip(ip: str, salt: str = "cybersentinel") -> str:
    """Pseudonymise une IP par SHA-256 + sel fixe (reproductible pour les analyses)."""
    raw = f"{salt}:{ip}".encode()
    return "ip_" + hashlib.sha256(raw).hexdigest()[:12]


class Anonymizer:
    """Anonymise les données personnelles (IPs) avant stockage ou export."""

    def __init__(self, salt: str = "cybersentinel", ip_columns: list[str] | None = None) -> None:
        self._salt = salt
        self._ip_cols = ip_columns or _IP_COLUMNS

    def anonymize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in self._ip_cols:
            if col in df.columns:
                df[col] = df[col].astype(str).apply(lambda ip: _hash_ip(ip, self._salt))
                logger.info("Colonne anonymisée : %s", col)
        return df

    def anonymize_dict(self, record: dict) -> dict:
        result = dict(record)
        for col in self._ip_cols:
            if col in result:
                result[col] = _hash_ip(str(result[col]), self._salt)
        return result

    def anonymize_text(self, text: str) -> str:
        """Remplace toutes les IPs dans un texte libre."""
        return _IP_PATTERN.sub(lambda m: _hash_ip(m.group(), self._salt), text)
