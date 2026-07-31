import pandas as pd

import demo_data
import domain
from views import admin_panel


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


def test_admin_usa_fallback_sintetico_si_no_hay_envios(monkeypatch):
    monkeypatch.setattr(admin_panel.dl, "load_envios", lambda: pd.DataFrame())

    envios, instituciones, isotopos, demo_mode = admin_panel._dashboard_data()

    assert demo_mode is True
    assert len(envios) == 128
    assert len(instituciones) == 17
    assert set(isotopos["symbol"]) == set(domain.PRODUCTOS_CCHEN)


def test_admin_demo_explicito_no_consulta_supabase(monkeypatch):
    def unexpected_call():
        raise AssertionError("El modo demostración no debe consultar envíos reales")

    monkeypatch.setattr(admin_panel.dl, "load_envios", unexpected_call)

    envios, instituciones, isotopos, demo_mode = admin_panel._dashboard_data(use_demo=True)

    assert demo_mode is True
    assert len(envios) == 128
    assert len(instituciones) == 17
    assert len(isotopos) == 3
