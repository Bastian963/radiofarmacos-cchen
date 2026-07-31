"""Panel privado de operación, tránsito, actividad y cobertura."""

from __future__ import annotations

import datetime as dt

import pandas as pd
import plotly.express as px
import streamlit as st

import data_loader as dl
import demo_data
import domain
from auth import require_admin_login
from ui import charts
from ui import components as ui
from ui import export
from ui import maps
from ui.tokens import AMBER, BLUE, COLOR_PRODUCTO, GREEN


def _format_delta(value) -> str | None:
    return None if value is None else f"{value:+.1f}% vs. período anterior"


def _filter_period(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    option = st.segmented_control(
        "Período", ["30 días", "90 días", "Este año", "Personalizado"],
        default="30 días", key="rf_admin_period", width="stretch",
    )
    now = pd.Timestamp.now(tz="UTC")
    if option == "30 días":
        desde, hasta = now - pd.Timedelta(days=30), now
    elif option == "90 días":
        desde, hasta = now - pd.Timedelta(days=90), now
    elif option == "Este año":
        desde, hasta = pd.Timestamp(now.year, 1, 1, tz="UTC"), now
    else:
        col_a, col_b = st.columns(2)
        with col_a:
            d1 = st.date_input("Desde", now.date() - dt.timedelta(days=30), key="rf_admin_desde")
        with col_b:
            d2 = st.date_input("Hasta", now.date(), key="rf_admin_hasta")
        desde = pd.Timestamp(d1, tz="UTC")
        hasta = pd.Timestamp(d2, tz="UTC") + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    dates = df["llegada_dt"] if "llegada_dt" in df else pd.Series(pd.NaT, index=df.index)
    filtered = df[(dates >= desde) & (dates <= hasta)].copy()
    products = ["Todos", *domain.PRODUCTOS_CCHEN, "Otro"]
    product = st.segmented_control("Producto", products, default="Todos", key="rf_admin_product", width="stretch")
    if product != "Todos":
        if product == "Otro":
            filtered = filtered[~filtered.get("radiofarmaco", pd.Series(index=filtered.index)).isin(domain.PRODUCTOS_CCHEN)]
        else:
            filtered = filtered[filtered.get("radiofarmaco") == product]
    return filtered, desde, hasta


def _quality(df: pd.DataFrame, instituciones: pd.DataFrame) -> None:
    ui.sec("Calidad de datos")
    total = max(len(df), 1)
    missing_product = df.get("radiofarmaco", pd.Series(index=df.index)).isna().sum() / total * 100
    missing_activity = df.get("actividad_mbq", pd.Series(index=df.index)).isna().sum() / total * 100
    missing_departure = df.get("salida_dt", pd.Series(index=df.index)).isna().sum() / total * 100
    no_coords = 0
    if not instituciones.empty:
        no_coords = instituciones[["lat", "lon"]].isna().any(axis=1).sum()
    st.dataframe(pd.DataFrame([
        {"Indicador": "Envíos sin radiofármaco", "Valor": f"{missing_product:.1f}%"},
        {"Indicador": "Envíos sin actividad", "Valor": f"{missing_activity:.1f}%"},
        {"Indicador": "Envíos sin hora de salida", "Valor": f"{missing_departure:.1f}%"},
        {"Indicador": "Instituciones sin coordenadas", "Valor": str(no_coords)},
    ]), hide_index=True, width="stretch")


def _dashboard_data(use_demo: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, bool]:
    """Carga datos reales o un fallback sintético completo para analítica."""
    if use_demo:
        envios, instituciones, isotopos = demo_data.dashboard_sintetico()
        return envios, instituciones, isotopos, True
    raw = dl.load_envios()
    if raw.empty:
        envios, instituciones, isotopos = demo_data.dashboard_sintetico()
        return envios, instituciones, isotopos, True
    return raw, dl.load_instituciones_admin(), dl.load_isotopes_all(), False


def render() -> None:
    if not require_admin_login():
        return
    ui.page_header("Panel de distribución", "Operación y trazabilidad de Radiofarmacia CCHEN")
    source = st.segmented_control(
        "Fuente de datos",
        ["Demostración", "Supabase"],
        default="Demostración",
        key="rf_admin_data_source_v2",
        width="stretch",
    )
    requested_demo = source != "Supabase"
    raw, instituciones, isotopes, demo_mode = _dashboard_data(use_demo=requested_demo)
    if demo_mode:
        reason = (
            "Seleccionaste la fuente Demostración."
            if requested_demo
            else "Supabase no entregó envíos y se activó la demostración automáticamente."
        )
        st.warning(
            f"MODO DEMOSTRACIÓN · {reason} Este panel administrativo está usando datos sintéticos. "
            "No representan entregas reales y las acciones de edición están deshabilitadas."
        )
    envios = dl.prep_envios(raw)
    envios = dl.merge_envios_display(envios, instituciones, isotopes)
    if not instituciones.empty:
        region_map = instituciones.set_index("institucion_id")["region"]
        envios["region"] = envios["destino_id"].map(region_map)
    envios = domain.agregar_metricas_envio(envios, isotopes)
    filtered, desde, hasta = _filter_period(envios)
    summary = domain.resumen_periodo(envios, desde, hasta)
    coverage = domain.cobertura_regional(filtered, instituciones)
    deltas = summary.get("deltas", {})
    ui.kpi_row(
        ("Entregas", f"{summary['entregas']:,}", _format_delta(deltas.get("entregas")), BLUE, None),
        ("Actividad total", f"{summary['actividad_gbq']:,.1f} GBq", _format_delta(deltas.get("actividad_gbq")), GREEN, None),
        ("Tránsito mediano", "—" if summary["transito_mediano_h"] is None else f"{summary['transito_mediano_h']:.1f} h", _format_delta(deltas.get("transito_mediano_h")), AMBER, None),
        ("Cobertura", f"{int((coverage['n_envios'] > 0).sum())}/16", _format_delta(deltas.get("cobertura")), BLUE, None),
    )

    ui.sec("Cobertura territorial")
    tab_inst, tab_cov = st.tabs(["Instituciones y rutas", "Cobertura regional"])
    with tab_inst:
        maps.mapa_instituciones(filtered, instituciones)
    with tab_cov:
        maps.mapa_cobertura(coverage)
    gaps = coverage.loc[coverage["n_envios"] == 0, "region"].tolist()
    st.info("Regiones sin entregas en el período: " + (", ".join(gaps) if gaps else "ninguna"))

    ui.sec("Tránsito y decaimiento")
    usable = filtered.dropna(subset=["transito_h", "radiofarmaco"])
    col_box, col_decay = st.columns(2)
    with col_box:
        if usable.empty:
            st.info("Sin datos de tránsito.")
        else:
            st.plotly_chart(charts.box_por_producto(usable, valor="transito_h", producto="radiofarmaco"))
    with col_decay:
        decay = usable.dropna(subset=["pct_restante"])
        if decay.empty:
            st.info("Sin datos de actividad para estimar decaimiento.")
        else:
            st.plotly_chart(charts.scatter_transito_decaimiento(decay))
    worst = usable.sort_values("pct_restante", na_position="last").head(10)
    if not worst.empty:
        st.dataframe(worst[[c for c in ("destino", "radiofarmaco", "transito_h", "pct_restante") if c in worst]], hide_index=True, width="stretch")

    ui.sec("Actividad entregada")
    activity = filtered.dropna(subset=["llegada_dt", "actividad_mbq"]).copy()
    col_month, col_hosp = st.columns(2)
    with col_month:
        monthly = activity.copy()
        monthly["mes"] = monthly["llegada_dt"].dt.tz_convert("America/Santiago").dt.strftime("%Y-%m")
        monthly = monthly.groupby(["mes", "radiofarmaco"], dropna=False)["actividad_mbq"].sum().reset_index()
        monthly["actividad_gbq"] = monthly["actividad_mbq"] / 1000
        if not monthly.empty:
            st.plotly_chart(charts.area_ts(monthly, x="mes", y="actividad_gbq", color="radiofarmaco", color_map=COLOR_PRODUCTO))
    with col_hosp:
        hospital = activity.groupby("destino", dropna=False)["actividad_mbq"].sum().reset_index()
        hospital["actividad_gbq"] = hospital["actividad_mbq"] / 1000
        if not hospital.empty:
            st.plotly_chart(charts.bar_h(hospital, valor="actividad_gbq", categoria="destino"))

    ui.sec("Últimas entregas")
    recent = filtered.sort_values("llegada_dt", ascending=False).head(8)
    feed_cols = [c for c in ("llegada_dt", "destino", "radiofarmaco", "estado", "actividad_mbq") if c in recent]
    st.dataframe(recent[feed_cols], hide_index=True, width="stretch")

    ui.sec("Registro completo")
    registro = filtered.copy()
    if demo_mode:
        registro["origen_datos"] = "Sintético — demostración"
    st.dataframe(registro, hide_index=True, width="stretch", height=420)
    filename = "radiofarmacos_admin_sintetico" if demo_mode else "radiofarmacos"
    export.download_row(registro, f"{filename}_{dt.date.today()}", "admin", sheet_name="Envíos")
    if demo_mode:
        st.info("La edición de estados se habilitará automáticamente cuando existan envíos reales en Supabase.")
    else:
        with st.popover("Cambiar estado", icon=":material/edit_note:"):
            envio_id = st.selectbox("Envío", filtered.get("envio_id", pd.Series(dtype=int)).tolist())
            estado = st.selectbox("Estado", ["entregado", "incidente", "cancelado"])
            if st.button("Guardar estado", type="primary", width="stretch"):
                try:
                    dl.update_envio_estado(int(envio_id), estado)
                    st.success("Estado actualizado.")
                    st.rerun()
                except RuntimeError as exc:
                    st.error(str(exc))
    _quality(filtered, instituciones)
