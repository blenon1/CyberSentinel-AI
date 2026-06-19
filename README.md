# 🛡️ CyberSentinel AI

> Plateforme Data Engineering + IA de détection de cyberattaques en temps réel
> Dataset : **CICIDS2017** · Stack : Python · FastAPI · Kafka · MinIO/S3 · MLflow · DuckDB · Airflow · Streamlit

---

## Architecture

```text
Logs réseau (CICIDS2017 / simulés)
        ↓
  [Ingestion]  →  MongoDB · PostgreSQL · MinIO (raw/)
        ↓
  [Kafka]      →  topic cybersentinel.logs.raw
        ↓
  [ETL]        →  DataQualityAuditor → processed/ → gold/
        ↓
  [DuckDB]     →  mart_ml.parquet · mart_business.parquet
        ↓
  [MLflow]     →  RandomForest · XGBoost · LightGBM · IsolationForest
        ↓
  [FastAPI]    →  POST /predict  (modèle Production)
        ↓
  [Streamlit]  →  Dashboard KPIs + monitoring
```

## Démarrage rapide

### 1. Copier les variables d'environnement

```bash
cp .env.example .env
```

### 2. Lancer tous les services

```bash
docker compose up -d
```

Services disponibles :

| Service     | URL                                          |
|-------------|----------------------------------------------|
| API FastAPI | <http://localhost:8000/docs>                 |
| Dashboard   | <http://localhost:8501>                      |
| MLflow      | <http://localhost:5000>                      |
| MinIO       | <http://localhost:9001>                      |
| Airflow     | <http://localhost:8080>                      |

### 3. Exécuter le pipeline minimal (local)

```bash
# Installer les dépendances
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Ingestion de logs simulés
python src/cybersentinel/main.py ingest --batch-size 1000

# Pipeline ETL
python src/cybersentinel/main.py etl

# Entraînement ML
python src/cybersentinel/main.py train

# Lancer l'API
python src/cybersentinel/main.py api
```

## Variables d'environnement

| Variable                 | Local (MinIO)             | Production (AWS S3)          |
|--------------------------|---------------------------|------------------------------|
| `STORAGE_BACKEND`        | `minio`                   | `s3`                         |
| `MINIO_ENDPOINT`         | `http://minio:9000`       | —                            |
| `MINIO_ACCESS_KEY`       | `minioadmin`              | —                            |
| `AWS_ACCESS_KEY_ID`      | —                         | `AKIA...`                    |
| `AWS_SECRET_ACCESS_KEY`  | —                         | `xxx`                        |
| `AWS_REGION`             | —                         | `eu-west-3`                  |
| `BUCKET_NAME`            | `cybersentinel`           | `cybersentinel-ai-datalake`  |

> ⚡ Passage MinIO → AWS S3 : changer uniquement `STORAGE_BACKEND=s3` et les clés AWS.

## Modules

| Module         | Rôle                                                       |
|----------------|------------------------------------------------------------|
| `core/`        | Config (pydantic-settings), logger, exceptions             |
| `connectors/`  | StorageClient abstrait, MinIO, S3, Postgres, Mongo         |
| `ingestion/`   | PcapDownloader, LogSimulator, IngestionService             |
| `streaming/`   | KafkaProducer, KafkaConsumer, StreamProcessor              |
| `etl/`         | DataQualityAuditor, RawToProcessed, Gold, Features         |
| `warehouse/`   | DuckDBClient, MartMLBuilder, MartBusinessBuilder           |
| `ml/`          | 4 trainers + ModelEvaluator + ModelRegistry (MLflow)       |
| `api/`         | FastAPI : /health, /predict, /model-info                   |
| `dashboard/`   | Streamlit : vue globale, attaques, monitoring MLflow       |
| `governance/`  | Anonymizer, DataCatalog, AccessPolicy, RGPDReport          |

## Tests

```bash
pytest tests/ -v --cov=src/cybersentinel
```

## API — Exemple de prédiction

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "flow_duration": 12345,
    "total_fwd_packets": 10,
    "total_bwd_packets": 8,
    "total_length_fwd_packets": 1500,
    "total_length_bwd_packets": 900,
    "fwd_packet_length_max": 200,
    "fwd_packet_length_min": 40,
    "fwd_packet_length_mean": 150,
    "bwd_packet_length_max": 180,
    "flow_bytes_per_s": 12000,
    "flow_packets_per_s": 50,
    "flow_iat_mean": 250,
    "syn_flag_count": 1,
    "ack_flag_count": 8,
    "fin_flag_count": 1,
    "rst_flag_count": 0
  }'
```

Réponse :

```json
{
  "label": "BENIGN",
  "is_attack": false,
  "probability": 0.03,
  "risk_level": "LOW",
  "recommendation": "Trafic normal — aucune action requise.",
  "model_name": "random_forest"
}
```

## Gouvernance & RGPD

- Les adresses IP sont **pseudonymisées** (SHA-256 + sel) dès la couche gold
- Un rapport de conformité RGPD est généré automatiquement : `docs/governance_rgpd.md`
- Politique d'accès RBAC simulée par rôle (Admin, DataEngineer, MLEngineer, Analyst, Readonly)

## Structure du projet

```text
cybersentinel-ai/
├── src/cybersentinel/      # Code source principal
│   ├── core/               # Config, logger, exceptions
│   ├── connectors/         # Storage abstrait (MinIO/S3), Postgres, Mongo
│   ├── ingestion/          # Téléchargement CICIDS2017, simulation de logs
│   ├── streaming/          # Kafka producer/consumer/processor
│   ├── etl/                # Qualité, pipelines raw→processed→gold, features
│   ├── warehouse/          # DuckDB, marts ML et business
│   ├── ml/                 # Entraînement, évaluation, registry MLflow
│   ├── api/                # FastAPI REST
│   ├── dashboard/          # Streamlit
│   └── governance/         # RGPD, anonymisation, catalogue
├── airflow/dags/           # DAGs Airflow (ingestion, ETL, training, full)
├── configs/                # YAML de configuration
├── scripts/                # Scripts d'exécution standalone
├── tests/                  # Tests unitaires pytest
├── docs/                   # Documentation technique
├── docker-compose.yml      # Stack complète Docker
└── .env.example            # Template des variables d'environnement
```
