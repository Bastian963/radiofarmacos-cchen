import ast
import hashlib
import tomllib
from pathlib import Path

from ui.tokens import PALETTE


PROTECTED_HASHES = {
    "institucion_label": "df34955f0e2e21f77e7ce503ee8c3569d600947e8240e52be6c5290f705b8799",
    "isotopo_label": "6a9039d7f44549563a644a155b26975eafb072b11d824da40bb2fcba31541480",
    "opciones_instituciones": "44174f90c6fd9348cd8c4a848b35a048d467ca0be089d5c504a47192a8b57dcd",
    "opciones_isotopos": "ad965bc8d954e119b10f24785713059bd666d94956a48bdad786bf4eb0b8ebad",
    "merge_envios_display": "ec070bac10dd61a81df3b8e60869b4bd2c590cb0fded4de31e1011fdb8ac48e0",
}


def test_paleta_config_y_guardas_estructurales():
    config = tomllib.loads(Path(".streamlit/config.toml").read_text())
    assert PALETTE == config["theme"]["chartCategoricalColors"]
    assert config["secrets"]["files"] == [
        "/home/bastin/.config/cchen/radiofarmacia.secrets.toml",
        ".streamlit/secrets.toml",
    ]
    assert not Path("pages").exists()


def test_funciones_protegidas_siguen_byte_identicas():
    source = Path("data_loader.py").read_text()
    tree = ast.parse(source)
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in PROTECTED_HASHES:
            segment = ast.get_source_segment(source, node)
            found[node.name] = hashlib.sha256(segment.encode()).hexdigest()
    assert found == PROTECTED_HASHES
