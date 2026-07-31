"""Mapas Plotly 6 para instituciones, rutas y cobertura regional."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from domain import rutas_lonlat
from ui.tokens import TIPO_COLOR


_GEOJSON_PATH = Path(__file__).resolve().parent.parent / "assets" / "geo" / "chile_regiones.geojson"


@st.cache_resource(show_spinner=False)
def _chile_geojson() -> dict:
    return json.loads(_GEOJSON_PATH.read_text("utf-8"))


def mapa_instituciones(
    envios: pd.DataFrame,
    instituciones: pd.DataFrame,
    *,
    mostrar_rutas: bool = True,
    height: int = 520,
):
    if instituciones.empty or not {"lat", "lon"} <= set(instituciones.columns):
        st.info("No hay instituciones con coordenadas para mostrar en el mapa.")
        return None
    points = instituciones.dropna(subset=["lat", "lon"]).copy()
    if points.empty:
        st.info("Las instituciones aún no tienen coordenadas. Complétalas en Gestión.")
        return None
    counts = envios.get("destino_id", pd.Series(dtype="int64")).value_counts()
    points["n_envios"] = points["institucion_id"].map(counts).fillna(0).astype(int)
    points["size_col"] = points["n_envios"].clip(lower=1)
    points["tipo"] = points.get("tipo", "otro").fillna("otro")
    px_fig = px.scatter_map(
        points,
        lat="lat",
        lon="lon",
        color="tipo",
        color_discrete_map=TIPO_COLOR,
        size="size_col",
        size_max=40,
        hover_name="nombre",
        hover_data={"region": True, "n_envios": True, "lat": False, "lon": False, "size_col": False},
        map_style="carto-positron",
        zoom=3.8,
        center={"lat": -33.45, "lon": -70.65},
        height=height,
    )
    fig = go.Figure()
    if mostrar_rutas:
        lon, lat = rutas_lonlat(envios, instituciones)
        if lon:
            fig.add_trace(go.Scattermap(
                lon=lon,
                lat=lat,
                mode="lines",
                line={"width": 1.5, "color": "rgba(15,105,180,0.28)"},
                hoverinfo="skip",
                showlegend=False,
            ))
    fig.add_traces(px_fig.data)
    fig.update_layout(map=px_fig.layout.map, height=height, margin=dict(t=0, b=0, l=0, r=0))
    st.plotly_chart(fig)
    return fig


def mapa_cobertura(cobertura_df: pd.DataFrame, *, height: int = 500):
    fig = px.choropleth_map(
        cobertura_df,
        geojson=_chile_geojson(),
        featureidkey="properties.codregion",
        locations="codregion",
        color="n_envios",
        hover_name="region",
        hover_data={"actividad_mbq": ":.1f", "codregion": False},
        map_style="carto-positron",
        zoom=3.5,
        center={"lat": -35.5, "lon": -71.5},
        height=height,
        opacity=.72,
    )
    fig.update_layout(margin=dict(t=0, b=0, l=0, r=0))
    st.plotly_chart(fig)
    return fig


def _puntos(coordinates):
    if not isinstance(coordinates, list):
        return
    if len(coordinates) >= 2 and all(isinstance(v, (int, float)) for v in coordinates[:2]):
        yield float(coordinates[0]), float(coordinates[1])
    else:
        for item in coordinates:
            yield from _puntos(item)


def centroide_region(codregion: int) -> tuple[float, float] | None:
    for feature in _chile_geojson().get("features", []):
        if int(feature.get("properties", {}).get("codregion", -1)) != int(codregion):
            continue
        points = list(_puntos(feature.get("geometry", {}).get("coordinates", [])))
        if not points:
            return None
        lon = [p[0] for p in points]
        lat = [p[1] for p in points]
        return ((min(lat) + max(lat)) / 2, (min(lon) + max(lon)) / 2)
    return None
