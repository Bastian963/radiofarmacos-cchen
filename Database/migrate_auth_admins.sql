-- ============================================================
-- Migración: admins reales via Supabase Auth + RLS por rol admin
-- Aplicar en Supabase SQL Editor (Dashboard > SQL Editor).
--
-- Contexto: hasta ahora la app usaba la service_role_key para todas
-- las acciones de admin (bypass total de RLS) porque nunca existió
-- una sesión authenticated real. Esta migración crea la
-- infraestructura para eliminar ese bypass:
--   1. rf_admins: qué usuarios de auth.users son admins.
--   2. rf_is_admin(): helper para las políticas.
--   3. Endurece las políticas "cualquier authenticated" -> "solo admin"
--      y agrega la política SELECT-admin que faltaba en rf_instituciones
--      (sin ella, un admin autenticado no puede ver las pendientes).
--   4. RPC rf_proponer_institucion: permite al formulario público (anon)
--      proponer una institución y recibir su id, sin necesitar SELECT
--      sobre filas no aprobadas (el INSERT+RETURNING directo falla por RLS).
--   5. Re-asegura los GRANTs (incluye el contenido de fix_grants_rls.sql,
--      por si nunca se aplicó — historial git muestra errores 42501).
--
-- Es seguro aplicarla mientras la app corre en modo transicional
-- (admin_via_service_role = true): service_role ignora RLS, y las rutas
-- públicas anon no se tocan.
--
-- Después de aplicarla:
--   a) correr Database/provision_auth_admins.py (crea cuentas + rf_admins)
--   b) poner admin_via_service_role = false en el archivo de secretos
--   c) verificar el flujo admin completo; luego la service_role_key
--      puede eliminarse del archivo de secretos.
-- ============================================================

-- ── 1. Tabla de admins ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS rf_admins (
    user_id    UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    username   TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- RLS activo y sin políticas: solo service_role (que la ignora) toca la
-- tabla directamente; el resto la consulta vía rf_is_admin() (definer).
ALTER TABLE rf_admins ENABLE ROW LEVEL SECURITY;

-- ── 2. Helper para políticas ─────────────────────────────────
CREATE OR REPLACE FUNCTION rf_is_admin()
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (SELECT 1 FROM rf_admins WHERE user_id = auth.uid());
$$;

REVOKE ALL ON FUNCTION rf_is_admin() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rf_is_admin() TO authenticated;

-- ── 3. Endurecer políticas: authenticated genérico -> solo admin ──
-- Nota rendimiento (Supabase security-rls-performance): rf_is_admin() va
-- dentro de (SELECT ...) para que se evalúe una vez por statement, no por fila.

DROP POLICY IF EXISTS "rf_isotopes_auth_write" ON rf_isotopes;
DROP POLICY IF EXISTS "rf_isotopes_admin_write" ON rf_isotopes;
CREATE POLICY "rf_isotopes_admin_write"
    ON rf_isotopes FOR ALL TO authenticated
    USING ((SELECT rf_is_admin()))
    WITH CHECK ((SELECT rf_is_admin()));

DROP POLICY IF EXISTS "rf_instituciones_auth_update" ON rf_instituciones;
DROP POLICY IF EXISTS "rf_instituciones_admin_update" ON rf_instituciones;
CREATE POLICY "rf_instituciones_admin_update"
    ON rf_instituciones FOR UPDATE TO authenticated
    USING ((SELECT rf_is_admin()))
    WITH CHECK ((SELECT rf_is_admin()));

-- La política que FALTABA: sin esto, un admin autenticado solo ve
-- las aprobadas (rf_instituciones_public_read) y nunca las pendientes.
DROP POLICY IF EXISTS "rf_instituciones_admin_read" ON rf_instituciones;
CREATE POLICY "rf_instituciones_admin_read"
    ON rf_instituciones FOR SELECT TO authenticated
    USING ((SELECT rf_is_admin()));

DROP POLICY IF EXISTS "rf_envios_auth_read" ON rf_envios;
DROP POLICY IF EXISTS "rf_envios_admin_read" ON rf_envios;
CREATE POLICY "rf_envios_admin_read"
    ON rf_envios FOR SELECT TO authenticated
    USING ((SELECT rf_is_admin()));

DROP POLICY IF EXISTS "rf_envios_auth_update" ON rf_envios;
DROP POLICY IF EXISTS "rf_envios_admin_update" ON rf_envios;
CREATE POLICY "rf_envios_admin_update"
    ON rf_envios FOR UPDATE TO authenticated
    USING ((SELECT rf_is_admin()))
    WITH CHECK ((SELECT rf_is_admin()));

-- ── 4. RPC: proponer institución desde el formulario público ──
-- El formulario necesita el institucion_id de vuelta (es la FK del envío),
-- pero anon no puede SELECT filas con aprobada=false, así que un
-- INSERT ... RETURNING directo falla (42501). SECURITY DEFINER lo resuelve
-- manteniendo la validación en el servidor.
CREATE OR REPLACE FUNCTION rf_proponer_institucion(
    p_nombre TEXT,
    p_tipo   TEXT DEFAULT 'hospital',
    p_region TEXT DEFAULT NULL,
    p_ciudad TEXT DEFAULT NULL
)
RETURNS INTEGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    new_id INTEGER;
BEGIN
    IF p_nombre IS NULL OR length(trim(p_nombre)) < 3 THEN
        RAISE EXCEPTION 'Nombre de institución inválido (mínimo 3 caracteres).';
    END IF;
    -- El CHECK de la tabla valida p_tipo; aprobada/es_origen quedan
    -- forzados en FALSE (una propuesta nunca nace aprobada).
    INSERT INTO rf_instituciones (nombre, tipo, region, ciudad, aprobada, es_origen)
    VALUES (trim(p_nombre), COALESCE(NULLIF(trim(p_tipo), ''), 'hospital'),
            NULLIF(trim(p_region), ''), NULLIF(trim(p_ciudad), ''), FALSE, FALSE)
    RETURNING institucion_id INTO new_id;
    RETURN new_id;
END;
$$;

REVOKE ALL ON FUNCTION rf_proponer_institucion(TEXT, TEXT, TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rf_proponer_institucion(TEXT, TEXT, TEXT, TEXT) TO anon, authenticated;

-- ── 5. GRANTs (idempotente; incluye fix_grants_rls.sql) ──────
-- anon (conductores — formulario público)
GRANT SELECT ON rf_isotopes      TO anon;
GRANT SELECT ON rf_instituciones TO anon;
GRANT INSERT ON rf_envios        TO anon;
GRANT USAGE, SELECT ON SEQUENCE rf_envios_envio_id_seq TO anon;
-- El INSERT directo de instituciones para anon ya no es necesario
-- (pasa por la RPC), pero se deja por compatibilidad transicional:
GRANT INSERT ON rf_instituciones TO anon;
GRANT USAGE, SELECT ON SEQUENCE rf_instituciones_institucion_id_seq TO anon;

-- authenticated (admin dashboard; RLS restringe a rf_is_admin())
GRANT ALL ON rf_isotopes         TO authenticated;
GRANT ALL ON rf_instituciones    TO authenticated;
GRANT ALL ON rf_envios           TO authenticated;
GRANT ALL ON SEQUENCE rf_envios_envio_id_seq                  TO authenticated;
GRANT ALL ON SEQUENCE rf_instituciones_institucion_id_seq     TO authenticated;
GRANT ALL ON SEQUENCE rf_isotopes_isotope_id_seq              TO authenticated;
