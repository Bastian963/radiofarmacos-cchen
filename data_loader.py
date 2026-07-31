"""
Capa de acceso a datos para la app de seguimiento de radiofarmacos CCHEN.
Sigue el mismo patrón que Dashboard/data_loader.py: Supabase con secrets.toml,
fallback a env vars, paginación por bloques de 1000 filas.

Contrato de errores:
- Lecturas (load_*): nunca lanzan; ante error devuelven DataFrame vacío y loguean.
- Escrituras (insert_*/update_*/aprobar_*): lanzan RuntimeError; el caller decide la UI.

Este módulo también es dueño del mapeo dominio→UI (labels de selectbox ↔ ids) y
de los merges de despliegue, para que ese join viva en un solo lugar.
"""
import logging
import os
import uuid as _uuid
from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd
import streamlit as st

_log = logging.getLogger(__name__)

PAGE_SIZE = 1000

# Clave de session_state donde vive el cliente Supabase autenticado del admin.
# Es POR SESIÓN a propósito: _client()/_service_client() son singletons de
# proceso (lru_cache) compartidos entre todas las sesiones de Streamlit, así
# que autenticarlos filtraría el token de un admin a los demás usuarios.
_ADMIN_CLIENT_KEY = "rf_admin_supabase_client"

try:
    from supabase import create_client
except ImportError:
    create_client = None


# ─── Credenciales ────────────────────────────────────────────────────────────

