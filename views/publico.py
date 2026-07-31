"""Panel público agregado de distribución de radiofármacos."""

import datetime as dt

import pandas as pd
import streamlit as st

import data_loader as dl
import demo_data
import domain
from ui import charts
from ui import components as ui
from ui import export
from ui import maps
from ui.tokens import COLOR_PRODUCTO


def _periodo(df: pd.DataFrame) -> pd.DataFrame:
    option = st.segmented_control(
        "Período", ["Este año", "Últimos 12 meses", "Todo"],
        default="Últimos 12 meses", width="stretch", key="rf_public_period",
    )
    if df.empty or "llegada_dt" not in df or option == "Todo":
        return df
    now = pd.Timestamp.now(tz="America/Santiago").tz_convert("UTC")
    desde = pd.Timestamp(now.year, 1, 1, tz="UTC") if option == "Este año" else now - pd.DateOffset(months=12)
    return df[df["llegada_dt"] >= desde].copy()


def render() -> None:
    ui.page_header("Distribución de radiofármacos", "Centro Chileno de Energía Nuclear")
    raw = dl.load_envios_publico()
    demo_mode = raw.empty
    if raw.empty:
        raw, instituciones, isotopes = demo_data.dashboard_sintetico()
        st.warning(
            "MODO DEMOSTRACIÓN · Todos los datos de este panel son sintéticos y "
            "se muestran únicamente para probar la visualización. No representan entregas reales."
        )
    else:
        instituciones = dl.load_instituciones_aprobadas()
        isotopes = dl.load_isotopes_all()
    envios = dl.prep_envios(raw)
    envios = dl.merge_envios_display(envios, instituciones, isotopes)
    if not instituciones.empty:
        region_map = instituciones.set_index("institucion_id")["region"]
        envios["region"] = envios["destino_id"].map(region_map)
    envios = domain.agregar_metricas_envio(envios, isotopes)
    filtered = _periodo(envios)
    cobertura = domain.cobertura_regional(filtered, instituciones)
    actividad = pd.to_numeric(filtered.get("actividad_mbq"), errors="coerce").sum() / 1000
    instituciones_n = filtered.get("destino_id", pd.Series(dtype=int)).nunique()
    ui.kpi_row(
        ("Entregas", f"{len(filtered):,}", None, None, None),
        ("Actividad total", f"{actividad:,.1f} GBq", None, None, None),
        ("Instituciones", f"{instituciones_n}", None, None, None),
        ("Cobertura", f"{int((cobertura['n_envios'] > 0).sum())}/16", None, None, None),
    )
    ui.sec("Cobertura territorial")
    tab_inst, tab_cov = st.tabs(["Instituciones", "Regiones"])
    with tab_inst:
        maps.mapa_instituciones(filtered, instituciones)
    with tab_cov:
        maps.mapa_cobertura(cobertura)

    col_product, col_trend = st.columns(2)
    with col_product:
        ui.sec("Entregas por producto")
        counts = filtered.get("radiofarmaco", pd.Series(dtype=str)).fillna("Sin dato").value_counts()
        st.plotly_chart(charts.donut(counts.index, counts.values, color_map=COLOR_PRODUCTO, centro="entregas"))
    with col_trend:
        ui.sec("Tendencia mensual")
        trend = filtered.dropna(subset=["llegada_dt"]).copy()
        trend["mes"] = trend["llegada_dt"].dt.tz_convert("America/Santiago").dt.strftime("%Y-%m")
        trend = trend.groupby(["mes", "radiofarmaco"], dropna=False).size().reset_index(name="entregas")
        st.plotly_chart(charts.area_ts(trend, x="mes", y="entregas", color="radiofarmaco", color_map=COLOR_PRODUCTO))

    ui.sec("Tiempo medio de tránsito por región")
    transit = filtered.dropna(subset=["region", "transito_h"]).groupby("region", as_index=False)["transito_h"].mean()
    if transit.empty:
        st.info("Aún no hay horas de salida suficientes para calcular tránsito.")
    else:
        st.plotly_chart(charts.bar_h(transit, valor="transito_h", categoria="region"))

    ui.sec("Distribución por institución")
    tabla = filtered.groupby("destino", dropna=False).agg(
        entregas=("envio_id", "size"), actividad_mbq=("actividad_mbq", "sum"),
        transito_medio_h=("transito_h", "mean"),
    ).reset_index().rename(columns={"destino": "institucion"})
    if demo_mode:
        tabla["origen_datos"] = "Sintético — demostración"
    st.dataframe(tabla, hide_index=True, width="stretch")
    filename = "distribucion_sintetica" if demo_mode else "distribucion_radiofarmacos"
    export.download_row(tabla, f"{filename}_{dt.date.today()}", "publico", sheet_name="Distribución")
