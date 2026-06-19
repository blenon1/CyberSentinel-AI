from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from cybersentinel.dashboard.components.charts import top_attacks_bar

st.set_page_config(page_title="Analyses des Attaques", layout="wide")

# ── Sidebar refresh ───────────────────────────────────────────────────────────
with st.sidebar:
    auto_refresh = st.toggle("Auto-refresh", value=True, key="refresh_attacks")
    refresh_interval = st.select_slider(
        "Intervalle", options=[15, 30, 60, 120, 300], value=30,
        format_func=lambda x: f"{x}s", key="interval_attacks"
    )
    if st.button("Actualiser", key="btn_attacks"):
        st.cache_data.clear()
        st.rerun()


@st.cache_data(ttl=30)
def load_ml_mart() -> tuple[pd.DataFrame | None, float | None]:
    path = Path("data/gold/mart_ml.parquet")
    if path.exists():
        return pd.read_parquet(path), path.stat().st_mtime
    return None, None


df, mtime = load_ml_mart()

# ── Header ────────────────────────────────────────────────────────────────────
col_title, col_status = st.columns([4, 1])
with col_title:
    st.title("Analyses des Attaques")
with col_status:
    if mtime:
        age = time.time() - mtime
        badge = "LIVE" if age < 600 else "Stale"
        updated = datetime.fromtimestamp(mtime).strftime("%H:%M:%S")
        st.markdown(
            f"<div style='text-align:right;padding-top:22px;font-size:13px'>"
            f"<b>{badge}</b> {updated}</div>",
            unsafe_allow_html=True,
        )

if df is None:
    st.warning("Mart ML non disponible. Lancez : `python -m cybersentinel.main stream`")
    st.stop()

# ── KPIs streaming ────────────────────────────────────────────────────────────
n_total   = len(df)
n_attacks = int(df["is_attack"].sum()) if "is_attack" in df.columns else 0
n_types   = df["label"].nunique() if "label" in df.columns else 0

col1, col2, col3 = st.columns(3)
col1.metric("Flux analysés", f"{n_total:,}")
col2.metric("Attaques", f"{n_attacks:,}", delta=f"{n_attacks/n_total:.1%}" if n_total else "0%")
col3.metric("Types détectés", n_types)

st.divider()

# ── Top attaques ──────────────────────────────────────────────────────────────
attacks_df = df[df["is_attack"] == 1] if "is_attack" in df.columns else pd.DataFrame()

st.subheader("Top 10 des types d'attaques")
if not attacks_df.empty and "label" in attacks_df.columns:
    st.plotly_chart(top_attacks_bar(attacks_df), use_container_width=True)
else:
    st.info("Aucune attaque dans les donnees actuelles.")

st.divider()

# ── Filtre par type ───────────────────────────────────────────────────────────
st.subheader("Filtrer par type de trafic")
if "label" in df.columns:
    labels   = sorted(df["label"].unique().tolist())
    selected = st.multiselect("Types", labels, default=labels[:3])
    filtered = df[df["label"].isin(selected)]

    cols_show = [c for c in ["label", "flow_duration", "flow_bytes_per_s",
                              "syn_flag_count", "is_attack"] if c in filtered.columns]
    st.dataframe(filtered[cols_show].head(500), use_container_width=True)
    st.caption(f"{len(filtered):,} flux affichés")

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(refresh_interval)
    st.cache_data.clear()
    st.rerun()
