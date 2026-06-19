from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from airflow.decorators import dag, task


@dag(
    dag_id="cybersentinel_etl",
    description="ETL : raw → processed → gold avec contrôle qualité",
    schedule="@daily",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["cybersentinel", "etl"],
)
def etl_dag():

    @task
    def raw_to_processed() -> list[str]:
        from cybersentinel.etl.raw_to_processed import RawToProcessedPipeline
        pipeline = RawToProcessedPipeline()
        return pipeline.run()

    @task
    def processed_to_gold(processed_keys: Any) -> list[str]:
        from cybersentinel.etl.processed_to_gold import ProcessedToGoldPipeline
        pipeline = ProcessedToGoldPipeline()
        return pipeline.run()

    @task
    def build_ml_mart(gold_keys: Any) -> str:
        from cybersentinel.warehouse.mart_ml_builder import MartMLBuilder
        builder = MartMLBuilder()
        path = builder.build()
        return str(path)

    @task
    def build_business_mart(ml_mart_path: Any) -> str:
        from cybersentinel.warehouse.mart_business_builder import MartBusinessBuilder
        builder = MartBusinessBuilder()
        path = builder.build(ml_mart_path)
        return str(path)

    processed = raw_to_processed()
    gold = processed_to_gold(processed)
    ml_mart = build_ml_mart(gold)
    build_business_mart(ml_mart)


etl_dag()
