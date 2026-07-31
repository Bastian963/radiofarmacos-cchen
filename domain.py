"""Reglas puras del dominio de distribución de radiofármacos."""

from __future__ import annotations

import math
import re
import unicodedata

import pandas as pd


REGIONES_CHILE: tuple[tuple[str, int], ...] = (
    ("Arica y Parinacota", 15), ("Tarapacá", 1), ("Antofagasta", 2),
    ("Atacama", 3), ("Coquimbo", 4), ("Valparaíso", 5),
    ("Metropolitana", 13), ("O'Higgins", 6), ("Maule", 7),
    ("Ñuble", 16), ("Biobío", 8), ("Araucanía", 9),
    ("Los Ríos", 14), ("Los Lagos", 10), ("Aysén", 11), ("Magallanes", 12),
)
REGION_CODIGO = {nombre: codigo for nombre, codigo in REGIONES_CHILE}
NOMBRES_REGIONES = tuple(nombre for nombre, _ in REGIONES_CHILE)
PRODUCTOS_CCHEN = ("Tc-99m", "I-131", "F-18")


def _normalizar_texto(value) -> str:
    texto = unicodedata.normalize("NFKD", str(value or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower().strip()
    texto = re.sub(r"^region\s+(de(?:l| la| los| las)?\s+)?", "", texto)
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


_REGION_NORMALIZADA = {_normalizar_texto(n): c for n, c in REGIONES_CHILE}


def region_a_codigo(nombre) -> int | None:
    return _REGION_NORMALIZADA.get(_normalizar_texto(nombre))


def _fecha(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    try:
        return pd.to_datetime(value, utc=True)
    except (TypeError, ValueError):
        return None


def actividad_decaida(actividad_mbq, ref_dt, target_dt, vida_media_h) -> float | None:
    try:
        actividad = float(actividad_mbq)
        vida = float(vida_media_h)
    except (TypeError, ValueError):
        return None
    ref, target = _fecha(ref_dt), _fecha(target_dt)
    if ref is None or target is None or vida <= 0 or math.isnan(actividad):
        return None
    delta_h = (target - ref).total_seconds() / 3600
    return actividad * (2 ** (-delta_h / vida))


def horas_transito(salida_dt, llegada_dt) -> float | None:
    salida, llegada = _fecha(salida_dt), _fecha(llegada_dt)
    if salida is None or llegada is None:
        return None
    horas = (llegada - salida).total_seconds() / 3600
    return horas if horas >= 0 else None


def agregar_metricas_envio(envios: pd.DataFrame, isotopes: pd.DataFrame) -> pd.DataFrame:
    df = envios.copy()
    if df.empty:
        for col in ("vida_media_h", "transito_h", "actividad_llegada_mbq", "vidas_media", "pct_restante"):
            if col not in df:
                df[col] = pd.Series(dtype="float64")
        return df
    if "vida_media_h" not in df and not isotopes.empty and {"isotope_id", "vida_media_h"} <= set(isotopes.columns):
        df = df.merge(
            isotopes[["isotope_id", "vida_media_h"]],
            left_on="isotopo_id",
            right_on="isotope_id",
            how="left",
        )
    if "vida_media_h" not in df:
        df["vida_media_h"] = pd.NA
    def values(column: str):
        return df[column] if column in df else pd.Series(pd.NA, index=df.index)

    df["transito_h"] = [horas_transito(s, l) for s, l in zip(values("salida_dt"), values("llegada_dt"))]
    df["actividad_llegada_mbq"] = [
        actividad_decaida(a, r, l, v)
        for a, r, l, v in zip(
            values("actividad_mbq"), values("actividad_ref_dt"),
            values("llegada_dt"), values("vida_media_h")
        )
    ]
    df["vidas_media"] = df["transito_h"] / pd.to_numeric(df["vida_media_h"], errors="coerce")
    actividad = pd.to_numeric(values("actividad_mbq"), errors="coerce")
    llegada = pd.to_numeric(df["actividad_llegada_mbq"], errors="coerce")
    df["pct_restante"] = (llegada / actividad.where(actividad > 0) * 100).clip(lower=0)
    return df


def cobertura_regional(envios: pd.DataFrame, instituciones: pd.DataFrame) -> pd.DataFrame:
    base = pd.DataFrame(REGIONES_CHILE, columns=["region", "codregion"])
    base["n_envios"] = 0
    base["actividad_mbq"] = 0.0
    if envios.empty or instituciones.empty or not {"destino_id"} <= set(envios.columns):
        return base
    if "region" in envios:
        data = envios.copy()
    else:
        cols = ["institucion_id", "region"]
        data = envios.merge(instituciones[cols], left_on="destino_id", right_on="institucion_id", how="left")
    data["codregion"] = data["region"].map(region_a_codigo)
    data["actividad_mbq"] = pd.to_numeric(data.get("actividad_mbq"), errors="coerce").fillna(0)
    grouped = data.dropna(subset=["codregion"]).groupby("codregion", as_index=False).agg(
        n_envios=("destino_id", "size"), actividad_mbq=("actividad_mbq", "sum")
    )
    grouped["codregion"] = grouped["codregion"].astype(int)
    result = base.drop(columns=["n_envios", "actividad_mbq"]).merge(grouped, on="codregion", how="left")
    result["n_envios"] = result["n_envios"].fillna(0).astype(int)
    result["actividad_mbq"] = result["actividad_mbq"].fillna(0.0)
    return result


def _metricas_periodo(df: pd.DataFrame) -> dict:
    actividad = pd.to_numeric(df.get("actividad_mbq", pd.Series(dtype=float)), errors="coerce").sum()
    transito = pd.to_numeric(df.get("transito_h", pd.Series(dtype=float)), errors="coerce").median()
    regiones = df.get("region", pd.Series(dtype=object)).dropna().map(region_a_codigo).dropna().nunique()
    return {
        "entregas": int(len(df)),
        "actividad_gbq": float(actividad / 1000),
        "transito_mediano_h": None if pd.isna(transito) else float(transito),
        "cobertura": int(regiones),
    }


def resumen_periodo(envios: pd.DataFrame, desde, hasta) -> dict:
    desde_ts, hasta_ts = _fecha(desde), _fecha(hasta)
    if desde_ts is None or hasta_ts is None or hasta_ts < desde_ts:
        return {**_metricas_periodo(envios.iloc[0:0]), "deltas": {}}
    raw_fechas = envios["llegada_dt"] if "llegada_dt" in envios else pd.Series(pd.NaT, index=envios.index)
    fechas = pd.to_datetime(raw_fechas, utc=True, errors="coerce")
    actual = envios[(fechas >= desde_ts) & (fechas <= hasta_ts)]
    duracion = hasta_ts - desde_ts
    anterior_hasta = desde_ts
    anterior_desde = anterior_hasta - duracion
    anterior = envios[(fechas >= anterior_desde) & (fechas < anterior_hasta)]
    now, prev = _metricas_periodo(actual), _metricas_periodo(anterior)
    deltas = {}
    for key, value in now.items():
        old = prev[key]
        deltas[key] = None if old in (None, 0) or value is None else (value - old) / old * 100
    return {**now, "deltas": deltas}


def rutas_lonlat(envios: pd.DataFrame, instituciones: pd.DataFrame, n: int = 30) -> tuple[list, list]:
    if envios.empty or instituciones.empty:
        return [], []
    coords = instituciones.set_index("institucion_id")[["lat", "lon"]]
    lon, lat = [], []
    data = envios.sort_values("llegada_dt", ascending=False).head(n) if "llegada_dt" in envios else envios.head(n)
    for _, row in data.iterrows():
        origen, destino = row.get("origen_id"), row.get("destino_id")
        if origen not in coords.index or destino not in coords.index:
            continue
        o, d = coords.loc[origen], coords.loc[destino]
        if pd.isna(o).any() or pd.isna(d).any():
            continue
        lon.extend([float(o["lon"]), float(d["lon"]), None])
        lat.extend([float(o["lat"]), float(d["lat"]), None])
    return lon, lat


def normalizar_codigo_rf(texto) -> str | None:
    value = re.sub(r"^rf-?", "", str(texto or "").strip(), flags=re.IGNORECASE)
    value = re.sub(r"[^0-9a-f]", "", value.lower())
    return value if len(value) == 8 else None
