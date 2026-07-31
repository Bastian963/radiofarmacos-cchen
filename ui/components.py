"""Componentes de presentación compartidos por todas las vistas."""

from __future__ import annotations

import html
import re

import streamlit as st

from ui.tokens import BLUE, ESTADO_BADGE


def _slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-") or "item"


def sec(titulo: str) -> None:
    st.markdown(
        f'<div class="rf-section"><strong>{html.escape(titulo)}</strong></div>',
        unsafe_allow_html=True,
    )


def page_header(titulo: str, bajada: str = "") -> None:
    st.caption("CENTRO CHILENO DE ENERGÍA NUCLEAR")
    st.title(titulo)
    if bajada:
        st.markdown(bajada)


def estado_badge(estado: str) -> None:
    value = str(estado or "sin estado").lower()
    st.badge(value.capitalize(), color=ESTADO_BADGE.get(value, "gray"))


def alerta(texto: str, tono: str = "info") -> None:
    renderer = {
        "info": st.info,
        "warning": st.warning,
        "error": st.error,
        "success": st.success,
    }.get(tono, st.info)
    renderer(texto)


def recibo(referencia: str, filas: list[tuple[str, str]]) -> None:
    rows = "".join(
        '<div class="rf-recibo-row"><span>{}</span><strong>{}</strong></div>'.format(
            html.escape(str(label)), html.escape(str(value))
        )
        for label, value in filas
    )
    st.markdown(
        '<div class="rf-recibo"><div>Comprobante</div>'
        f'<div class="rf-ref-mono">RF-{html.escape(referencia.upper())}</div>{rows}</div>',
        unsafe_allow_html=True,
    )


def stepper(paso: int, total: int, etiqueta: str) -> None:
    avance = 0.0 if total <= 0 else min(max(paso / total, 0.0), 1.0)
    st.progress(avance, text=f"Paso {paso} de {total} · {etiqueta}")


def kpi_row(*tarjetas) -> None:
    """Renderiza (label, valor, delta, accent, spark) en tarjetas nativas."""
    with st.container(horizontal=True, gap="small"):
        for label, valor, delta, accent, spark in tarjetas:
            key = f"kpi-{_slug(str(label))}"
            with st.container(key=key):
                st.metric(
                    str(label),
                    valor,
                    delta=delta,
                    border=True,
                    chart_data=spark if spark is not None and len(spark) else None,
                    chart_type="area",
                )
                if accent and accent != BLUE:
                    st.markdown(
                        f"<style>.st-key-{key} [data-testid='stMetric']"
                        f"{{--kpi-accent:{accent}}}</style>",
                        unsafe_allow_html=True,
                    )
