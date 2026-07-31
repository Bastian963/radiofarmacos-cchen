"""Gestión privada de instituciones propuestas y catálogo de productos."""

from __future__ import annotations

import unicodedata

import pandas as pd
import streamlit as st

import data_loader as dl
import domain
from auth import require_admin_login
from ui import components as ui
from ui.maps import centroide_region
from ui.tokens import BLUE


def _norm(texto) -> str:
    value = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(value.split())


def _coords(row) -> tuple[float, float]:
    lat, lon = row.get("lat"), row.get("lon")
    if pd.notna(lat) and pd.notna(lon):
        return float(lat), float(lon)
    code = domain.region_a_codigo(row.get("region"))
    center = centroide_region(code) if code else None
    return center or (-33.45, -70.65)


def render() -> None:
    if not require_admin_login():
        return
    ui.page_header("Gestión", "Instituciones y catálogo de radiofármacos")
    instituciones = dl.load_instituciones_admin()
    if instituciones.empty:
        st.info("No hay instituciones disponibles o no se pudo acceder a Supabase.")
    else:
        db_ready = "rechazada_at" in instituciones.columns
        rechazada = instituciones.get("rechazada_at", pd.Series(pd.NaT, index=instituciones.index)).notna()
        aprobada = instituciones.get("aprobada", pd.Series(False, index=instituciones.index)).fillna(False)
        pendientes = instituciones[(~aprobada) & (~rechazada)]
        ui.sec(f"Propuestas pendientes ({len(pendientes)})")
        if not db_ready:
            st.info("El rechazo quedará habilitado cuando se aplique la migración T8 en Supabase.")
        approved_names = {_norm(v) for v in instituciones.loc[aprobada, "nombre"]}
        if pendientes.empty:
            st.success("No hay instituciones pendientes.")
        for _, row in pendientes.iterrows():
            with st.expander(str(row.get("nombre", "Sin nombre")), expanded=True):
                st.write(f"{row.get('tipo', '—')} · {row.get('region', 'Región no indicada')}")
                if _norm(row.get("nombre")) in approved_names:
                    st.warning("Ya existe una institución aprobada con el mismo nombre normalizado.")
                lat_default, lon_default = _coords(row)
                c1, c2 = st.columns(2)
                with c1:
                    lat = st.number_input("Latitud", value=lat_default, format="%.6f", key=f"lat-{row['institucion_id']}")
                with c2:
                    lon = st.number_input("Longitud", value=lon_default, format="%.6f", key=f"lon-{row['institucion_id']}")
                approve, reject = st.columns(2)
                with approve:
                    if st.button("Aprobar", type="primary", width="stretch", key=f"approve-{row['institucion_id']}"):
                        try:
                            dl.aprobar_institucion(int(row["institucion_id"]), lat, lon)
                            st.rerun()
                        except RuntimeError as exc:
                            st.error(str(exc))
                with reject:
                    if st.button("Rechazar", width="stretch", key=f"reject-{row['institucion_id']}", disabled=not db_ready):
                        try:
                            dl.rechazar_institucion(int(row["institucion_id"]))
                            st.rerun()
                        except RuntimeError as exc:
                            st.error(str(exc))
        with st.expander("Propuestas rechazadas"):
            rejected = instituciones[rechazada]
            st.dataframe(rejected[[c for c in ("nombre", "region", "rechazada_at") if c in rejected]], hide_index=True, width="stretch")

    ui.sec("Catálogo de radiofármacos")
    isotopes = dl.load_isotopes_all()
    if not isotopes.empty:
        st.dataframe(isotopes[[c for c in ("symbol", "nombre_completo", "vida_media_h", "color_hex", "activo") if c in isotopes]], hide_index=True, width="stretch")
    with st.expander("Agregar producto"):
        symbol = st.text_input("Símbolo *", key="rf_iso_symbol")
        name = st.text_input("Nombre completo", key="rf_iso_name")
        half_life = st.number_input("Vida media (h)", min_value=0.0, step=.1, key="rf_iso_half")
        color = st.color_picker("Color", BLUE, key="rf_iso_color")
        if st.button("Agregar al catálogo", type="primary", width="stretch"):
            if not symbol.strip():
                st.error("El símbolo es requerido.")
            else:
                try:
                    dl.insert_isotope({
                        "symbol": symbol.strip(), "nombre_completo": name.strip() or None,
                        "vida_media_h": float(half_life) or None, "color_hex": color, "activo": True,
                    })
                    st.success("Producto agregado.")
                    st.rerun()
                except RuntimeError as exc:
                    st.error(str(exc))
