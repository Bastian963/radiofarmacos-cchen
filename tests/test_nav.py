import nav


def test_nav_publica_y_admin_condicional():
    public = nav.nav_groups(False)
    assert public == [(nav.GRUPO_PUBLICO, ["Registrar entrega", "Consultar entrega", "Distribución"])]
    admin = dict(nav.nav_groups(True))
    assert admin[nav.GRUPO_ADMIN] == ["Panel", "Gestión"]


def test_slug_acceso_coincide_con_panel_y_layouts_son_validos():
    assert nav.ACCESO_SLUG == nav.slug("Panel") == "admin"
    assert nav.DEFAULT_SECTION == "Registrar entrega"
    assert {nav.layout_for(name) for name in nav.SECTIONS} <= {"centered", "wide"}
