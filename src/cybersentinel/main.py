"""Point d'entrée CLI de CyberSentinel AI."""
from __future__ import annotations

import click

from cybersentinel.core.logger import get_logger

logger = get_logger("cybersentinel")


@click.group()
def cli() -> None:
    """CyberSentinel AI — Plateforme de détection de cyberattaques."""


@cli.command()
@click.option("--output-dir", default="data/raw", show_default=True, help="Dossier de destination des CSV")
@click.option("--kaggle-dataset", default=None, help="Slug Kaggle ex: cic/ids-2017 (override)")
@click.option("--url", default=None, envvar="CICIDS_DOWNLOAD_URL", help="URL directe d'un ZIP ou CSV")
def download(output_dir: str, kaggle_dataset: str | None, url: str | None) -> None:
    """Télécharge les CSV CICIDS2017 (Kaggle → URL directe → scraping UNB).

    Sources (dans l'ordre de priorité) :

    \b
    1. Fichiers déjà présents dans --output-dir  → rien à faire
    2. Kaggle API  → définir KAGGLE_USERNAME + KAGGLE_KEY
       Ex : KAGGLE_USERNAME=john KAGGLE_KEY=xxx cybersentinel download
    3. URL directe → --url ou CICIDS_DOWNLOAD_URL=<url_du_zip>
       Ex : cybersentinel download --url https://monserveur.com/cicids2017.zip
    4. Scraping de la page UNB (peut nécessiter une inscription)
    """
    import os
    from cybersentinel.ingestion.pcap_downloader import CICIDSDownloader

    if kaggle_dataset:
        os.environ["KAGGLE_DATASET_OVERRIDE"] = kaggle_dataset
    if url:
        os.environ["CICIDS_DOWNLOAD_URL"] = url

    dl = CICIDSDownloader(output_dir=output_dir)

    click.echo(f"Téléchargement CICIDS2017 → {output_dir}")
    click.echo("Stratégie : Kaggle API → URL directe → Scraping UNB\n")

    try:
        paths = dl.download_dataset()
    except Exception as exc:
        click.echo(f"Erreur : {exc}", err=True)
        raise SystemExit(1)

    click.echo(f"\n✓ {len(paths)} fichier(s) CSV disponibles :")
    for p in paths:
        size_mb = p.stat().st_size / 1_048_576
        click.echo(f"  {p.name:<60}  {size_mb:>8.1f} MB")

    click.echo(f"\nProcédure suivante :")
    click.echo(f"  cybersentinel pipeline   # relance ingestion + ETL + training sur les vrais CSV")


@cli.command()
@click.option("--batch-size", default=500, help="Nombre de logs simulés à ingérer")
def ingest(batch_size: int) -> None:
    """Lance l'ingestion des données."""
    from cybersentinel.ingestion.ingestion_service import IngestionService
    svc = IngestionService()
    n = svc.ingest_simulated_batch(size=batch_size)
    click.echo(f"Ingestion terminée : {n} événements")


@cli.command()
def etl() -> None:
    """Lance le pipeline ETL complet."""
    from cybersentinel.etl.raw_to_processed import RawToProcessedPipeline
    from cybersentinel.etl.processed_to_gold import ProcessedToGoldPipeline
    from cybersentinel.warehouse.mart_ml_builder import MartMLBuilder
    from cybersentinel.warehouse.mart_business_builder import MartBusinessBuilder

    RawToProcessedPipeline().run()
    ProcessedToGoldPipeline().run()
    ml_path = MartMLBuilder().build()
    MartBusinessBuilder().build(ml_path)
    click.echo("ETL terminé")


@cli.command()
def train() -> None:
    """Entraîne tous les modèles et promeut le meilleur."""
    from cybersentinel.ml.train_random_forest import RandomForestTrainer
    from cybersentinel.ml.train_xgboost import XGBoostTrainer
    from cybersentinel.ml.model_registry import ModelRegistry

    results = [RandomForestTrainer().train(), XGBoostTrainer().train()]
    best = ModelRegistry().promote_best_model(results)
    click.echo(f"Modèle promu en Production : {best}")


@cli.command()
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8000)
def api(host: str, port: int) -> None:
    """Lance l'API FastAPI."""
    import uvicorn
    uvicorn.run("cybersentinel.api.app:app", host=host, port=port, reload=False)


@cli.command()
def governance() -> None:
    """Génère le rapport RGPD et initialise le catalogue de données."""
    from cybersentinel.governance.data_catalog import DataCatalog
    from cybersentinel.governance.rgpd_report import RGPDReportGenerator
    catalog = DataCatalog()
    catalog.initialize_cicids_catalog()
    gen = RGPDReportGenerator(catalog=catalog)
    json_path = gen.save_json()
    md_path = gen.save_markdown()
    click.echo(f"Rapport RGPD : {json_path}, {md_path}")


