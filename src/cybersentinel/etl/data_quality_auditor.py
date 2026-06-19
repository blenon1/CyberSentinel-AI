from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)

REQUIRED_FIELDS = [
    "src_ip", "dst_ip", "protocol", "timestamp",
    "flow_duration", "total_fwd_packets", "total_bwd_packets", "label",
]


@dataclass
class QualityReport:
    total_rows: int = 0
    valid_rows: int = 0
    quarantine_rows: int = 0
    null_violations: dict[str, int] = field(default_factory=dict)
    missing_fields: list[str] = field(default_factory=list)
    infinite_values: dict[str, int] = field(default_factory=dict)
    duplicate_rows: int = 0

    @property
    def quality_score(self) -> float:
        if self.total_rows == 0:
            return 0.0
        return round(self.valid_rows / self.total_rows, 4)

    def summary(self) -> str:
        return (
            f"QualityReport | total={self.total_rows} valid={self.valid_rows} "
            f"quarantine={self.quarantine_rows} score={self.quality_score:.1%}"
        )


class DataQualityAuditor:
    """Vérifie la qualité des données et sépare valides / quarantaine."""

    def __init__(
        self,
        required_fields: list[str] | None = None,
        null_threshold: float = 0.3,
        quarantine_dir: str | Path = "data/quarantine",
    ) -> None:
        self._required = required_fields or REQUIRED_FIELDS
        self._null_threshold = null_threshold
        self._quarantine_dir = Path(quarantine_dir)
        self._quarantine_dir.mkdir(parents=True, exist_ok=True)

    def audit(self, df: pd.DataFrame, dataset_name: str = "dataset") -> tuple[pd.DataFrame, pd.DataFrame, QualityReport]:
        """
        Retourne (df_valid, df_quarantine, report).
        """
        report = QualityReport(total_rows=len(df))
        mask_valid = pd.Series(True, index=df.index)

        # 1. Champs obligatoires manquants
        missing = [f for f in self._required if f not in df.columns]
        report.missing_fields = missing
        if missing:
            logger.warning("Champs obligatoires absents : %s", missing)

        # 2. Valeurs nulles par colonne
        for col in df.columns:
            null_rate = df[col].isna().mean()
            if null_rate > 0:
                report.null_violations[col] = int(df[col].isna().sum())
            if null_rate > self._null_threshold:
                logger.warning("Colonne '%s' : %.1f%% de nulls (seuil=%.1f%%)", col, null_rate * 100, self._null_threshold * 100)

        # 3. Lignes avec nulls dans les champs obligatoires
        present_required = [f for f in self._required if f in df.columns]
        if present_required:
            null_rows = df[present_required].isna().any(axis=1)
            mask_valid &= ~null_rows

        # 4. Valeurs infinies dans les colonnes numériques
        num_cols = df.select_dtypes(include=[np.number]).columns
        for col in num_cols:
            inf_count = np.isinf(df[col]).sum()
            if inf_count > 0:
                report.infinite_values[col] = int(inf_count)
                mask_valid &= ~np.isinf(df[col])

        # 5. Doublons
        dup_mask = df.duplicated()
        report.duplicate_rows = int(dup_mask.sum())
        mask_valid &= ~dup_mask

        df_valid = df[mask_valid].copy()
        df_quarantine = df[~mask_valid].copy()

        report.valid_rows = len(df_valid)
        report.quarantine_rows = len(df_quarantine)

        if not df_quarantine.empty:
            self._save_quarantine(df_quarantine, dataset_name)

        logger.info("%s", report.summary())
        return df_valid, df_quarantine, report

    def _save_quarantine(self, df: pd.DataFrame, name: str) -> None:
        from datetime import datetime, timezone
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = self._quarantine_dir / f"{name}_{ts}.parquet"
        df.to_parquet(path, index=False)
        logger.warning("Quarantaine : %d lignes sauvées → %s", len(df), path)
