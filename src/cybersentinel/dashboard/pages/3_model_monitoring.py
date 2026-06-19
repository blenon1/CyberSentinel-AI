from __future__ import annotations

import streamlit as st

from cybersentinel.dashboard.components.charts import metrics_bar

st.set_page_config(page_title="Monitoring Modèles", layout="wide")
st.title("🤖 Monitoring des Modèles MLflow")


@st.cache_data(ttl=120)
def load_model_info() -> list[dict]:
    try:
        from cybersentinel.ml.model_registry import ModelRegistry
        registry = ModelRegistry()
        return registry.list_production_models()
    except Exception:
        return []


productions = load_model_info()

if not productions:
    st.warning("Aucun modèle en Production dans MLflow. Lancez d'abord l'entraînement.")
    st.stop()

for model in productions:
    with st.expander(f"🏆 {model['name']} — v{model['version']} ({model['stage']})", expanded=True):
        col1, col2 = st.columns(2)
        col1.write(f"**Run ID :** `{model['run_id']}`")
        col2.write(f"**Stage :** {model['stage']}")

        try:
            from cybersentinel.ml.model_registry import ModelRegistry
            registry = ModelRegistry()
            metrics = registry.get_run_metrics(model["run_id"])
            if metrics:
                metric_cols = st.columns(len(metrics))
                for i, (k, v) in enumerate(metrics.items()):
                    metric_cols[i].metric(k.upper(), f"{v:.4f}")
                st.plotly_chart(metrics_bar(metrics), use_container_width=True)
        except Exception as exc:
            st.error(f"Impossible de charger les métriques : {exc}")
