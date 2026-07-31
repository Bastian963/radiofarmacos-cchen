# Radiofarmacia CCHEN

Aplicación Streamlit para registrar y analizar la distribución de radiofármacos desde CCHEN hacia instituciones de salud.

```bash
streamlit run app.py --server.port 8502
```

Rutas principales:

- `/` o `/registrar`: registro móvil de entregas.
- `/consulta`: consulta pública por código y lote.
- `/panel`: estadísticas públicas.
- `/admin`: acceso y panel administrativo.
- `/gestion`: gestión administrativa autenticada.

## Regla estructural importante

Nunca crear un directorio `pages/` en la raíz. Streamlit lo interpreta como su router multipágina heredado, incluso si solo contiene `__pycache__`, y puede reemplazar la navegación declarada en `app.py` por páginas fantasma. Las páginas de esta aplicación viven en `views/`.

En local, los secretos viven fuera del repositorio en `/home/bastin/.config/cchen/radiofarmacia.secrets.toml`. En Community Cloud se cargan desde su consola de secretos, que aporta `.streamlit/secrets.toml`; ambos destinos están declarados en `.streamlit/config.toml` y el archivo cloud nunca se versiona.
