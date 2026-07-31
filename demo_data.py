"""Datos públicos sintéticos para demostrar el dashboard sin tocar Supabase."""

from __future__ import annotations

import pandas as pd


_DESTINOS = (
    (9101, "Centro demo Arica", "hospital", "Arica y Parinacota", "Arica", -18.4783, -70.3126),
    (9102, "Centro demo Iquique", "clinica", "Tarapacá", "Iquique", -20.2307, -70.1357),
    (9103, "Centro demo Antofagasta", "laboratorio", "Antofagasta", "Antofagasta", -23.6509, -70.3975),
    (9104, "Centro demo Copiapó", "hospital", "Atacama", "Copiapó", -27.3668, -70.3323),
    (9105, "Centro demo La Serena", "clinica", "Coquimbo", "La Serena", -29.9027, -71.2520),
    (9106, "Centro demo Valparaíso", "hospital", "Valparaíso", "Valparaíso", -33.0472, -71.6127),
    (9107, "Centro demo Santiago", "laboratorio", "Metropolitana", "Santiago", -33.4489, -70.6693),
    (9108, "Centro demo Rancagua", "hospital", "O'Higgins", "Rancagua", -34.1701, -70.7406),
    (9109, "Centro demo Talca", "clinica", "Maule", "Talca", -35.4264, -71.6554),
    (9110, "Centro demo Chillán", "hospital", "Ñuble", "Chillán", -36.6066, -72.1034),
    (9111, "Centro demo Concepción", "laboratorio", "Biobío", "Concepción", -36.8201, -73.0444),
    (9112, "Centro demo Temuco", "hospital", "Araucanía", "Temuco", -38.7359, -72.5904),
    (9113, "Centro demo Valdivia", "clinica", "Los Ríos", "Valdivia", -39.8196, -73.2452),
    (9114, "Centro demo Puerto Montt", "hospital", "Los Lagos", "Puerto Montt", -41.4689, -72.9411),
    (9115, "Centro demo Coyhaique", "laboratorio", "Aysén", "Coyhaique", -45.5712, -72.0683),
    (9116, "Centro demo Punta Arenas", "hospital", "Magallanes", "Punta Arenas", -53.1638, -70.9171),
)

_PRODUCTOS = (
    (9201, "Tc-99m", "Tecnecio-99m", 6.01, "#0F69B4", 18_500.0),
    (9202, "I-131", "Yodo-131", 192.5, "#0F766E", 3_700.0),
    (9203, "F-18", "Flúor-18", 1.83, "#C88A04", 7_400.0),
)


def _utc(value=None) -> pd.Timestamp:
    timestamp = pd.Timestamp.now(tz="UTC") if value is None else pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return timestamp.floor("h")


def instituciones_sinteticas() -> pd.DataFrame:
    columns = ["institucion_id", "nombre", "tipo", "region", "ciudad", "lat", "lon"]
    destinos = pd.DataFrame(_DESTINOS, columns=columns)
    destinos["nombre_corto"] = destinos["nombre"]
    destinos["es_origen"] = False
    origen = pd.DataFrame([{
        "institucion_id": 9100,
        "nombre": "Origen sintético CCHEN",
        "nombre_corto": "CCHEN demo",
        "tipo": "CCHEN",
        "region": "Metropolitana",
        "ciudad": "Santiago",
        "lat": -33.4500,
        "lon": -70.6500,
        "es_origen": True,
    }])
    return pd.concat([origen, destinos], ignore_index=True)


def isotopos_sinteticos() -> pd.DataFrame:
    columns = ["isotope_id", "symbol", "nombre_completo", "vida_media_h", "color_hex", "actividad_base"]
    isotopos = pd.DataFrame(_PRODUCTOS, columns=columns)
    isotopos["unidad_actividad"] = "MBq"
    isotopos["activo"] = True
    return isotopos


def envios_sinteticos(now=None, cantidad: int = 128) -> pd.DataFrame:
    """Crea una serie reproducible de entregas, sin personas, lotes ni observaciones."""
    anchor = _utc(now)
    rows = []
    for index in range(cantidad):
        destino = _DESTINOS[index % len(_DESTINOS)]
        producto = _PRODUCTOS[(index * 7 + index // len(_DESTINOS)) % len(_PRODUCTOS)]
        llegada = anchor - pd.Timedelta(days=index * 3 + 1, hours=(index * 5) % 18)
        distancia_h = abs(destino[5] + 33.45) * 0.22
        transito_h = round(1.4 + distancia_h + (index % 5) * 0.35, 2)
        salida = llegada - pd.Timedelta(hours=transito_h)
        actividad = producto[5] * (0.82 + (index % 9) * 0.035)
        rows.append({
            "envio_id": 930_000 + index,
            "origen_id": 9100,
            "destino_id": destino[0],
            "isotopo_id": producto[0],
            "isotopo_texto": None,
            "actividad_mbq": round(actividad, 1),
            "actividad_ref_dt": salida,
            "salida_dt": salida,
            "llegada_dt": llegada,
            "created_at": salida,
            "estado": "entregado",
        })
    return pd.DataFrame(rows)


def dashboard_sintetico(now=None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Retorna envíos, instituciones e isótopos compatibles con el panel público."""
    return envios_sinteticos(now), instituciones_sinteticas(), isotopos_sinteticos()
