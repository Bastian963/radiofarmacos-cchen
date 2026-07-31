from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

from ui.export import make_xlsx


def test_excel_acepta_fechas_con_zona_horaria_sin_mutar_entrada():
    original = pd.DataFrame({
        "llegada_dt": [pd.Timestamp("2026-07-31T15:00:00Z")],
        "producto": ["Tc-99m"],
    })

    payload = make_xlsx(original, "Envíos")
    workbook = load_workbook(BytesIO(payload), data_only=True)
    exported = workbook["Envíos"]["A2"].value

    assert exported.tzinfo is None
    assert exported.hour == 11
    assert original["llegada_dt"].dt.tz is not None
