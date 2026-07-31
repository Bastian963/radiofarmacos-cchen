# Base de datos — Radiofarmacia CCHEN

Aplicar scripts únicamente en el proyecto Supabase `uhoeftavcvuzcqhukshi`.

## Orden de aplicación

Para una instalación nueva:

1. `schema_radiofarmacia.sql`
2. `seed_instituciones.sql`
3. `migrate_auth_admins.sql`
4. `migrate_2026_08_rediseno.sql`
5. `seed_isotopes_cchen.sql`

En una base existente se omite el schema inicial y se aplican las migraciones pendientes en ese mismo orden. `migrate_auth_admins.sql` es segura mientras `admin_via_service_role=true`; el corte a sesiones Auth + RLS queda fuera del rediseño actual.

## Catálogo CCHEN

Los productos activos son Tc-99m, I-131 y F-18. `seed_isotopes_cchen.sql` desactiva los demás con `activo=FALSE`; nunca elimina filas porque los envíos históricos conservan la FK.

## Trazabilidad pública

- `rf_envios_publico` permite estadísticas agregadas sin exponer conductor, lote, observaciones, temperatura ni receptor.
- `rf_consultar_envio(código, lote)` exige el lote como segundo factor y retorna una sola coincidencia sin datos del conductor.
- `rf_existe_envio(lote, destino)` solo retorna un booleano para evitar registros duplicados en 24 horas.

Las funciones usan `SECURITY DEFINER`, un `search_path` fijo y permisos explícitos. La vista con derechos del propietario es deliberada: permite lectura anónima de las columnas no identificantes sin conceder `SELECT` sobre `rf_envios`.

## Instituciones

Las propuestas nacen con `aprobada=FALSE`. `rechazada_at` las quita de la cola sin borrar una fila que puede estar referenciada por un envío; aprobar limpia esa marca.

Después de aplicar, validar con la anon key que la vista y ambas RPC funcionan y ejecutar los asesores de Supabase. El aviso esperado por `security_invoker=false` debe revisarse como excepción documentada.
