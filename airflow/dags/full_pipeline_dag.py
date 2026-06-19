from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from airflow.decorators import dag, task


@dag(
    dag_id="cybersentinel_full_pipeline",
    description="Pipeline complet : ingestion → streaming → ETL → qualité → features → training → registry",
    schedule="@daily",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["cybersentinel", "pipeline", "full"],
)
def full_pipeline_dag():

    # ── 1. Ingestion ──────────────────────────────────────────────────────────
    @task
    def step_ingest() -> int:
        from cybersentinel.ingestion.ingestion_service import IngestionService
        svc = IngestionService()
        return svc.ingest_simulated_batch(size=500)

    # ── 2. ETL raw → processed ────────────────────────────────────────────────
    @task
    def step_raw_to_processed(_ingested: Any) -> list[str]:
        from cybersentinel.etl.raw_to_processed import RawToProcessedPipeline
        return RawToProcessedPipeline().run()

    # ── 3. ETL processed → gold ───────────────────────────────────────────────
    @task
    def step_processed_to_gold(processed: Any) -> list[str]:
        from cybersentinel.etl.processed_to_gold import ProcessedToGoldPipeline
        return ProcessedToGoldPipeline().run()

    # ── 4. Build marts ────────────────────────────────────────────────────────
    @task
    def step_build_marts(gold: Any) -> str:
        from cybersentinel.warehouse.mart_ml_builder import MartMLBuilder
        from cybersentinel.warehouse.mart_business_builder import MartBusinessBuilder
        ml_path = MartMLBuilder().build()
        MartBusinessBuilder().build(ml_path)
        return str(ml_path)

    # ── 5. Entraînement ───────────────────────────────────────────────────────
    @task
    def step_train(mart_path: Any) -> str:
        from cybersentinel.ml.train_random_forest import RandomForestTrainer
        from cybersentinel.ml.train_xgboost import XGBoostTrainer
        from cybersentinel.ml.model_registry import ModelRegistry

        results = [
            RandomForestTrainer().train(),
            XGBoostTrainer().train(),
        ]
        registry = ModelRegistry()
        return registry.promote_best_model(results)

    # ── 6. Gouvernance ────────────────────────────────────────────────────────
    @task
    def step_governance(best_model: Any) -> None:
        from cybersentinel.governance.data_catalog import DataCatalog
        from cybersentinel.governance.rgpd_report import RGPDReportGenerator
        catalog = DataCatalog()
        catalog.initialize_cicids_catalog()
        generator = RGPDReportGenerator(catalog=catalog)
        generator.save_json()
        generator.save_markdown()

    ingested = step_ingest()
    processed = step_raw_to_processed(ingested)
    gold = step_processed_to_gold(processed)
    mart = step_build_marts(gold)
    best = step_train(mart)
    step_governance(best)


full_pipeline_dag()
