# Rotación de secretos — Radiofarmacia (2026-07-13)

## Qué pasó

Hasta el 2026-07-13, `.streamlit/secrets.toml` contenía la `service_role_key` de
Supabase y 2 contraseñas de admin **en texto plano**, dentro de una carpeta
sincronizada por Dropbox. Aunque el archivo estaba gitignoreado, quedó expuesto
en: todos los equipos vinculados a Dropbox, los servidores de Dropbox y su
**historial de versiones** (que retiene las versiones viejas aunque el archivo
se edite). Por eso mover los secretos no basta: hay que **rotarlos**.

## Qué se hizo ya (no requiere acción)

- Los secretos se movieron a `~/.config/cchen/radiofarmacia.secrets.toml`
  (chmod 600, fuera de Dropbox), referenciado desde `.streamlit/config.toml`
  vía `[secrets] files`. El `secrets.toml` del repo quedó vacío de secretos.
- Las 2 contraseñas de admin se **rotaron** y ahora se guardan solo como
  `password_sha256`. Las nuevas contraseñas están en
  `~/.config/cchen/radiofarmacia-admin-credenciales.txt` — distribuir a
  Felipe Guevara por canal seguro y **borrar ese archivo** después.
- Se agregó `.dockerignore` para que `docker build` no hornee secretos.

## Pendiente — acciones manuales en dashboards (hacerlas pronto)

### 1. Rotar la service_role_key de Supabase (la más importante)

La key vieja sigue siendo válida y sigue visible en el historial de Dropbox.

1. Verificar primero si este proyecto Supabase (`uhoeftavcvuzcqhukshi`) es el
   mismo que usa `cchen-gestion-id` (el prefijo `rf_` de las tablas sugiere
   proyecto compartido). Si es compartido, el paso 3 es obligatorio.
2. En el dashboard de Supabase: Settings → API → "Reset service_role key"
   (la anon_key puede rotarse también, pero es de bajo riesgo por diseño).
3. Actualizar la key nueva en:
   - `~/.config/cchen/radiofarmacia.secrets.toml` (campo `service_role_key`)
   - Si el proyecto es compartido: el secret `SUPABASE_SERVICE_ROLE_KEY` en
     GitHub → repo `Bastian963/cchen-gestion-id` → Settings → Secrets →
     Actions (lo consume `.github/workflows/convocatorias_refresh.yml`,
     corre los lunes 13:00 UTC — rotar fuera de esa ventana).
4. Reiniciar la app y verificar que el panel admin sigue funcionando.

Nota: cuando se complete la migración a Supabase Auth (ver
`Database/migrate_auth_admins.sql`), la app dejará de necesitar la
service_role_key por completo y se podrá quitar del archivo de secretos.

### 2. Rotar GROQ_API_KEY (bajo riesgo)

La key vivía en `cchen-gestion-id/Dashboard/.streamlit/secrets.toml` (no
sincronizado por Dropbox, riesgo menor). Ya se movió a
`~/.streamlit/secrets.toml`. Rotarla en https://console.groq.com/keys y
actualizar ese archivo.
