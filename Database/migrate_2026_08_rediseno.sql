-- Rediseño gobCL y trazabilidad pública de Radiofarmacia CCHEN.
-- Aplicar únicamente en el proyecto uhoeftavcvuzcqhukshi.
BEGIN;

-- Cadena de custodia y rechazo auditable de propuestas.
ALTER TABLE rf_envios ADD COLUMN IF NOT EXISTS nombre_receptor TEXT;
ALTER TABLE rf_envios ADD COLUMN IF NOT EXISTS cargo_receptor TEXT;
ALTER TABLE rf_instituciones ADD COLUMN IF NOT EXISTS rechazada_at TIMESTAMPTZ;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
         WHERE conname = 'rf_instituciones_aprobada_no_rechazada'
           AND conrelid = 'public.rf_instituciones'::regclass
    ) THEN
        ALTER TABLE public.rf_instituciones
        ADD CONSTRAINT rf_instituciones_aprobada_no_rechazada
        CHECK (NOT (aprobada AND rechazada_at IS NOT NULL));
    END IF;
END $$;

-- Acelera la guardia lote+destino+ventana temporal (igualdades antes del rango).
CREATE INDEX IF NOT EXISTS idx_rf_envios_lote_destino_llegada
    ON rf_envios (lote_numero, destino_id, llegada_dt DESC);

-- Vista pública: solo columnas no identificantes y agregables.
DROP VIEW IF EXISTS rf_envios_publico;
CREATE VIEW rf_envios_publico WITH (security_invoker = false) AS
SELECT envio_id, origen_id, destino_id, isotopo_id, isotopo_texto,
       actividad_mbq, actividad_ref_dt, salida_dt, llegada_dt,
       condicion_embalaje, estado, created_at
  FROM rf_envios;
REVOKE ALL ON rf_envios_publico FROM PUBLIC;
GRANT SELECT ON rf_envios_publico TO anon, authenticated;

-- Consulta pública: el lote actúa como segundo factor de conocimiento.
CREATE OR REPLACE FUNCTION rf_consultar_envio(p_codigo TEXT, p_lote TEXT)
RETURNS TABLE (
    codigo TEXT, destino TEXT, destino_region TEXT, producto TEXT,
    lote_numero TEXT, actividad_mbq NUMERIC, actividad_ref_dt TIMESTAMPTZ,
    salida_dt TIMESTAMPTZ, llegada_dt TIMESTAMPTZ, vida_media_h NUMERIC,
    condicion_embalaje TEXT, estado TEXT, cargo_receptor TEXT
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
    v_pref TEXT;
    v_lote TEXT;
BEGIN
    v_pref := lower(regexp_replace(coalesce(p_codigo, ''), '^[Rr][Ff]-?', ''));
    v_pref := left(regexp_replace(v_pref, '[^0-9a-f]', '', 'g'), 8);
    v_lote := trim(coalesce(p_lote, ''));
    IF length(v_pref) < 8 OR v_lote = '' THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT left(e.uuid::text, 8), d.nombre, d.region,
           coalesce(i.symbol, e.isotopo_texto),
           e.lote_numero, e.actividad_mbq, e.actividad_ref_dt,
           e.salida_dt, e.llegada_dt, i.vida_media_h,
           e.condicion_embalaje, e.estado, e.cargo_receptor
      FROM rf_envios e
      LEFT JOIN rf_instituciones d ON d.institucion_id = e.destino_id
      LEFT JOIN rf_isotopes i ON i.isotope_id = e.isotopo_id
     WHERE e.uuid::text LIKE v_pref || '%'
       AND e.lote_numero = v_lote
     LIMIT 1;
END; $$;
REVOKE ALL ON FUNCTION rf_consultar_envio(TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rf_consultar_envio(TEXT, TEXT) TO anon, authenticated;

-- Guardia anti-duplicado: revela solo un booleano y nunca datos del envío.
CREATE OR REPLACE FUNCTION rf_existe_envio(p_lote TEXT, p_destino_id INT)
RETURNS BOOLEAN LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
    SELECT EXISTS (
        SELECT 1 FROM rf_envios
         WHERE lote_numero = p_lote
           AND destino_id = p_destino_id
           AND llegada_dt >= NOW() - INTERVAL '24 hours'
    );
$$;
REVOKE ALL ON FUNCTION rf_existe_envio(TEXT, INT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rf_existe_envio(TEXT, INT) TO anon, authenticated;

COMMIT;
