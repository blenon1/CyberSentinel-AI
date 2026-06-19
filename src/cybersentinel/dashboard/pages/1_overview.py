from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from cybersentinel.dashboard.components.charts import attack_pie_chart, attack_timeline

st.set_page_config(page_title="Vue Generale", layout="wide")

# ── Sidebar refresh ───────────────────────────────────────────────────────────
with st.sidebar:
    auto_refresh = st.toggle("Auto-refresh", value=True, key="refresh_overview")
    refresh_interval = st.select_slider(
        "Intervalle", options=[15, 30, 60, 120, 300], value=30,
        format_func=lambda x: f"{x}s", key="interval_overview"
    )
    if st.button("Actualiser", key="btn_overview"):
        st.cache_data.clear()
        st.rerun()


@st.cache_data(ttl=30)
def load_business_mart() -> tuple[pd.DataFrame | None, float | None]:
    path = Path("data/gold/mart_business.parquet")
    if path.exists():
        return pd.read_parquet(path), path.stat().st_mtime
    return None, None


df, mtime = load_business_mart()

# ── Header ────────────────────────────────────────────────────────────────────
col_title, col_status = st.columns([4, 1])
with col_title:
    st.title("Vue Generale")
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
    st.warning("Donnees non disponibles. Lancez : `python -m cybersentinel.main stream`")
    st.stop()

# ── KPIs ──────────────────────────────────────────────────────────────────────
total_events  = int(df["event_count"].sum())
total_attacks = int(df["attack_count"].sum())
total_benign  = int(df["benign_count"].sum())
attack_rate   = total_attacks / total_events if total_events > 0 else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Evenements totaux",   f"{total_events:,}")
col2.metric("Attaques detectees",  f"{total_attacks:,}", delta=f"{attack_rate:.1%}")
col3.metric("Trafic benin",        f"{total_benign:,}")
col4.metric("Taux d'attaque",      f"{attack_rate:.1%}")

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
col_left, col_right = st.columns(2)
with col_left:
    st.plotly_chart(attack_pie_chart(df), use_container_width=True)
with col_right:
    if "hour_bucket" in df.columns:
        st.plotly_chart(attack_timeline(df), use_container_width=True)
    else:
        st.info("Colonne temporelle non disponible.")

st.subheader("Donnees brutes (100 premieres lignes)")
st.dataframe(df.head(100), use_container_width=True)

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(refresh_interval)
    st.cache_data.clear()
    st.rerun()
