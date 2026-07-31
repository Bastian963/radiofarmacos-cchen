"""Formulario móvil de registro de entregas para conductores."""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import data_loader as dl
import domain
from ui import components as ui
from views.form_rules import (
    OPCION_NUEVA_INST,
    OPCION_OTRO_ISO,
    PLACEHOLDER_INST,
    build_envio_payload,
    validar_entrega,
)


TZ = ZoneInfo("America/Santiago")
CONSULTA_PAGE = None


def _now_cl() -> dt.datetime:
    return dt.datetime.now(tz=TZ)


def _reset_form(*, siguiente_parada: bool = False) -> None:
    values = {}
    if siguiente_parada:
        values = {
            "rf_form_producto": st.session_state.get("rf_saved_producto"),
            "rf_form_lote": st.session_state.get("rf_saved_lote"),
        }
    for key in list(st.session_state):
        if key.startswith("rf_form_") or key.startswith("rf_ni_") or key.startswith("rf_saved_"):
            del st.session_state[key]
    for key, value in values.items():
        st.session_state[key] = value
    st.session_state["rf_step"] = 1
    st.session_state.pop("rf_submitted_envio", None)
    st.session_state.pop("rf_duplicado_detectado", None)
    st.session_state.pop("rf_confirmar_duplicado", None)


def _identity_chip() -> None:
    nombre = st.session_state.get("rf_conductor_nombre", "")
    institucion = st.session_state.get("rf_conductor_inst", "")
    texto = nombre or "Conductor sin identificar"
    if institucion:
        texto += f" · {institucion}"
    with st.container(border=True):
        st.caption(f"Registra: {texto}")
        with st.popover("Editar identidad", icon=":material/edit:"):
            nuevo_nombre = st.text_input("Nombre (opcional)", value=nombre, key="rf_identidad_nombre")
            nueva_inst = st.text_input("Institución del conductor (opcional)", value=institucion, key="rf_identidad_inst")
            if st.button("Guardar identidad", key="rf_identidad_guardar", width="stretch"):
                st.session_state["rf_conductor_nombre"] = nuevo_nombre.strip()
                st.session_state["rf_conductor_inst"] = nueva_inst.strip()
                st.rerun()


def _producto_db(producto: str, isotopes: pd.DataFrame) -> tuple[int | None, float | None]:
    """Resuelve símbolo→label→id sin duplicar el contrato de data_loader."""
    if not producto or producto == OPCION_OTRO_ISO or isotopes.empty:
        return None, None
    row = isotopes[isotopes["symbol"].astype(str) == producto]
    if row.empty:
        return None, None
    registro = row.iloc[0]
    label = dl.isotopo_label(registro)
    _, id_map = dl.opciones_isotopos(isotopes)
    vida = pd.to_numeric(pd.Series([registro.get("vida_media_h")]), errors="coerce").iloc[0]
    return id_map.get(label), None if pd.isna(vida) else float(vida)


def _destino_id(instituciones: pd.DataFrame) -> int | None:
    selected = st.session_state.get("rf_saved_destino_sel", "")
    if selected == OPCION_NUEVA_INST:
        return st.session_state.get("rf_saved_nueva_inst_id")
    _, id_map = dl.opciones_instituciones(instituciones)
    return id_map.get(selected)


def _origen_id(instituciones: pd.DataFrame) -> int | None:
    if instituciones.empty or "es_origen" not in instituciones:
        return None
    origen = instituciones[instituciones["es_origen"] == True]
    return None if origen.empty else int(origen.iloc[0]["institucion_id"])


def _arrival_datetime() -> dt.datetime:
    now = _now_cl()
    if not st.session_state.get("rf_form_mod_hora"):
        return now.replace(second=0, microsecond=0)
    date = st.session_state.get("rf_form_ll_date", now.date())
    time = st.session_state.get("rf_form_ll_time", now.time().replace(second=0, microsecond=0, tzinfo=None))
    return dt.datetime.combine(date, time, tzinfo=TZ)


