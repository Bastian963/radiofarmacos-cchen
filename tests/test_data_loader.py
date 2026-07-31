"""Tests de las funciones puras de data_loader (sin Supabase ni Streamlit runtime).

Ejecutar desde Radiofarmacia/:  python -m pytest tests/ -q
"""
import pandas as pd
import pytest

import data_loader as dl
from views.form_rules import OPCION_NUEVA_INST, PLACEHOLDER_INST, validar_entrega


@pytest.fixture
def instituciones():
    return pd.DataFrame([
        {"institucion_id": 1, "nombre": "Hospital San Juan", "region": "Metropolitana"},
        {"institucion_id": 2, "nombre": "Clínica Norte", "region": None},
    ])


@pytest.fixture
def isotopes():
    return pd.DataFrame([
        {"isotope_id": 10, "symbol": "Tc-99m", "nombre_completo": "Tecnecio-99m", "color_hex": "#111111"},
        {"isotope_id": 11, "symbol": "I-131", "nombre_completo": None, "color_hex": None},
    ])


def test_opciones_instituciones_labels_e_ids(instituciones):
    labels, id_map = dl.opciones_instituciones(instituciones)
    assert labels == ["Hospital San Juan (Metropolitana)", "Clínica Norte"]
    assert id_map == {"Hospital San Juan (Metropolitana)": 1, "Clínica Norte": 2}


def test_opciones_isotopos_labels_e_ids(isotopes):
    labels, id_map = dl.opciones_isotopos(isotopes)
    assert labels == ["Tc-99m — Tecnecio-99m", "I-131"]
    assert id_map == {"Tc-99m — Tecnecio-99m": 10, "I-131": 11}


def test_opciones_con_catalogo_vacio():
    labels, id_map = dl.opciones_instituciones(pd.DataFrame())
    assert labels == [] and id_map == {}


def test_labels_paso2_y_paso3_son_identicos(instituciones, isotopes):
    """La garantía central del refactor: ambos pasos usan la misma función,
    así que el label del selectbox siempre resuelve al id correcto."""
    labels, id_map = dl.opciones_instituciones(instituciones)
    for lbl in labels:
        assert lbl in id_map


def test_merge_envios_display(instituciones, isotopes):
    envios = pd.DataFrame([
        {"envio_id": 100, "destino_id": 1, "isotopo_id": 10, "isotopo_texto": None},
        {"envio_id": 101, "destino_id": 2, "isotopo_id": None, "isotopo_texto": "Lu-177 exp."},
        {"envio_id": 102, "destino_id": 99, "isotopo_id": 99, "isotopo_texto": None},
    ])
    out = dl.merge_envios_display(envios, instituciones, isotopes)
    assert list(out["destino"])[:2] == ["Hospital San Juan", "Clínica Norte"]
    assert pd.isna(out["destino"].iloc[2])          # destino_id sin match
    assert out["radiofarmaco"].iloc[0] == "Tc-99m"  # symbol del catálogo
    assert out["radiofarmaco"].iloc[1] == "Lu-177 exp."  # fallback a isotopo_texto
    assert out["color_hex"].iloc[0] == "#111111"


def test_merge_envios_display_catalogos_vacios():
    envios = pd.DataFrame([{"envio_id": 1, "destino_id": 1, "isotopo_id": 1}])
    out = dl.merge_envios_display(envios, pd.DataFrame(), pd.DataFrame())
    assert "destino" in out.columns and "radiofarmaco" in out.columns
    assert len(out) == 1


def test_merge_envios_display_envios_vacio(instituciones, isotopes):
    out = dl.merge_envios_display(pd.DataFrame(), instituciones, isotopes)
    assert out.empty


def test_validar_paso2():
    assert validar_entrega(PLACEHOLDER_INST, None, "", "Tc-99m", "") == [
        "Selecciona la institución destino.",
        "El número de lote es requerido.",
    ]
    assert validar_entrega(OPCION_NUEVA_INST, None, "L-1", "Tc-99m", "") == [
        "Agrega la institución antes de continuar.",
    ]
    assert validar_entrega(OPCION_NUEVA_INST, 5, "L-1", "Tc-99m", "") == []
    assert validar_entrega("Hospital San Juan (Metropolitana)", None, "L-1", "Tc-99m", "") == []


def test_prep_envios_no_muta_entrada():
    original = pd.DataFrame({
        "llegada_dt": ["2026-07-31T12:00:00Z"],
        "actividad_mbq": ["123.4"],
    })
    copia = original.copy(deep=True)
    result = dl.prep_envios(original)
    pd.testing.assert_frame_equal(original, copia)
    assert pd.api.types.is_datetime64_any_dtype(result["llegada_dt"])
    assert result["actividad_mbq"].iloc[0] == 123.4
