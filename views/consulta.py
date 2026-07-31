"""Consulta pública de trazabilidad por comprobante y lote."""

import streamlit as st

import data_loader as dl
import domain
from ui import components as ui


def render() -> None:
    with st.container(width=620):
        ui.page_header(
            "Consultar una entrega",
            "Ingresa el código del comprobante y el número de lote.",
        )
        codigo_raw = st.text_input("Código RF *", placeholder="RF-1A2B3C4D")
        lote = st.text_input("Número de lote *")
        if not st.button("Consultar", type="primary", width="stretch"):
            st.caption("El código corresponde a los ocho caracteres impresos en el comprobante.")
            return
        codigo = domain.normalizar_codigo_rf(codigo_raw)
        if codigo is None or not lote.strip():
            st.error("Ingresa un código RF válido y el número de lote.")
            return
        try:
            envio = dl.consultar_envio(codigo, lote.strip())
        except RuntimeError:
            st.info("Consulta pública no habilitada todavía.")
            return
        if not envio:
            st.warning("No encontramos una entrega con ese código y número de lote.")
            return

        ui.sec("Trazabilidad")
        salida, llegada = envio.get("salida_dt"), envio.get("llegada_dt")
        transito = domain.horas_transito(salida, llegada)
        actividad_llegada = domain.actividad_decaida(
            envio.get("actividad_mbq"), envio.get("actividad_ref_dt"),
            llegada, envio.get("vida_media_h"),
        )
        with st.container(border=True):
            st.markdown("**Salida de CCHEN**")
            st.write(salida or "Hora no registrada")
            st.markdown("**Llegada a destino**")
            st.write(llegada or "Hora no registrada")
            st.write(f"Destino: {envio.get('destino') or '—'}")
            if transito is not None:
                st.write(f"Tiempo de tránsito: {transito:.1f} h")

        ui.sec("Radiofármaco")
        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Producto", envio.get("producto") or "—", border=True)
        with col_b:
            actividad = envio.get("actividad_mbq")
            if actividad_llegada is not None and actividad:
                restante = actividad_llegada / float(actividad) * 100
                st.metric("Actividad estimada al llegar", f"{actividad_llegada:,.1f} MBq", f"{restante:.1f}% restante", border=True)
            else:
                st.metric("Actividad estimada al llegar", "Sin datos", border=True)
        st.write(f"Condición del embalaje: {envio.get('condicion_embalaje') or '—'}")
        st.write(f"Recibe: {envio.get('cargo_receptor') or 'Cargo no registrado'}")
        ui.estado_badge(envio.get("estado") or "sin estado")
