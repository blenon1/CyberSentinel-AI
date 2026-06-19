"""Point d'entrée principal du dashboard CyberSentinel AI."""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="CyberSentinel AI",
    page_icon="shield",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Auto-refresh sidebar ──────────────────────────────────────────────────────
with st.sidebar:
    st.header("Controles")
    auto_refresh = st.toggle("Auto-refresh", value=True)
    refresh_interval = st.select_slider(
        "Intervalle", options=[15, 30, 60, 120, 300], value=30,
        format_func=lambda x: f"{x}s"
    )
    if st.button("Actualiser maintenant"):
        st.cache_data.clear()
        st.rerun()
    st.divider()
    st.caption("Navigation")
    st.success("Selectionnez une page ci-dessus.")

# ── Statut des donnees ────────────────────────────────────────────────────────
mart_ml_path = Path("data/gold/mart_ml.parquet")

data_age_s: float | None = None
if mart_ml_path.exists():
    mtime = mart_ml_path.stat().st_mtime
    data_age_s = time.time() - mtime
    last_update = datetime.fromtimestamp(mtime).strftime("%H:%M:%S")
    is_fresh = data_age_s < 600
    status_badge = "LIVE" if is_fresh else "Stale"
    status_label = f"{status_badge} — mis a jour a {last_update}"
else:
    status_label = "Pas de donnees — lancez le pipeline"

# ── En-tete ───────────────────────────────────────────────────────────────────
left, right = st.columns([3, 1])
with left:
    st.title("CyberSentinel AI — Dashboard")
with right:
    st.markdown(
        f"<div style='text-align:right;padding-top:20px'>{status_label}</div>",
        unsafe_allow_html=True,
    )

st.markdown("""
Plateforme de **detection de cyberattaques en temps reel** basee sur CICIDS2017.
Naviguez entre les pages via le menu lateral.
""")

# ── KPIs rapides ─────────────────────────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)
col1.metric("API Status", "Online")
col2.metric("Modele actif", "@production")
col3.metric("Dataset", "CICIDS2017")
if data_age_s is not None:
    age_str = f"{int(data_age_s // 60)} min" if data_age_s >= 60 else f"{int(data_age_s)} s"
    col4.metric("Fraicheur donnees", age_str)
else:
    col4.metric("Fraicheur donnees", "—")

# ── Streaming guide ───────────────────────────────────────────────────────────
with st.expander("Lancer le streaming automatique", expanded=not mart_ml_path.exists()):
    st.code(
        "MINIO_ENDPOINT=http://localhost:9000 \\\n"
        "MONGO_URI=mongodb://localhost:27017 \\\n"
        "MLFLOW_TRACKING_URI=http://localhost:5001 \\\n"
        "MLFLOW_S3_ENDPOINT_URL=http://localhost:9000 \\\n"
        "AWS_ACCESS_KEY_ID=minioadmin AWS_SECRET_ACCESS_KEY=minioadmin \\\n"
        "PYTHONPATH=src .venv/bin/python -m cybersentinel.main stream \\\n"
        "  --batch-size 2000 --interval 300 --threshold 24000",
        language="bash",
    )
    st.caption(
        "Produit 2 000 events toutes les 5 min — "
        "pipeline ETL+Marts declenche automatiquement a 24 000 events (12 lots)."
    )

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(refresh_interval)
    st.cache_data.clear()
    st.rerun()
