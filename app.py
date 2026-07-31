"""Aplicación Streamlit de seguimiento de radiofármacos CCHEN."""

from pathlib import Path

import streamlit as st

import nav
from auth import admin_logout, admin_name, is_admin_logged_in, require_admin_login
from ui.theme import inject_css
from views import admin_gestion, admin_panel, consulta, form_conductor, publico


ASSETS = Path(__file__).parent / "assets"

st.set_page_config(
    page_title="Radiofármacos CCHEN",
    page_icon=str(ASSETS / "logo_cchen_claro.png"),
    layout="centered",
    initial_sidebar_state="collapsed",
)
inject_css()
st.logo(str(ASSETS / "logo_cchen_oscuro.png"), icon_image=str(ASSETS / "logo_cchen_claro.png"))

_RENDER = {
    "Registrar entrega": form_conductor.render,
    "Consultar entrega": consulta.render,
    "Distribución": publico.render,
    "Panel": admin_panel.render,
    "Gestión": admin_gestion.render,
}
_PAGE_TARGETS: dict[str, object] = {}


def _session_bar() -> None:
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        st.caption(f"Sesión: {admin_name()}")
        if st.button("Cerrar sesión", icon=":material/logout:", key="rf_logout"):
            admin_logout()
            st.rerun()


def _make_page_fn(name: str):
    def _page() -> None:
        st.set_page_config(layout=nav.layout_for(name))
        if name == nav.DEFAULT_SECTION and st.query_params.get("view") == "admin":
            st.query_params.clear()
            st.switch_page(_PAGE_TARGETS["admin"])
        if nav.group_of(name) == nav.GRUPO_ADMIN:
            if not require_admin_login():
                return
            _session_bar()
        _RENDER[name]()
    return _page


def _make_access_fn():
    def _page() -> None:
        st.set_page_config(layout="centered")
        require_admin_login()
    return _page


is_admin = is_admin_logged_in()
navigation: dict[str, list] = {}
for grupo, nombres in nav.nav_groups(is_admin):
    navigation[grupo] = [
        st.Page(
            _make_page_fn(name),
            title=name,
            url_path=nav.slug(name),
            icon=nav.icon_for(name),
            default=name == nav.DEFAULT_SECTION,
        )
        for name in nombres
    ]

form_conductor.CONSULTA_PAGE = navigation[nav.GRUPO_PUBLICO][1]

if is_admin:
    _PAGE_TARGETS["admin"] = navigation[nav.GRUPO_ADMIN][0]
else:
    acceso = st.Page(
        _make_access_fn(), title="Acceso", url_path=nav.ACCESO_SLUG,
        icon=":material/lock:"
    )
    navigation[nav.GRUPO_ADMIN] = [acceso]
    _PAGE_TARGETS["admin"] = acceso

st.navigation(navigation, position="top").run()
