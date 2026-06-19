from __future__ import annotations

import hashlib
import os
import re
import zipfile
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from cybersentinel.core.exceptions import IngestionError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)

# Page officielle UNB CICIDS2017
_UNB_PAGE = "https://www.unb.ca/cic/datasets/ids-2017.html"

# Noms des 8 fichiers CSV attendus (sans le .zip)
CICIDS2017_CSV_FILES = [
    "Monday-WorkingHours.pcap_ISCX.csv",
    "Tuesday-WorkingHours.pcap_ISCX.csv",
    "Wednesday-workingHours.pcap_ISCX.csv",
    "Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv",
    "Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv",
    "Friday-WorkingHours-Morning.pcap_ISCX.csv",
    "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv",
    "Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv",
]

# Kaggle dataset slug officiel
_KAGGLE_DATASET = "cic/intrusion-detection-evaluation-dataset-cicids2017"


class CICIDSDownloader:
    """Télécharge les fichiers CSV CICIDS2017 depuis plusieurs sources.

    Stratégie (dans l'ordre) :
    1. Fichiers déjà présents localement → rien à faire
    2. Kaggle API (si KAGGLE_USERNAME + KAGGLE_KEY définis)
    3. URL directe fournie via CICIDS_DOWNLOAD_URL (ZIP ou CSV)
    4. Scraping de la page UNB pour extraire les liens disponibles

    Après téléchargement, extrait les ZIP et valide la présence des CSV.
    """

    def __init__(self, output_dir: str | Path = "data/raw") -> None:
        self._out = Path(output_dir)
        self._out.mkdir(parents=True, exist_ok=True)
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "Mozilla/5.0 CyberSentinel-AI/1.0"})

    # ── Public API ─────────────────────────────────────────────────────────────

    def download_dataset(self) -> list[Path]:
        """Point d'entrée principal : retourne les CSV disponibles dans output_dir."""
        existing = self._check_existing()
        if existing:
            logger.info("%d fichiers CSV déjà présents — pas de téléchargement.", len(existing))
            return existing

        # 1. Kaggle
        if os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"):
            logger.info("Tentative via Kaggle API…")
            try:
                paths = self._download_kaggle()
                if paths:
                    return paths
            except Exception as exc:
                logger.warning("Kaggle API échouée : %s — essai source suivante.", exc)

        # 2. URL directe configurée
        direct_url = os.environ.get("CICIDS_DOWNLOAD_URL", "").strip()
        if direct_url:
            logger.info("Tentative via URL directe : %s", direct_url)
            try:
                paths = self._download_direct(direct_url)
                if paths:
                    return paths
            except Exception as exc:
                logger.warning("URL directe échouée : %s — essai scraping.", exc)

        # 3. Scraping UNB
        logger.info("Tentative via scraping UNB : %s", _UNB_PAGE)
        try:
            paths = self._download_via_scraping()
            if paths:
                return paths
        except Exception as exc:
            logger.warning("Scraping UNB échoué : %s", exc)

        raise IngestionError(
            "Aucune source disponible.\n"
            "  Option 1 — Kaggle : définir KAGGLE_USERNAME et KAGGLE_KEY\n"
            "  Option 2 — URL directe : définir CICIDS_DOWNLOAD_URL=<url_du_zip>\n"
            "  Option 3 — Manuel : placer les CSV dans data/raw/ et relancer"
        )

    def download_single(self, url: str, filename: str, expected_md5: str | None = None) -> Path:
        """Télécharge un fichier unique avec vérification MD5 optionnelle."""
        dest = self._out / filename
        if dest.exists():
            logger.info("Déjà présent : %s", dest.name)
            return dest
        self._fetch(url, dest, desc=filename)
        if expected_md5:
            self._verify_md5(dest, expected_md5)
        return dest

    # ── Sources ────────────────────────────────────────────────────────────────

    def _download_kaggle(self) -> list[Path]:
        """Télécharge via l'API Kaggle officielle."""
        try:
            import kaggle  # noqa: PLC0415
            kaggle.api.authenticate()
        except ImportError as exc:
            raise IngestionError("Package 'kaggle' non installé.") from exc

        logger.info("Kaggle : téléchargement du dataset %s…", _KAGGLE_DATASET)
        kaggle.api.dataset_download_files(
            _KAGGLE_DATASET,
            path=str(self._out),
            unzip=True,
            quiet=False,
        )
        # Les CSV peuvent être dans un sous-dossier
        self._flatten_csvs()
        return self._check_existing()

    def _download_direct(self, url: str) -> list[Path]:
        """Télécharge depuis une URL directe (ZIP ou CSV individuel)."""
        parsed = urlparse(url)
        filename = Path(parsed.path).name or "cicids2017_download"
        dest = self._out / filename

        self._fetch(url, dest, desc=filename)

        if filename.endswith(".zip"):
            self._extract_zip(dest)
            dest.unlink(missing_ok=True)

        self._flatten_csvs()
        return self._check_existing()

    def _download_via_scraping(self) -> list[Path]:
        """Scrape la page UNB pour trouver des liens de téléchargement."""
        logger.info("Scraping : GET %s", _UNB_PAGE)
        try:
            resp = self._session.get(_UNB_PAGE, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise IngestionError(f"Impossible d'accéder à {_UNB_PAGE}: {exc}") from exc

        soup = BeautifulSoup(resp.text, "html.parser")
        links = self._extract_download_links(soup, _UNB_PAGE)

        if not links:
            logger.warning("Scraping : aucun lien de téléchargement CSV/ZIP trouvé sur %s", _UNB_PAGE)
            raise IngestionError("Aucun lien téléchargeable trouvé — la page UNB nécessite peut-être une inscription.")

        downloaded: list[Path] = []
        for url, name in links:
            try:
                dest = self._out / name
                if dest.exists():
                    downloaded.append(dest)
                    continue
                self._fetch(url, dest, desc=name)
                if name.endswith(".zip"):
                    self._extract_zip(dest)
                    dest.unlink(missing_ok=True)
                else:
                    downloaded.append(dest)
            except Exception as exc:
                logger.warning("Échec téléchargement %s : %s", name, exc)

        self._flatten_csvs()
        return self._check_existing()

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _extract_download_links(self, soup: BeautifulSoup, base_url: str) -> list[tuple[str, str]]:
        """Extrait tous les liens vers des fichiers CSV ou ZIP depuis une page HTML."""
        links = []
        for tag in soup.find_all("a", href=True):
            href: str = str(tag["href"])
            full = href if href.startswith("http") else urljoin(base_url, href)
            name = Path(urlparse(full).path).name
            if re.search(r"\.(csv|zip)$", name, re.IGNORECASE):
                links.append((full, name))
                logger.debug("Lien trouvé : %s → %s", name, full)

        # Dédoublonnage par nom de fichier
        seen: set[str] = set()
        unique = []
        for url, name in links:
            if name not in seen:
                seen.add(name)
                unique.append((url, name))
        return unique

    def _fetch(
        self,
        url: str,
        dest: Path,
        desc: str = "",
        progress_cb: Callable[[int], None] | None = None,
    ) -> None:
        """Télécharge un fichier avec barre de progression tqdm."""
        logger.info("Téléchargement : %s → %s", url, dest.name)
        try:
            with self._session.get(url, stream=True, timeout=300) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("content-length", 0)) or None
                with (
                    open(dest, "wb") as f,
                    tqdm(
                        total=total,
                        unit="B",
                        unit_scale=True,
                        unit_divisor=1024,
                        desc=desc[:40],
                        leave=False,
                    ) as bar,
                ):
                    for chunk in resp.iter_content(chunk_size=65536):
                        f.write(chunk)
                        bar.update(len(chunk))
                        if progress_cb:
                            progress_cb(len(chunk))
        except requests.RequestException as exc:
            dest.unlink(missing_ok=True)
            raise IngestionError(f"Erreur téléchargement {url}: {exc}") from exc

        size_mb = dest.stat().st_size / 1_048_576
        logger.info("Téléchargé : %s (%.1f MB)", dest.name, size_mb)

    def _extract_zip(self, zip_path: Path) -> None:
        """Extrait un ZIP dans le dossier de sortie."""
        logger.info("Extraction : %s", zip_path.name)
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = zf.namelist()
            csv_members = [m for m in members if m.lower().endswith(".csv")]
            logger.info("ZIP contient %d CSV sur %d fichiers", len(csv_members), len(members))
            for member in csv_members:
                zf.extract(member, self._out)

    def _flatten_csvs(self) -> None:
        """Remonte les CSV imbriqués dans des sous-dossiers vers output_dir."""
        for csv in self._out.rglob("*.csv"):
            if csv.parent != self._out:
                target = self._out / csv.name
                if not target.exists():
                    csv.rename(target)
                    logger.debug("Déplacé : %s → %s", csv, target)
                else:
                    csv.unlink()

    def _check_existing(self) -> list[Path]:
        """Retourne les CSV CICIDS2017 déjà présents dans output_dir."""
        found = []
        for csv in self._out.glob("*.csv"):
            if any(
                name.lower() in csv.name.lower()
                for name in ["monday", "tuesday", "wednesday", "thursday", "friday", "iscx"]
            ):
                found.append(csv)
        if found:
            logger.info(
                "CSV CICIDS2017 présents (%d) : %s",
                len(found),
                [p.name for p in found],
            )
        return sorted(found)

    @staticmethod
    def _verify_md5(path: Path, expected: str) -> None:
        md5 = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                md5.update(chunk)
        if md5.hexdigest() != expected:
            path.unlink()
            raise IngestionError(f"Checksum MD5 invalide pour {path.name}")
        logger.info("MD5 OK : %s", path.name)


# Rétrocompatibilité — l'ancien nom reste importable
PcapDownloader = CICIDSDownloader