@cli.command()
@click.option("--batch-size", default=500, help="Logs simulés à ingérer")
@click.option("--skip-train", is_flag=True, default=False, help="Ignorer l'entraînement ML")
@click.option("--skip-governance", is_flag=True, default=False, help="Ignorer le rapport RGPD")
def pipeline(batch_size: int, skip_train: bool, skip_governance: bool) -> None:
    """Lance le pipeline complet : ingestion → ETL → training → governance."""
    import sys

    click.echo("━━━ 1/4 Ingestion ━━━")
    from cybersentinel.ingestion.ingestion_service import IngestionService
    svc = IngestionService()
    n_csv = svc.ingest_all_csvs()
    n_sim = svc.ingest_simulated_batch(size=batch_size)
    click.echo(f"    CSV : {n_csv}  |  Simulés : {n_sim} événements")

    click.echo("━━━ 2/4 ETL ━━━")
    from cybersentinel.etl.raw_to_processed import RawToProcessedPipeline
    from cybersentinel.etl.processed_to_gold import ProcessedToGoldPipeline
    from cybersentinel.warehouse.mart_ml_builder import MartMLBuilder
    from cybersentinel.warehouse.mart_business_builder import MartBusinessBuilder
    processed = RawToProcessedPipeline().run()
    if not processed:
        click.echo("    Aucune donnée processed — pipeline arrêté", err=True)
        sys.exit(1)
    gold = ProcessedToGoldPipeline().run()
    if not gold:
        click.echo("    Aucune donnée gold — pipeline arrêté", err=True)
        sys.exit(1)
    ml_path = MartMLBuilder().build()
    MartBusinessBuilder().build(ml_path)
    click.echo(f"    mart_ml → {ml_path}")

    if not skip_train:
        click.echo("━━━ 3/4 Training ML ━━━")
        from cybersentinel.ml.train_random_forest import RandomForestTrainer
        from cybersentinel.ml.train_xgboost import XGBoostTrainer
        from cybersentinel.ml.model_registry import ModelRegistry
        results = [RandomForestTrainer().train(), XGBoostTrainer().train()]
        best = ModelRegistry().promote_best_model(results)
        click.echo(f"    Modèle promu : {best}")
    else:
        click.echo("━━━ 3/4 Training ML — ignoré (--skip-train)")

    if not skip_governance:
        click.echo("━━━ 4/4 Gouvernance RGPD ━━━")
        from cybersentinel.governance.data_catalog import DataCatalog
        from cybersentinel.governance.rgpd_report import RGPDReportGenerator
        catalog = DataCatalog()
        catalog.initialize_cicids_catalog()
        gen = RGPDReportGenerator(catalog=catalog)
        gen.save_json()
        gen.save_markdown()
        click.echo("    Rapport RGPD généré")
    else:
        click.echo("━━━ 4/4 Gouvernance — ignorée (--skip-governance)")

    click.echo("✓ Pipeline complet terminé")


@cli.command()
@click.option("--batch-size", default=2000, help="Événements par lot")
@click.option("--interval", default=300.0, help="Secondes entre les lots (défaut 300 = 5 min)")
@click.option("--threshold", default=24000, help="Déclenche le pipeline ETL+Marts dès N événements")
@click.option("--skip-kafka", is_flag=True, default=False, help="Ne pas publier sur Kafka")
def stream(batch_size: int, interval: float, threshold: int, skip_kafka: bool) -> None:
    """Streaming continu : ingestion toutes les {interval}s, pipeline auto à {threshold} events."""
    import time
    from cybersentinel.ingestion.ingestion_service import IngestionService
    from cybersentinel.ingestion.log_simulator import LogSimulator

    svc = IngestionService()
    simulator = LogSimulator()

    if not skip_kafka:
        from cybersentinel.streaming.kafka_producer import KafkaProducerService
        producer: object | None = KafkaProducerService()
    else:
        producer = None

    total = 0
    batches = 0
    needed = (threshold + batch_size - 1) // batch_size

    click.echo(
        f"Stream démarré — {batch_size} events / {interval}s | "
        f"Pipeline déclenché à {threshold} events ({needed} lots)"
    )

    try:
        while True:
            # 1. Ingestion datalake (bronze/batch/ + bronze/stream/ + MongoDB)
            n = svc.ingest_simulated_batch(size=batch_size)

            # 2. Kafka (optionnel)
            if producer is not None:
                from cybersentinel.streaming.kafka_producer import KafkaProducerService
                events = simulator.generate_batch(batch_size)
                cast_producer: KafkaProducerService = producer  # type: ignore[assignment]
                cast_producer.publish_batch(events)

            total += n
            batches += 1
            pct = min(total / threshold * 100, 100.0)
            bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
            click.echo(f"  [{bar}] {pct:5.1f}%  {total:>7,}/{threshold:,} events  (lot #{batches})")

            if total >= threshold:
                click.echo("\n  ► Seuil atteint — lancement du pipeline automatique...")
                _run_stream_pipeline()
                total = 0
                batches = 0
                click.echo("  ✓ Pipeline terminé — dashboard Streamlit actualisé\n")

            time.sleep(interval)

    except KeyboardInterrupt:
        click.echo("\nStream arrêté.")
    finally:
        if producer is not None:
            from cybersentinel.streaming.kafka_producer import KafkaProducerService
            cast_producer = producer  # type: ignore[assignment]
            cast_producer.flush()


def _run_stream_pipeline() -> None:
    """Déclenche ETL + Marts depuis les données accumulées dans le datalake."""
    import sys
    from cybersentinel.etl.raw_to_processed import RawToProcessedPipeline
    from cybersentinel.etl.processed_to_gold import ProcessedToGoldPipeline
    from cybersentinel.warehouse.mart_ml_builder import MartMLBuilder
    from cybersentinel.warehouse.mart_business_builder import MartBusinessBuilder

    click.echo("    [1/4] bronze → silver (quality audit)...")
    processed = RawToProcessedPipeline().run()
    if not processed:
        click.echo("    ⚠ Aucune donnée bronze — pipeline ignoré", err=True)
        return

    click.echo("    [2/4] silver → gold (feature engineering)...")
    gold = ProcessedToGoldPipeline().run()
    if not gold:
        click.echo("    ⚠ Aucune donnée gold — pipeline ignoré", err=True)
        return

    click.echo("    [3/4] gold → mart_ml...")
    ml_path = MartMLBuilder().build()

    click.echo("    [4/4] mart_ml → mart_business...")
    MartBusinessBuilder().build(ml_path)
    click.echo(f"    → {ml_path.stat().st_size // 1024} KB écrit dans {ml_path}")


if __name__ == "__main__":
    cli()
