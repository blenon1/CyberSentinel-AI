from __future__ import annotations

from datetime import datetime, timedelta

from typing import Any

from airflow.decorators import dag, task


@dag(
    dag_id="cybersentinel_ingestion",
    description="Ingestion des logs CICIDS2017 et logs simulés → Mongo + MinIO",
    schedule="@hourly",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["cybersentinel", "ingestion"],
)
def ingestion_dag():

    @task
    def ingest_csv_files() -> int:
        from cybersentinel.ingestion.ingestion_service import IngestionService
        svc = IngestionService()
        return svc.ingest_all_csvs()

    @task
    def ingest_simulated_logs() -> int:
        from cybersentinel.ingestion.ingestion_service import IngestionService
        svc = IngestionService()
        return svc.ingest_simulated_batch(size=500)

    @task
    def log_results(csv_count: Any, sim_count: Any) -> None:
        print(f"Ingestion terminée : {csv_count} CSV + {sim_count} logs simulés")

    csv = ingest_csv_files()
    sim = ingest_simulated_logs()
    log_results(csv, sim)


ingestion_dag()
