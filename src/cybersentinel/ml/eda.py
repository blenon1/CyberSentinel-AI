from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class EDA:
    """Analyse exploratoire rapide du dataset CICIDS2017."""

    def __init__(self, mart_path: str | Path = "data/gold/mart_ml.parquet") -> None:
        self._path = Path(mart_path)
        self._df: pd.DataFrame | None = None

    def load(self) -> pd.DataFrame:
        self._df = pd.read_parquet(self._path)
        logger.info("EDA : %d lignes × %d colonnes chargées", len(self._df), len(self._df.columns))
        return self._df

    @property
    def df(self) -> pd.DataFrame:
        if self._df is None:
            self.load()
        return self._df  # type: ignore[return-value]

    def class_distribution(self) -> pd.Series:
        return self.df["label"].value_counts()

    def attack_ratio(self) -> float:
        return float(self.df["is_attack"].mean())

    def numeric_summary(self) -> pd.DataFrame:
        return self.df.select_dtypes(include=[np.number]).describe().T

    def null_report(self) -> pd.Series:
        return self.df.isna().sum()[self.df.isna().sum() > 0]

    def correlation_top(self, target: str = "is_attack", n: int = 10) -> pd.Series:
        num_df = self.df.select_dtypes(include=[np.number])
        if target not in num_df.columns:
            return pd.Series(dtype=float)
        corr = num_df.corr()[target].drop(target).abs().sort_values(ascending=False)
        return corr.head(n)

    def print_summary(self) -> None:
        print(f"\n{'='*60}")
        print(f"Dataset : {self._path}")
        print(f"Shape   : {self.df.shape}")
        print("\nRépartition des classes :")
        print(self.class_distribution().to_string())
        print(f"\nTaux d'attaques : {self.attack_ratio():.1%}")
        print("\nTop corrélations avec is_attack :")
        print(self.correlation_top().to_string())
        print(f"{'='*60}\n")
