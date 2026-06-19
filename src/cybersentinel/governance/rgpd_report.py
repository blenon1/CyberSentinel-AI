from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from cybersentinel.core.logger import get_logger
from cybersentinel.governance.access_policy import AccessPolicy
from cybersentinel.governance.data_catalog import DataCatalog

logger = get_logger(__name__)


class RGPDReportGenerator:
    """Génère un rapport de conformité RGPD au format JSON et Markdown."""

    def __init__(
        self,
        catalog: DataCatalog | None = None,
        policy: AccessPolicy | None = None,
        output_dir: str | Path = "docs",
    ) -> None:
        self._catalog = catalog or DataCatalog()
        self._policy = policy or AccessPolicy()
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self) -> dict:
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project": "CyberSentinel AI",
            "responsable_traitement": "Équipe CyberSentinel AI",
            "finalite": "Détection de cyberattaques en temps réel à des fins de recherche",
            "base_legale": "Intérêt légitime (sécurité des systèmes d'information)",
            "donnees_personnelles": self._pii_summary(),
            "mesures_techniques": self._technical_measures(),
            "politique_acces": self._policy.policy_matrix(),
            "retention": {
                "raw": "90 jours",
                "processed": "1 an",
                "gold": "3 ans",
                "quarantine": "30 jours",
            },
            "transferts_hors_ue": "Aucun (traitement local ou AWS eu-west-3)",
            "droits_personnes": [
                "Droit d'accès (Art. 15 RGPD)",
                "Droit de rectification (Art. 16)",
                "Droit à l'effacement (Art. 17)",
                "Droit à la portabilité (Art. 20)",
            ],
        }
        return report

    def _pii_summary(self) -> list[dict]:
        pii_datasets = self._catalog.list_pii()
        return [
            {
                "dataset": d.name,
                "layer": d.layer,
                "champs_pii": d.pii_fields,
                "anonymisation": "SHA-256 + sel fixe avant gold",
            }
            for d in pii_datasets
        ]

    def _technical_measures(self) -> list[str]:
        return [
            "Pseudonymisation des adresses IP (SHA-256 + sel)",
            "Chiffrement des données au repos (MinIO/S3 SSE)",
            "Contrôle d'accès RBAC sur les couches de données",
            "Journalisation de tous les accès",
            "Politique de rétention des données définie",
            "Données entraînement uniquement issues de CICIDS2017 (dataset public)",
        ]

    def save_json(self) -> Path:
        report = self.generate()
        path = self._output_dir / "rgpd_report.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        logger.info("Rapport RGPD JSON sauvegardé : %s", path)
        return path

    def save_markdown(self) -> Path:
        report = self.generate()
        path = self._output_dir / "governance_rgpd.md"
        lines = [
            "# Rapport de Conformité RGPD — CyberSentinel AI",
            f"\n> Généré le {report['generated_at']}\n",
            f"**Projet :** {report['project']}  ",
            f"**Responsable :** {report['responsable_traitement']}  ",
            f"**Finalité :** {report['finalite']}  ",
            f"**Base légale :** {report['base_legale']}  ",
            "\n## Données à Caractère Personnel\n",
        ]
        for d in report["donnees_personnelles"]:
            lines.append(f"- **{d['dataset']}** ({d['layer']}) : `{', '.join(d['champs_pii'])}` — {d['anonymisation']}")

        lines += ["\n## Mesures Techniques\n"]
        for m in report["mesures_techniques"]:
            lines.append(f"- {m}")

        lines += ["\n## Durées de Rétention\n"]
        for layer, duration in report["retention"].items():
            lines.append(f"- **{layer}** : {duration}")

        lines += ["\n## Droits des Personnes\n"]
        for right in report["droits_personnes"]:
            lines.append(f"- {right}")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        logger.info("Rapport RGPD Markdown sauvegardé : %s", path)
        return path
