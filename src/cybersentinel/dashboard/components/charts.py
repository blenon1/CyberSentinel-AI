from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def attack_pie_chart(df: pd.DataFrame) -> go.Figure:
    counts = df["label"].value_counts().reset_index()
    counts.columns = ["label", "count"]
    return px.pie(
        counts, names="label", values="count",
        title="Répartition des types de trafic",
        color_discrete_sequence=px.colors.qualitative.Set3,
    )


def attack_timeline(df: pd.DataFrame, time_col: str = "hour_bucket") -> go.Figure:
    if time_col not in df.columns:
        return go.Figure()
    ts = df.groupby([time_col, "is_attack"])["event_count"].sum().reset_index()
    ts["type"] = ts["is_attack"].astype(bool).map({True: "Attaque", False: "Bénin"})
    return px.area(
        ts, x=time_col, y="event_count", color="type",
        title="Évolution temporelle des événements",
        color_discrete_map={"Attaque": "#EF553B", "Bénin": "#00CC96"},
    )


def metrics_bar(metrics: dict[str, float]) -> go.Figure:
    labels = list(metrics.keys())
    values = [round(v, 4) for v in metrics.values()]
    fig = go.Figure(go.Bar(x=labels, y=values, marker_color="#636EFA"))
    fig.update_layout(title="Métriques du modèle", yaxis_range=[0, 1])
    return fig


def confusion_matrix_heatmap(cm: list[list[int]]) -> go.Figure:
    labels = ["Bénin", "Attaque"]
    fig = px.imshow(
        cm, x=labels, y=labels, text_auto=True,
        title="Matrice de confusion",
        color_continuous_scale="Blues",
    )
    fig.update_xaxes(title="Prédit")
    fig.update_yaxes(title="Réel")
    return fig


def top_attacks_bar(df: pd.DataFrame) -> go.Figure:
    mask = df["is_attack"].astype(bool)
    attacks = df.loc[mask, "label"].value_counts().head(10).reset_index()
    attacks.columns = ["label", "count"]
    return px.bar(
        attacks, x="count", y="label", orientation="h",
        title="Top 10 des types d'attaques",
        color="count", color_continuous_scale="Reds",
    )
