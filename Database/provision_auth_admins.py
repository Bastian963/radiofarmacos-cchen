"""
Aprovisiona las cuentas de Supabase Auth para los admins de Radiofarmacia
y las registra en rf_admins.

Correr UNA VEZ, después de aplicar migrate_auth_admins.sql:

    python Database/provision_auth_admins.py

Lee los usuarios (username, auth_email) del archivo de secretos externo
(~/.config/cchen/radiofarmacia.secrets.toml) y pide cada contraseña por
consola (debe ser la MISMA que valida el hash password_sha256 local —
el admin escribe una sola contraseña en el login).

Idempotente: si la cuenta ya existe, actualiza la contraseña y re-asegura
la fila en rf_admins.
"""
from __future__ import annotations

import getpass
import hashlib
import sys
import tomllib
from pathlib import Path

SECRETS_PATH = Path.home() / ".config" / "cchen" / "radiofarmacia.secrets.toml"


def _load_cfg() -> dict:
    if not SECRETS_PATH.exists():
        sys.exit(f"No existe {SECRETS_PATH}. Ver .streamlit/secrets.toml.example.")
    with open(SECRETS_PATH, "rb") as f:
        return tomllib.load(f)


def main() -> None:
    cfg = _load_cfg()
    supa = cfg["supabase"]
    users = [u for u in cfg.get("internal_auth", {}).get("users", []) if u.get("auth_email")]
    if not users:
        sys.exit("No hay usuarios con auth_email en el archivo de secretos.")

    from supabase import create_client

    admin = create_client(supa["url"], supa["service_role_key"])

    # Cuentas existentes, por email (paginado defensivo)
    existing: dict[str, str] = {}
    page = 1
    while True:
        batch = admin.auth.admin.list_users(page=page, per_page=100)
        if not batch:
            break
        for u in batch:
            if u.email:
                existing[u.email.lower()] = u.id
        if len(batch) < 100:
            break
        page += 1

    for user in users:
        username, email = user["username"], user["auth_email"].lower()
        pw = getpass.getpass(f"Contraseña para {username} <{email}>: ")
        if not pw:
            print(f"  [skip] {username}: contraseña vacía.")
            continue

        # Coherencia con el hash local: el login valida sha256 ANTES de
        # llegar a Supabase; si difieren, el admin nunca podrá entrar.
        local_hash = user.get("password_sha256", "").strip().lower()
        if local_hash and hashlib.sha256(pw.encode()).hexdigest() != local_hash:
            print(f"  [ERROR] {username}: la contraseña no coincide con el "
                  f"password_sha256 del archivo de secretos. Corrige uno de los dos.")
            continue

        if email in existing:
            uid = existing[email]
            admin.auth.admin.update_user_by_id(uid, {"password": pw})
            print(f"  [ok] {username}: cuenta existente, contraseña actualizada ({uid})")
        else:
            resp = admin.auth.admin.create_user({
                "email": email,
                "password": pw,
                "email_confirm": True,
                "user_metadata": {"username": username, "app": "radiofarmacia"},
            })
            uid = resp.user.id
            print(f"  [ok] {username}: cuenta creada ({uid})")

        admin.table("rf_admins").upsert(
            {"user_id": uid, "username": username}, on_conflict="user_id"
        ).execute()
        print(f"       registrado en rf_admins.")

    print("\nListo. Siguiente paso: admin_via_service_role = false en el archivo "
          "de secretos y verificar el login admin.")


if __name__ == "__main__":
    main()
