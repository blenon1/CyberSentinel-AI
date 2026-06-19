from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class StorageSettings(BaseSettings):
    backend: Literal["minio", "s3"] = "minio"

    # Deux zones distinctes — Data Lake (ingestion) et Data Warehouse (analytique/ML)
    datalake_bucket: str = "cybersentinel-datalake"
    warehouse_bucket: str = "cybersentinel-warehouse"

    # MinIO
    minio_endpoint: str = "http://minio:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False

    # AWS S3
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "eu-west-3"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class PostgresSettings(BaseSettings):
    host: str = "postgres"
    port: int = 5432
    db: str = "cybersentinel"
    user: str = "cybersentinel"
    password: str = "cybersentinel"

    model_config = SettingsConfigDict(
        env_prefix="POSTGRES_", env_file=".env", extra="ignore"
    )

    @property
    def dsn(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"


class MongoSettings(BaseSettings):
    uri: str = "mongodb://mongo:27017"
    db: str = "cybersentinel"

    model_config = SettingsConfigDict(
        env_prefix="MONGO_", env_file=".env", extra="ignore"
    )


class KafkaSettings(BaseSettings):
    bootstrap_servers: str = "kafka:9092"
    topic_raw: str = "cybersentinel.logs.raw"
    topic_processed: str = "cybersentinel.logs.processed"
    group_id: str = "cybersentinel-consumer"

    model_config = SettingsConfigDict(
        env_prefix="KAFKA_", env_file=".env", extra="ignore"
    )


class MLflowSettings(BaseSettings):
    tracking_uri: str = "http://mlflow:5000"
    experiment_name: str = "cybersentinel-detection"
    registered_model_name: str = "cybersentinel-classifier"

    model_config = SettingsConfigDict(
        env_prefix="MLFLOW_", env_file=".env", extra="ignore"
    )


class AppSettings(BaseSettings):
    env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    storage: StorageSettings = Field(default_factory=StorageSettings)
    postgres: PostgresSettings = Field(default_factory=PostgresSettings)
    mongo: MongoSettings = Field(default_factory=MongoSettings)
    kafka: KafkaSettings = Field(default_factory=KafkaSettings)
    mlflow: MLflowSettings = Field(default_factory=MLflowSettings)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    return AppSettings()
