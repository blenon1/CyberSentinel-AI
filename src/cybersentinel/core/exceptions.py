class CyberSentinelError(Exception):
    """Base exception for all CyberSentinel errors."""


class StorageError(CyberSentinelError):
    """Raised when a storage operation fails."""


class ConnectionError(CyberSentinelError):
    """Raised when a database / broker connection fails."""


class IngestionError(CyberSentinelError):
    """Raised when log ingestion fails."""


class ETLError(CyberSentinelError):
    """Raised during ETL pipeline execution."""


class DataQualityError(CyberSentinelError):
    """Raised when data does not meet quality thresholds."""


class ModelNotFoundError(CyberSentinelError):
    """Raised when the production model cannot be found in MLflow."""


class PredictionError(CyberSentinelError):
    """Raised when inference fails."""


class ConfigurationError(CyberSentinelError):
    """Raised when a required configuration value is missing or invalid."""
