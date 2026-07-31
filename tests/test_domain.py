import datetime as dt

import pandas as pd
import pytest

import domain


UTC = dt.timezone.utc


def test_actividad_decaida_vidas_medias_y_datos_faltantes():
    ref = dt.datetime(2026, 1, 1, tzinfo=UTC)
    assert domain.actividad_decaida(100, ref, ref + dt.timedelta(hours=1.83), 1.83) == pytest.approx(50)
    assert domain.actividad_decaida(100, ref, ref + dt.timedelta(hours=3.66), 1.83) == pytest.approx(25)
    assert domain.actividad_decaida(100, ref, ref - dt.timedelta(hours=1), 1.83) > 100
    assert domain.actividad_decaida(100, ref, ref, None) is None
    assert domain.actividad_decaida(None, ref, ref, 1.83) is None


def test_horas_transito_valida_inconsistencias():
    salida = dt.datetime(2026, 1, 1, 10, tzinfo=UTC)
    assert domain.horas_transito(salida, salida + dt.timedelta(hours=2.5)) == 2.5
    assert domain.horas_transito(None, salida) is None
    assert domain.horas_transito(salida, salida - dt.timedelta(minutes=1)) is None


def test_cobertura_siempre_tiene_las_16_regiones():
    empty = domain.cobertura_regional(pd.DataFrame(), pd.DataFrame())
    assert len(empty) == 16
    assert empty["n_envios"].sum() == 0
    assert set(empty["codregion"]) == set(range(1, 17))

    instituciones = pd.DataFrame([
        {"institucion_id": 1, "region": "Metropolitana"},
        {"institucion_id": 2, "region": "Valparaíso"},
    ])
    envios = pd.DataFrame([
        {"destino_id": 1, "actividad_mbq": 100},
        {"destino_id": 1, "actividad_mbq": 50},
    ])
    result = domain.cobertura_regional(envios, instituciones)
    assert result.loc[result["codregion"] == 13, "n_envios"].item() == 2
    assert result.loc[result["codregion"] == 5, "n_envios"].item() == 0

    con_region = envios.assign(region="Metropolitana")
    result_premerged = domain.cobertura_regional(con_region, instituciones)
    assert result_premerged.loc[result_premerged["codregion"] == 13, "n_envios"].item() == 2


def test_regiones_codigos_y_normalizacion():
    assert set(domain.REGION_CODIGO.values()) == set(range(1, 17))
    assert domain.region_a_codigo("Región de Valparaíso") == 5
    assert domain.region_a_codigo("valparaiso") == 5
    assert domain.region_a_codigo("Valparaíso") == 5
    assert domain.region_a_codigo("basura") is None


def test_resumen_periodo_sin_anterior_no_divide_por_cero():
    df = pd.DataFrame([{
        "llegada_dt": "2026-01-15T00:00:00Z",
        "actividad_mbq": 1000,
        "transito_h": 2,
        "region": "Metropolitana",
    }])
    result = domain.resumen_periodo(df, "2026-01-01", "2026-01-31")
    assert result["entregas"] == 1
    assert result["deltas"]["entregas"] is None


@pytest.mark.parametrize("value", ["RF-1A2B3C4D", "rf1a2b3c4d", " 1a2b3c4d "])
def test_normalizar_codigo_rf(value):
    assert domain.normalizar_codigo_rf(value) == "1a2b3c4d"


def test_normalizar_codigo_rf_rechaza_basura():
    assert domain.normalizar_codigo_rf("zzz") is None
    assert domain.normalizar_codigo_rf("1234") is None


def test_rutas_lonlat_una_polilinea_y_limite():
    instituciones = pd.DataFrame([
        {"institucion_id": 1, "lat": -33.4, "lon": -70.5},
        {"institucion_id": 2, "lat": -33.0, "lon": -71.0},
    ])
    envios = pd.DataFrame([
        {"origen_id": 1, "destino_id": 2, "llegada_dt": "2026-01-01"},
        {"origen_id": 1, "destino_id": 2, "llegada_dt": "2025-01-01"},
    ])
    lon, lat = domain.rutas_lonlat(envios, instituciones, n=1)
    assert len(lon) == len(lat) == 3
    assert lon[2] is lat[2] is None