def _guardar_payload(payload: dict) -> None:
    st.session_state["rf_payload_pendiente"] = payload
    try:
        creado = dl.insert_envio(payload)
    except Exception as exc:
        st.session_state["rf_insert_error"] = str(exc)
        st.error(f"No se pudo guardar la entrega: {exc}")
        return
    payload = {**payload, **{k: creado[k] for k in ("uuid", "envio_id") if k in creado}}
    st.session_state.pop("rf_payload_pendiente", None)
    st.session_state.pop("rf_insert_error", None)
    st.session_state["rf_submitted_envio"] = payload
    st.session_state.setdefault("rf_entregas_sesion", []).append({
        "referencia": str(payload.get("uuid", ""))[:8].upper() or str(payload.get("envio_id", "S/N")),
        "lote": payload.get("lote_numero", ""), "destino_id": payload.get("destino_id"),
    })
    st.session_state.pop("rf_step", None)
    st.rerun()


def _confirmation(payload: dict, instituciones: pd.DataFrame, isotopes: pd.DataFrame) -> None:
    ui.page_header("Entrega registrada", "El comprobante quedó guardado correctamente.")
    destino = "—"
    if not instituciones.empty and payload.get("destino_id"):
        row = instituciones[instituciones["institucion_id"] == payload["destino_id"]]
        if not row.empty:
            destino = str(row.iloc[0]["nombre"])
    producto = payload.get("isotopo_texto") or "—"
    if not isotopes.empty and payload.get("isotopo_id"):
        row = isotopes[isotopes["isotope_id"] == payload["isotopo_id"]]
        if not row.empty:
            producto = str(row.iloc[0]["symbol"])
    referencia = str(payload.get("uuid", ""))[:8].upper() or str(payload.get("envio_id", "S/N"))
    filas = [
        ("Destino", destino), ("Radiofármaco", producto),
        ("Lote", payload.get("lote_numero", "")),
    ]
    if payload.get("nombre_receptor"):
        filas.append(("Recibe", payload["nombre_receptor"]))
    ui.recibo(referencia, filas)
    st.info("Para consultar esta entrega necesitarás el código y el número de lote.")
    if CONSULTA_PAGE is not None:
        st.page_link(CONSULTA_PAGE, label="Consultar esta entrega", icon=":material/search:")
    entregas = st.session_state.get("rf_entregas_sesion", [])
    if entregas:
        ui.sec("Entregas de esta sesión")
        st.dataframe(pd.DataFrame(entregas), hide_index=True, width="stretch")
    col_next, col_new = st.columns(2)
    with col_next:
        if st.button("Siguiente parada", type="primary", width="stretch"):
            _reset_form(siguiente_parada=True)
            st.rerun()
    with col_new:
        if st.button("Nueva ruta", width="stretch"):
            _reset_form(siguiente_parada=False)
            st.rerun()


def _new_institution() -> None:
    with st.expander("Agregar una institución", expanded=True):
        nombre = st.text_input("Nombre completo *", key="rf_ni_nombre")
        ciudad = st.text_input("Ciudad", key="rf_ni_ciudad")
        region = st.selectbox("Región", ["— Selecciona —", *domain.NOMBRES_REGIONES], key="rf_ni_region")
        tipo = st.selectbox("Tipo", ["hospital", "clinica", "laboratorio", "otro"], key="rf_ni_tipo")
        if st.button("Agregar institución", key="rf_add_inst", width="stretch"):
            if not nombre.strip():
                st.warning("El nombre es requerido.")
                return
            try:
                nueva = dl.insert_institucion_nueva({
                    "nombre": nombre.strip(), "ciudad": ciudad.strip() or None,
                    "region": None if region == "— Selecciona —" else region, "tipo": tipo,
                })
            except RuntimeError as exc:
                st.error(str(exc))
                return
            st.session_state["rf_form_nueva_inst_id"] = nueva.get("institucion_id")
            st.session_state["rf_form_nueva_inst_nombre"] = nombre.strip()
            st.success("Institución propuesta; quedará disponible tras aprobación.")


