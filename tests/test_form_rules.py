from views.form_rules import (
    OPCION_NUEVA_INST,
    OPCION_OTRO_ISO,
    PLACEHOLDER_INST,
    PLACEHOLDER_ISO,
    validar_entrega,
)


def test_validar_entrega_mensajes_en_orden():
    assert validar_entrega(PLACEHOLDER_INST, None, "", PLACEHOLDER_ISO, "") == [
        "Selecciona la institución destino.",
        "El número de lote es requerido.",
        "Selecciona el radiofármaco.",
    ]
    assert validar_entrega(OPCION_NUEVA_INST, None, "L-1", "Tc-99m", "") == [
        "Agrega la institución antes de continuar."
    ]
    assert validar_entrega("Hospital", None, "L-1", OPCION_OTRO_ISO, "") == [
        "Especifica cuál radiofármaco."
    ]


def test_validar_entrega_camino_feliz():
    assert validar_entrega("Hospital", None, "L-1", "Tc-99m", "") == []
