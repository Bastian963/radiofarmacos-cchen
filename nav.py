"""Registro puro de páginas y permisos de navegación."""

GRUPO_PUBLICO = "Conductores"
GRUPO_ADMIN = "Administración"

SECTIONS = {
    "Registrar entrega": ("form_conductor", "registrar", GRUPO_PUBLICO, "centered", ":material/local_shipping:"),
    "Consultar entrega": ("consulta", "consulta", GRUPO_PUBLICO, "centered", ":material/search:"),
    "Distribución": ("publico", "panel", GRUPO_PUBLICO, "wide", ":material/public:"),
    "Panel": ("admin_panel", "admin", GRUPO_ADMIN, "wide", ":material/monitoring:"),
    "Gestión": ("admin_gestion", "gestion", GRUPO_ADMIN, "wide", ":material/domain:"),
}
DEFAULT_SECTION = "Registrar entrega"
ACCESO_SLUG = "admin"


def nav_groups(is_admin: bool) -> list[tuple[str, list[str]]]:
    publicas = [name for name, data in SECTIONS.items() if data[2] == GRUPO_PUBLICO]
    groups = [(GRUPO_PUBLICO, publicas)]
    if is_admin:
        groups.append((GRUPO_ADMIN, [name for name, data in SECTIONS.items() if data[2] == GRUPO_ADMIN]))
    return groups


def slug(name: str) -> str:
    return SECTIONS[name][1]


def layout_for(name: str) -> str:
    return SECTIONS[name][3]


def group_of(name: str) -> str:
    return SECTIONS[name][2]


def icon_for(name: str) -> str:
    return SECTIONS[name][4]