def _step_delivery(instituciones: pd.DataFrame, isotopes: pd.DataFrame) -> None:
    ui.stepper(1, 2, "Entrega")
    labels, _ = dl.opciones_instituciones(instituciones)
    destino = st.selectbox(
        "Institución destino *", [PLACEHOLDER_INST, *labels, OPCION_NUEVA_INST],
        key="rf_form_destino_sel",
    )
    if destino == OPCION_NUEVA_INST:
        _new_institution()
        if st.session_state.get("rf_form_nueva_inst_id"):
            st.info(f"Se usará: {st.session_state.get('rf_form_nueva_inst_nombre', '')}")
    producto = st.segmented_control(
        "Radiofármaco *", [*domain.PRODUCTOS_CCHEN, OPCION_OTRO_ISO],
        selection_mode="single", key="rf_form_producto", width="stretch",
        help="Tc-99m: 6,02 h · I-131: 192 h · F-18: 1,83 h",
    )
    if producto == OPCION_OTRO_ISO:
        st.text_input("Especifica cuál radiofármaco *", key="rf_form_isotopo_otro")
    st.session_state.setdefault("rf_form_lote", f"CCH-{_now_cl().year}-")
    st.text_input("Número de lote *", key="rf_form_lote")
    with st.expander("Datos técnicos de la etiqueta"):
        actividad = st.number_input("Actividad (MBq)", min_value=0.0, value=0.0, step=1.0, key="rf_form_actividad")
        if actividad:
            st.caption(f"{actividad / 37:.2f} mCi")
        now = _now_cl()
        c1, c2 = st.columns(2)
        with c1:
            st.date_input("Fecha de referencia", now.date(), key="rf_form_ref_date")
            st.date_input("Fecha de salida", now.date(), key="rf_form_sal_date")
        with c2:
            default_time = now.time().replace(second=0, microsecond=0, tzinfo=None)
            st.time_input("Hora de referencia", default_time, key="rf_form_ref_time")
            st.time_input("Hora de salida", default_time, key="rf_form_sal_time")
        _, vida = _producto_db(str(producto or ""), isotopes)
        estimada = domain.actividad_decaida(actividad or None, now, _now_cl(), vida)
        if estimada is not None:
            st.info(f"≈ {estimada:,.1f} MBq estimados ahora")
    if st.button("Continuar a recepción", type="primary", width="stretch"):
        errores = validar_entrega(
            destino, st.session_state.get("rf_form_nueva_inst_id"),
            st.session_state.get("rf_form_lote", ""), producto,
            st.session_state.get("rf_form_isotopo_otro", ""),
        )
        if errores:
            for error in errores:
                st.error(error)
            return
        now = _now_cl()
        ref_date = st.session_state.get("rf_form_ref_date", now.date())
        ref_time = st.session_state.get("rf_form_ref_time", now.time().replace(tzinfo=None))
        sal_date = st.session_state.get("rf_form_sal_date", now.date())
        sal_time = st.session_state.get("rf_form_sal_time", now.time().replace(tzinfo=None))
        st.session_state["rf_form_ref_dt"] = dt.datetime.combine(ref_date, ref_time, tzinfo=TZ).isoformat()
        st.session_state["rf_form_sal_dt"] = dt.datetime.combine(sal_date, sal_time, tzinfo=TZ).isoformat()
        st.session_state["rf_saved_destino_sel"] = destino
        st.session_state["rf_saved_nueva_inst_id"] = st.session_state.get("rf_form_nueva_inst_id")
        st.session_state["rf_saved_producto"] = producto
        st.session_state["rf_saved_otro"] = st.session_state.get("rf_form_isotopo_otro", "")
        st.session_state["rf_saved_lote"] = st.session_state.get("rf_form_lote", "").strip()
        st.session_state["rf_saved_actividad"] = st.session_state.get("rf_form_actividad") or None
        st.session_state["rf_step"] = 2
        st.rerun()


