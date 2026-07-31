# Invariantes del repositorio

- No crear `pages/` en la raíz; Streamlit activa allí el router multipágina heredado. Usar `views/`.
- No duplicar el formato label↔id de instituciones o isótopos fuera de `data_loader.py`.
- No incorporar credenciales al repositorio. Los secretos se cargan desde la ruta externa declarada en `.streamlit/config.toml`.
- Las lecturas `load_*` degradan a DataFrame vacío; las escrituras lanzan `RuntimeError` y la vista decide la interfaz.
