from pathlib import Path


def test_vista_publica_excluye_datos_identificantes():
    sql = Path("Database/migrate_2026_08_rediseno.sql").read_text().lower()
    view_columns = sql.split("create view rf_envios_publico", 1)[1].split("from rf_envios;", 1)[0]
    for forbidden in (
        "nombre_conductor", "institucion_conductor", "lote_numero", "observaciones",
        "temperatura_c", "nombre_receptor", "cargo_receptor", "uuid",
    ):
        assert forbidden not in view_columns
    assert "revoke all on rf_envios_publico from public" in sql


def test_seed_desactiva_y_no_borra_isotopos():
    sql = Path("Database/seed_isotopes_cchen.sql").read_text().lower()
    assert "delete" not in sql
    assert "activo = false" in sql
    assert all(product.lower() in sql for product in ("Tc-99m", "I-131", "F-18"))