def _step_reception(instituciones: pd.DataFrame, isotopes: pd.DataFrame, db_ready: bool) -> None:
    ui.stepper(2, 2, "Recepción")
    condicion = st.radio(
        "Estado del embalaje *", ["OK", "Revisar", "Dañado"],
        horizontal=True, key="rf_form_condicion",
    )
    if db_ready:
        st.text_input("Nombre de quien recibe *", key="rf_form_receptor")
        st.text_input("Cargo de quien recibe *", key="rf_form_cargo_receptor")
    else:
        st.info("La identificación del receptor se habilitará al completar la actualización de la base de datos.")
    st.number_input("Temperatura (°C) — opcional", min_value=-30.0, max_value=60.0,
                    step=.5, value=None, key="rf_form_temp")
    st.text_area("Observaciones — opcional", height=80, key="rf_form_obs")
    now = _now_cl()
    st.caption(f"Hora de llegada: {now:%H:%M}")
    if st.checkbox("Modificar hora de llegada", key="rf_form_mod_hora"):
        c1, c2 = st.columns(2)
        with c1:
            st.date_input("Fecha de llegada", now.date(), key="rf_form_ll_date")
        with c2:
            st.time_input("Hora de llegada", now.time().replace(second=0, microsecond=0, tzinfo=None), key="rf_form_ll_time")
    llegada = _arrival_datetime()
    _, vida = _producto_db(st.session_state.get("rf_saved_producto", ""), isotopes)
    estimada = domain.actividad_decaida(
        st.session_state.get("rf_saved_actividad"),
        st.session_state.get("rf_form_ref_dt"), llegada, vida,
    )
    if estimada is not None:
        st.info(f"≈ {estimada:,.1f} MBq estimados al llegar")
    if st.session_state.get("rf_duplicado_detectado"):
        st.warning("Ya se registró este lote en el mismo destino durante las últimas 24 horas.")
        st.checkbox("Confirmo que corresponde registrar otra entrega", key="rf_confirmar_duplicado")
    if st.session_state.get("rf_insert_error") and st.session_state.get("rf_payload_pendiente"):
        st.error("La entrega no se guardó. Puedes reintentar sin volver a completar el formulario.")
        if st.button("Reintentar", width="stretch"):
            _guardar_payload(st.session_state["rf_payload_pendiente"])
    col_back, col_save = st.columns(2)
    with col_back:
        if st.button("Volver", width="stretch"):
            st.session_state["rf_step"] = 1
            st.rerun()
    with col_save:
        save = st.button("Registrar entrega", type="primary", width="stretch")
    if not save:
        return
    receptor = st.session_state.get("rf_form_receptor", "").strip()
    cargo = st.session_state.get("rf_form_cargo_receptor", "").strip()
    if db_ready and (not receptor or not cargo):
        st.error("Indica el nombre y cargo de quien recibe.")
        return
    destino = _destino_id(instituciones)
    if destino is None:
        st.error("No se pudo resolver la institución destino. Vuelve al paso anterior.")
        return
    if not st.session_state.get("rf_duplicado_detectado"):
        if dl.existe_envio_reciente(st.session_state.get("rf_saved_lote", ""), destino):
            st.session_state["rf_duplicado_detectado"] = True
            st.rerun()
    elif not st.session_state.get("rf_confirmar_duplicado"):
        st.warning("Confirma el registro duplicado antes de continuar.")
        return
    producto = st.session_state.get("rf_saved_producto", "")
    isotope_id, _ = _producto_db(producto, isotopes)
    otro = st.session_state.get("rf_saved_otro", "").strip()
    isotopo_texto = otro if producto == OPCION_OTRO_ISO else (producto if isotope_id is None else None)
    condicion_map = {"OK": "ok", "Revisar": "revisar", "Dañado": "danado"}
    payload = build_envio_payload(
        nombre_conductor=st.session_state.get("rf_conductor_nombre") or None,
        institucion_conductor=st.session_state.get("rf_conductor_inst") or None,
        origen_id=_origen_id(instituciones), destino_id=destino,
        isotopo_id=isotope_id, isotopo_texto=isotopo_texto,
        lote_numero=st.session_state.get("rf_saved_lote", ""),
        actividad_mbq=float(st.session_state.get("rf_saved_actividad") or 0) or None,
        actividad_ref_dt=st.session_state.get("rf_form_ref_dt"),
        salida_dt=st.session_state.get("rf_form_sal_dt"), llegada_dt=llegada.isoformat(),
        condicion_embalaje=condicion_map.get(condicion, "ok"),
        temperatura_c=st.session_state.get("rf_form_temp"),
        observaciones=st.session_state.get("rf_form_obs", "").strip() or None,
        estado="entregado",
        nombre_receptor=receptor if db_ready else None,
        cargo_receptor=cargo if db_ready else None,
    )
    _guardar_payload(payload)


def render() -> None:
    with st.container(key="rf_movil", width=520):
        instituciones = dl.load_instituciones_aprobadas()
        isotopes = dl.load_isotopes()
        db_ready = dl.rediseno_db_habilitado()
        if "rf_submitted_envio" in st.session_state:
            _confirmation(st.session_state["rf_submitted_envio"], instituciones, isotopes)
            return
        ui.page_header("Registrar una entrega", "Seguimiento de distribución de radiofármacos")
        _identity_chip()
        if st.session_state.get("rf_step", 1) == 1:
            _step_delivery(instituciones, isotopes)
        else:
            _step_reception(instituciones, isotopes, db_ready)
