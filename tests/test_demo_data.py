import pandas as pd

import demo_data
import domain


def test_dashboard_sintetico_es_completo_y_no_identificante():
    now = pd.Timestamp("2026-07-31T12:00:00Z")
    envios, instituciones, isotopos = demo_data.dashboard_sintetico(now)

    assert len(envios) == 128
    assert instituciones.loc[~instituciones["es_origen"], "region"].nunique() == 16
    assert set(isotopos["symbol"]) == set(domain.PRODUCTOS_CCHEN)
    assert set(envios["isotopo_id"]) == set(isotopos["isotope_id"])
    assert {"conductor", "lote", "observaciones", "nombre_receptor"}.isdisjoint(envios.columns)
    assert envios["llegada_dt"].max() < now
    assert envios["llegada_dt"].dt.tz is not None


def test_dashboard_sintetico_alimenta_metricas_y_cobertura():
    envios, instituciones, isotopos = demo_data.dashboard_sintetico("2026-07-31T12:00:00Z")
    preparados = domain.agregar_metricas_envio(envios, isotopos)
    cobertura = domain.cobertura_regional(preparados, instituciones)

    assert preparados["transito_h"].notna().all()
    assert preparados["actividad_llegada_mbq"].notna().all()
    assert (cobertura["n_envios"] > 0).sum() == 16
