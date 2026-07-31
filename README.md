# Radiofarmacia CCHEN

Aplicación Streamlit para registrar y analizar la distribución de radiofármacos desde CCHEN hacia instituciones de salud.

```bash
streamlit run app.py --server.port 8502
```

Rutas principales:

- `/` o `/registrar`: registro móvil de entregas y página de inicio predeterminada.
- `/consulta`: consulta pública por código y lote.
- `/panel`: estadísticas públicas.
- `/admin`: acceso y panel administrativo.
- `/gestion`: gestión administrativa autenticada.

Cuando la vista pública de Supabase todavía no está disponible o no contiene
envíos, `/panel` usa un conjunto local de datos sintéticos para mantener visible
el dashboard. La interfaz y las descargas los identifican expresamente como
datos de demostración; no se insertan en Supabase ni se mezclan con datos reales.
El mismo fallback mantiene visible la analítica de `/admin` cuando no hay envíos
accesibles, pero deshabilita cualquier acción de edición mientras está activo.
El Panel de Admin abre con la fuente **Demostración** seleccionada; un administrador
puede cambiar explícitamente a **Supabase** para revisar la operación real.

## Regla estructural importante

Nunca crear un directorio `pages/` en la raíz. Streamlit lo interpreta como su router multipágina heredado, incluso si solo contiene `__pycache__`, y puede reemplazar la navegación declarada en `app.py` por páginas fantasma. Las páginas de esta aplicación viven en `views/`.

En local, los secretos viven fuera del repositorio en `/home/bastin/.config/cchen/radiofarmacia.secrets.toml`. En Community Cloud se cargan desde su consola de secretos, que aporta `.streamlit/secrets.toml`; ambos destinos están declarados en `.streamlit/config.toml` y el archivo cloud nunca se versiona.