def _get_creds(service_role: bool = False) -> tuple[str, str]:
    try:
        url = st.secrets["supabase"]["url"]
        key_name = "service_role_key" if service_role else "anon_key"
        key = st.secrets["supabase"][key_name]
        return str(url).strip(), str(key).strip()
    except Exception:
        pass

    url = (os.getenv("SUPABASE_URL") or os.getenv("SUPABASE_PUBLIC_URL") or "").strip()
    if service_role:
        key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_SERVICE_ROLE") or "").strip()
    else:
        key = (os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


@lru_cache(maxsize=1)
def _client():
    url, key = _get_creds(service_role=False)
    if not create_client or not url or not key:
        return None
    try:
        return create_client(url, key)
    except Exception:
        return None


@lru_cache(maxsize=1)
def _service_client():
    url, key = _get_creds(service_role=True)
    if not create_client or not url or not key:
        return None
    try:
        return create_client(url, key)
    except Exception:
        return None


# ─── Sesión admin (Supabase Auth) ─────────────────────────────────────────────

def _admin_via_service_role() -> bool:
    """Modo transicional: True = acciones admin vía service_role (pre-migración).

    Pasar a False tras aplicar Database/migrate_auth_admins.sql y correr
    Database/provision_auth_admins.py. En False, las acciones admin usan la
    sesión Supabase Auth del usuario y RLS es el enforcement real.
    """
    try:
        val = st.secrets["supabase"].get("admin_via_service_role")
        if val is not None:
            return bool(val)
    except Exception:
        pass
    return os.getenv("RF_ADMIN_VIA_SERVICE_ROLE", "true").strip().lower() != "false"


def admin_sign_in(auth_email: str | None, password: str) -> tuple[bool, str]:
    """Inicia sesión Supabase Auth para el admin y la guarda en la sesión.

    En modo transicional el fallo no es bloqueante (la cuenta puede no existir
    aún); en modo final, sin sesión Auth no hay acciones de admin.
    """
    transitional = _admin_via_service_role()
    if not auth_email:
        msg = "Usuario sin auth_email configurado en secretos."
        return (True, msg) if transitional else (False, msg)

    url, key = _get_creds(service_role=False)
    if not create_client or not url or not key:
        msg = "Supabase no disponible para iniciar sesión."
        return (True, msg) if transitional else (False, msg)

    try:
        cli = create_client(url, key)  # cliente propio de ESTA sesión
        cli.auth.sign_in_with_password({"email": auth_email, "password": password})
        st.session_state[_ADMIN_CLIENT_KEY] = cli
        return True, ""
    except Exception as e:
        _log.warning("Sign-in Supabase Auth falló para %s: %s", auth_email, e)
        st.session_state.pop(_ADMIN_CLIENT_KEY, None)
        msg = "Credenciales no válidas en Supabase Auth."
        return (True, msg) if transitional else (False, msg)


def admin_sign_out() -> None:
    cli = st.session_state.pop(_ADMIN_CLIENT_KEY, None)
    if cli is not None:
        try:
            cli.auth.sign_out()
        except Exception:
            pass


def _admin_client():
    """Cliente para acciones de admin.

    Transicional: service_role (comportamiento histórico, bypass RLS).
    Final: el cliente autenticado de la sesión; si el token expiró intenta
    refresh y, si no se puede, invalida la sesión para forzar re-login.
    """
    if _admin_via_service_role():
        return _service_client()

    cli = st.session_state.get(_ADMIN_CLIENT_KEY)
    if cli is None:
        raise RuntimeError("Sesión de administrador no iniciada. Vuelve a ingresar.")
    try:
        session = cli.auth.get_session()  # refresca solo si expiró
        if session is None:
            raise RuntimeError("expirada")
    except Exception:
        st.session_state.pop(_ADMIN_CLIENT_KEY, None)
        raise RuntimeError("Sesión de administrador expirada. Vuelve a ingresar.")
    return cli


# ─── Fetch paginado ───────────────────────────────────────────────────────────

def _fetch(table: str, order_by: str, use_admin: bool = False, desc: bool = False) -> pd.DataFrame:
    cli = _admin_client() if use_admin else _client()
    if cli is None:
        raise RuntimeError("Supabase no disponible. Configura secrets.toml.")

    rows: list[dict] = []
    start = 0
    while True:
        resp = (
            cli.table(table)
            .select("*")
            .order(order_by, desc=desc)
            .range(start, start + PAGE_SIZE - 1)
            .execute()
        )
        batch = list(resp.data or [])
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        start += PAGE_SIZE

    return pd.DataFrame(rows)


# ─── Loaders para catálogos (TTL largo, raramente cambian) ───────────────────

@st.cache_data(ttl=3600, show_spinner=False)
def load_isotopes() -> pd.DataFrame:
    try:
        df = _fetch("rf_isotopes", "isotope_id")
        return df[df["activo"] == True].copy() if not df.empty else df
    except Exception as e:
        _log.warning("Error cargando rf_isotopes: %s", e)
        return pd.DataFrame(columns=["isotope_id", "symbol", "nombre_completo", "color_hex", "unidad_actividad"])


@st.cache_data(ttl=3600, show_spinner=False)
def load_isotopes_all() -> pd.DataFrame:
    """Catálogo completo para etiquetar envíos históricos, incluidos inactivos."""
    try:
        return _fetch("rf_isotopes", "isotope_id")
    except Exception as e:
        _log.warning("Error cargando catálogo histórico de rf_isotopes: %s", e)
        return pd.DataFrame(columns=["isotope_id", "symbol", "nombre_completo", "color_hex", "vida_media_h"])


@st.cache_data(ttl=300, show_spinner=False)
def load_instituciones_aprobadas() -> pd.DataFrame:
    """Instituciones aprobadas visibles en el formulario (anon key, RLS filtra)."""
    try:
        df = _fetch("rf_instituciones", "institucion_id")
        return df.sort_values("nombre") if not df.empty else df
    except Exception as e:
        _log.warning("Error cargando rf_instituciones: %s", e)
        return pd.DataFrame(columns=["institucion_id", "nombre", "nombre_corto", "tipo", "region", "ciudad", "lat", "lon", "es_origen"])


@st.cache_data(ttl=60, show_spinner=False)
def load_instituciones_admin() -> pd.DataFrame:
    """Todas las instituciones incluyendo pendientes (solo admin)."""
    try:
        return _fetch("rf_instituciones", "created_at", use_admin=True, desc=True)
    except Exception as e:
        _log.warning("Error cargando instituciones admin: %s", e)
        return pd.DataFrame()


@st.cache_data(ttl=60, show_spinner=False)
def load_envios() -> pd.DataFrame:
    """Todos los envíos (solo admin)."""
    try:
        return _fetch("rf_envios", "llegada_dt", use_admin=True)
    except Exception as e:
        _log.warning("Error cargando rf_envios: %s", e)
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def load_envios_publico() -> pd.DataFrame:
    """Envíos sin datos identificantes, legibles con la anon key."""
    try:
        return _fetch("rf_envios_publico", "llegada_dt")
    except Exception as e:
        _log.warning("Error cargando rf_envios_publico: %s", e)
        return pd.DataFrame()


@st.cache_data(ttl=60, show_spinner=False)
def rediseno_db_habilitado() -> bool:
    """Comprueba la migración T8 sin exponer datos ni bloquear la app."""
    cli = _client()
    if cli is None:
        return False
    try:
        cli.table("rf_envios_publico").select("envio_id").limit(1).execute()
        return True
    except Exception:
        return False


# ─── Escritura ────────────────────────────────────────────────────────────────

def insert_envio(data: dict) -> dict:
    """Inserta un envío desde el formulario público (anon + RLS).

    El uuid del comprobante se genera aquí y VIAJA EN EL INSERT (queda
    almacenado, así RF-xxxxxxxx sí es consultable después). Es necesario
    porque anon no puede leer rf_envios: un INSERT con RETURNING fallaría
    por RLS (el 42501 histórico), así que se inserta con returning=minimal.
    """
    try:
        if _admin_via_service_role():
            cli = _service_client()
            if cli is None:
                raise RuntimeError("Supabase no disponible.")
            resp = cli.table("rf_envios").insert(data).execute()
            return resp.data[0] if resp.data else {"ok": True}

        cli = _client()
        if cli is None:
            raise RuntimeError("Supabase no disponible.")
        data = dict(data)
        data.setdefault("uuid", str(_uuid.uuid4()))
        cli.table("rf_envios").insert(data, returning="minimal").execute()
        return {"uuid": data["uuid"]}
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError("No se pudo registrar la entrega.") from e


def insert_institucion_nueva(data: dict) -> dict:
    """Inserta institución propuesta por conductor (formulario público).

    En modo final va por la RPC rf_proponer_institucion (SECURITY DEFINER):
    anon no puede leer filas no aprobadas, así que un INSERT directo no
    podría devolver el institucion_id que el formulario necesita como FK.
    """
    try:
        if _admin_via_service_role():
            cli = _service_client()
            if cli is None:
                raise RuntimeError("Supabase no disponible.")
            data.setdefault("aprobada", False)
            data.setdefault("es_origen", False)
            resp = cli.table("rf_instituciones").insert(data).execute()
            load_instituciones_aprobadas.clear()
            return resp.data[0] if resp.data else {"ok": True}

        cli = _client()
        if cli is None:
            raise RuntimeError("Supabase no disponible.")
        resp = cli.rpc("rf_proponer_institucion", {
            "p_nombre": data.get("nombre"),
            "p_tipo": data.get("tipo") or "hospital",
            "p_region": data.get("region"),
            "p_ciudad": data.get("ciudad"),
        }).execute()
        load_instituciones_aprobadas.clear()
        return {"institucion_id": resp.data}
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError("No se pudo proponer la institución.") from e


def aprobar_institucion(institucion_id: int, lat: float | None = None, lon: float | None = None) -> None:
    """Admin aprueba una institución pendiente."""
    cli = _admin_client()
    if cli is None:
        raise RuntimeError("Cliente admin no disponible.")
    payload: dict = {"aprobada": True, "rechazada_at": None}
    if lat is not None:
        payload["lat"] = lat
    if lon is not None:
        payload["lon"] = lon
    try:
        cli.table("rf_instituciones").update(payload).eq("institucion_id", institucion_id).execute()
    except Exception as e:
        # Compatibilidad temporal mientras T8 aún no se aplica en Supabase.
        if "rechazada_at" not in str(e):
            raise RuntimeError("No se pudo aprobar la institución.") from e
        payload.pop("rechazada_at", None)
        try:
            cli.table("rf_instituciones").update(payload).eq("institucion_id", institucion_id).execute()
        except Exception as fallback_error:
            raise RuntimeError("No se pudo aprobar la institución.") from fallback_error
    load_instituciones_admin.clear()
    load_instituciones_aprobadas.clear()


def rechazar_institucion(institucion_id: int) -> None:
    """Quita una propuesta de la cola sin borrar la fila referenciada por FK."""
    cli = _admin_client()
    if cli is None:
        raise RuntimeError("Cliente admin no disponible.")
    payload = {"aprobada": False, "rechazada_at": datetime.now(timezone.utc).isoformat()}
    try:
        cli.table("rf_instituciones").update(payload).eq("institucion_id", institucion_id).execute()
    except Exception as e:
        raise RuntimeError("No se pudo rechazar la institución; aplica primero la migración T8.") from e
    load_instituciones_admin.clear()


def consultar_envio(codigo: str, lote: str) -> dict | None:
    """Consulta pública por código + lote. None si no hay coincidencia."""
    cli = _client()
    if cli is None:
        raise RuntimeError("Supabase no disponible.")
    try:
        resp = cli.rpc("rf_consultar_envio", {"p_codigo": codigo, "p_lote": lote}).execute()
    except Exception as e:
        raise RuntimeError("Consulta pública no habilitada todavía.") from e
    filas = list(resp.data or [])
    return filas[0] if filas else None


def existe_envio_reciente(lote: str, destino_id: int) -> bool:
    """Guardia no bloqueante para duplicados del mismo destino en 24 horas."""
    cli = _client()
    if cli is None:
        return False
    try:
        resp = cli.rpc(
            "rf_existe_envio", {"p_lote": lote, "p_destino_id": int(destino_id)}
        ).execute()
        return bool(resp.data)
    except Exception as e:
        _log.warning("Chequeo de duplicado falló: %s", e)
        return False


def update_envio_estado(envio_id: int, estado: str) -> None:
    """Admin actualiza estado de un envío."""
    cli = _admin_client()
    if cli is None:
        raise RuntimeError("Cliente admin no disponible.")
    try:
        cli.table("rf_envios").update({"estado": estado}).eq("envio_id", envio_id).execute()
    except Exception as e:
        raise RuntimeError("No se pudo actualizar el estado del envío.") from e
    load_envios.clear()


def insert_isotope(data: dict) -> dict:
    """Admin agrega un nuevo isótopo al catálogo."""
    cli = _admin_client()
    if cli is None:
        raise RuntimeError("Cliente admin no disponible.")
    try:
        resp = cli.table("rf_isotopes").insert(data).execute()
    except Exception as e:
        raise RuntimeError("No se pudo agregar el isótopo.") from e
    if resp.data:
        load_isotopes.clear()
        return resp.data[0]
    raise RuntimeError("No se pudo agregar el isótopo.")


def prep_envios(envios: pd.DataFrame) -> pd.DataFrame:
    """Copia y normaliza fechas/números sin mutar el DataFrame de entrada."""
    df = envios.copy()
    for col in ("llegada_dt", "salida_dt", "actividad_ref_dt", "created_at"):
        if col in df:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    for col in ("actividad_mbq", "temperatura_c"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "llegada_dt" in df:
        df["fecha"] = df["llegada_dt"].dt.tz_convert("America/Santiago").dt.date
    return df


# ─── Mapeo dominio→UI (funciones puras, sin Streamlit ni red) ─────────────────
# El formato del label es la clave de join entre el selectbox y el id de la BD:
# debe construirse SOLO aquí para que ambos lados no puedan divergir.

def institucion_label(row) -> str:
    """Label único de una institución para selectbox."""
    region = row.get("region") if hasattr(row, "get") else None
    return f"{row['nombre']} ({region})" if region else str(row["nombre"])


def isotopo_label(row) -> str:
    """Label único de un isótopo para selectbox."""
    lbl = str(row["symbol"])
    nombre = row.get("nombre_completo") if hasattr(row, "get") else None
    if nombre:
        lbl += f" — {nombre}"
    return lbl


def opciones_instituciones(df: pd.DataFrame) -> tuple[list[str], dict[str, int]]:
    """(labels ordenados, {label: institucion_id}) a partir del catálogo."""
    labels: list[str] = []
    id_map: dict[str, int] = {}
    if not df.empty:
        for _, row in df.iterrows():
            lbl = institucion_label(row)
            labels.append(lbl)
            id_map[lbl] = int(row["institucion_id"])
    return labels, id_map


def opciones_isotopos(df: pd.DataFrame) -> tuple[list[str], dict[str, int]]:
    """(labels, {label: isotope_id}) a partir del catálogo de isótopos."""
    labels: list[str] = []
    id_map: dict[str, int] = {}
    if not df.empty:
        for _, row in df.iterrows():
            lbl = isotopo_label(row)
            labels.append(lbl)
            id_map[lbl] = int(row["isotope_id"])
    return labels, id_map


def merge_envios_display(envios: pd.DataFrame, instituciones: pd.DataFrame,
                         isotopes: pd.DataFrame) -> pd.DataFrame:
    """Agrega a los envíos las columnas de despliegue: destino, symbol,
    color_hex y radiofarmaco (symbol con fallback a isotopo_texto)."""
    df = envios.copy()
    if df.empty:
        return df

    if not instituciones.empty and {"institucion_id", "nombre"} <= set(instituciones.columns):
        df = df.merge(
            instituciones[["institucion_id", "nombre"]].rename(columns={"nombre": "destino"}),
            left_on="destino_id", right_on="institucion_id", how="left",
        )
    else:
        df["destino"] = pd.NA

    if not isotopes.empty and {"isotope_id", "symbol"} <= set(isotopes.columns):
        iso_cols = ["isotope_id", "symbol"]
        if "color_hex" in isotopes.columns:
            iso_cols.append("color_hex")
        df = df.merge(isotopes[iso_cols], left_on="isotopo_id", right_on="isotope_id", how="left")
    if "symbol" not in df.columns:
        df["symbol"] = pd.NA
    if "color_hex" not in df.columns:
        df["color_hex"] = pd.NA

    texto = df["isotopo_texto"] if "isotopo_texto" in df.columns else pd.Series(pd.NA, index=df.index)
    df["radiofarmaco"] = df["symbol"].fillna(texto)
    return df
