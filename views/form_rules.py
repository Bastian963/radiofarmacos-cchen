"""Validación y payload del formulario, sin Streamlit ni red."""

from __future__ import annotations


PLACEHOLDER_INST = "— Selecciona hospital / clínica —"
OPCION_NUEVA_INST = "＋ Agregar nueva institución"
PLACEHOLDER_ISO = "— Selecciona radiofármaco —"
OPCION_OTRO_ISO = "Otro"


def validar_entrega(
    destino_sel: str,
    nueva_inst_id: int | None,
    lote: str,
    producto_sel: str | None,
    otro_texto: str | None,
) -> list[str]:
    errores: list[str] = []
    if destino_sel == PLACEHOLDER_INST:
        errores.append("Selecciona la institución destino.")
    if destino_sel == OPCION_NUEVA_INST and not nueva_inst_id:
        errores.append("Agrega la institución antes de continuar.")
    if not str(lote or "").strip():
        errores.append("El número de lote es requerido.")
    if not producto_sel or producto_sel == PLACEHOLDER_ISO:
        errores.append("Selecciona el radiofármaco.")
    if producto_sel == OPCION_OTRO_ISO and not str(otro_texto or "").strip():
        errores.append("Especifica cuál radiofármaco.")
    return errores


def build_envio_payload(**values) -> dict:
    """Construye solo las columnas admitidas por rf_envios."""
    campos = (
        "nombre_conductor", "institucion_conductor", "origen_id", "destino_id",
        "isotopo_id", "isotopo_texto", "lote_numero", "actividad_mbq",
        "actividad_ref_dt", "salida_dt", "llegada_dt", "condicion_embalaje",
        "temperatura_c", "observaciones", "estado", "nombre_receptor", "cargo_receptor",
    )
    return {campo: values[campo] for campo in campos if campo in values and values[campo] is not None}
