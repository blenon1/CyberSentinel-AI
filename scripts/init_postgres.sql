-- CyberSentinel AI — Initialisation PostgreSQL

CREATE TABLE IF NOT EXISTS ingestion_stats (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    total_records   INTEGER NOT NULL,
    attack_count    INTEGER NOT NULL,
    benign_count    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS model_runs (
    id              SERIAL PRIMARY KEY,
    run_id          VARCHAR(64) UNIQUE NOT NULL,
    model_name      VARCHAR(128) NOT NULL,
    stage           VARCHAR(32) NOT NULL,
    accuracy        FLOAT,
    f1_score        FLOAT,
    roc_auc         FLOAT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ingestion_stats_ts ON ingestion_stats(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_model_runs_name ON model_runs(model_name);
