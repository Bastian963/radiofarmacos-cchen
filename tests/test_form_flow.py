from streamlit.testing.v1 import AppTest


SCRIPT = '''
import pandas as pd
import data_loader as dl
from views import form_conductor

dl.load_instituciones_aprobadas=lambda: pd.DataFrame([{
    "institucion_id": 1, "nombre": "Hospital Prueba", "region": "Metropolitana",
    "tipo": "hospital", "lat": -33.4, "lon": -70.6, "es_origen": True,
}])
dl.load_isotopes=lambda: pd.DataFrame([{
    "isotope_id": 10, "symbol": "Tc-99m", "nombre_completo": "Tecnecio-99m",
    "vida_media_h": 6.02, "color_hex": "#0F69B4",
}])
dl.rediseno_db_habilitado=lambda: True
dl.existe_envio_reciente=lambda lote,destino: False
dl.insert_envio=lambda payload: {"uuid":"1a2b3c4d-0000-0000-0000-000000000000"}
form_conductor.render()
'''


def test_formulario_completo_en_dos_pasos_conserva_datos():
    app = AppTest.from_string(SCRIPT, default_timeout=20).run()
    app.selectbox[0].select(app.selectbox[0].options[1])
    app.get("button_group")[0].set_value(["Tc-99m"])
    next(button for button in app.button if button.label == "Continuar a recepción").click()
    app.run()
    for field in app.text_input:
        if field.key == "rf_form_receptor":
            field.set_value("María Soto")
        if field.key == "rf_form_cargo_receptor":
            field.set_value("Tecnóloga médica")
    next(button for button in app.button if button.label == "Registrar entrega").click()
    app.run()
    assert not app.exception
    assert not app.error
    assert [title.value for title in app.title] == ["Entrega registrada"]
    assert any("RF-1A2B3C4D" in block.value for block in app.markdown)
