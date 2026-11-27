"""Dashboard simple para la demo de FreshMart.

La interfaz prioriza claridad: pocas métricas, comparaciones directas y contexto.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
GOLD_DIR = ROOT / "data" / "gold"


@st.cache_data(show_spinner=False)
def load_gold_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Carga las tablas gold para que la demo sea rápida y repetible."""

    performance = pd.read_parquet(GOLD_DIR / "campaign_performance.parquet")
    top_products = pd.read_parquet(GOLD_DIR / "campaign_top_products.parquet")
    acquisition = pd.read_parquet(GOLD_DIR / "customer_acquisition.parquet")
    return performance, top_products, acquisition


def main() -> None:
    st.set_page_config(page_title="FreshMart | Demo", layout="wide")
    st.title("FreshMart | Demo de campaña")
    st.caption("Tablas gold construidas desde raw -> silver -> gold")

    if not (GOLD_DIR / "campaign_performance.parquet").exists():
        st.error("Primero ejecuta el pipeline y construye las tablas gold.")
        st.stop()

    performance, top_products, acquisition = load_gold_tables()

    revenue = performance.groupby("campana", as_index=False)[["revenue_bruto", "revenue_neto"]].sum()
    # La gold usa el nombre original de la campaña (verano_2024, primavera_2024).
    # Para la demo lo normalizamos a un nombre corto y estable en la UI.
    revenue["campana_ui"] = revenue["campana"].str.replace("_2024", "", regex=False)
    acq = acquisition.copy()

    c1, c2, c3, c4 = st.columns(4)
    verano_net = float(revenue.loc[revenue["campana_ui"] == "verano", "revenue_neto"].iloc[0])
    primavera_net = float(revenue.loc[revenue["campana_ui"] == "primavera", "revenue_neto"].iloc[0])
    c1.metric("Revenue neto verano", f"€{verano_net:,.0f}")
    c2.metric("Revenue neto primavera", f"€{primavera_net:,.0f}")
    c3.metric("Clientes nuevos verano", int(acq.loc[acq["campana"] == "verano", "clientes_nuevos"].iloc[0]))
    c4.metric("Clientes nuevos primavera", int(acq.loc[acq["campana"] == "primavera", "clientes_nuevos"].iloc[0]))

    st.subheader("Revenue diario")
    perf_chart = performance.copy()
    perf_chart["fecha"] = pd.to_datetime(perf_chart["fecha"])
    fig = px.line(
        perf_chart,
        x="fecha",
        y="revenue_neto",
        color="campana",
        markers=True,
        title="Revenue neto por día",
    )
    st.plotly_chart(fig, use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.subheader("Top productos verano")
        st.dataframe(
            top_products[top_products["campana"] == "verano"]
            .head(10)[["ranking", "producto_nombre", "marca", "categoria_nombre", "revenue_bruto", "unidades_vendidas"]],
            use_container_width=True,
        )
    with right:
        st.subheader("Top productos primavera")
        st.dataframe(
            top_products[top_products["campana"] == "primavera"]
            .head(10)[["ranking", "producto_nombre", "marca", "categoria_nombre", "revenue_bruto", "unidades_vendidas"]],
            use_container_width=True,
        )

    st.subheader("Resumen de adquisición")
    st.dataframe(acq, use_container_width=True)


if __name__ == "__main__":
    main()
