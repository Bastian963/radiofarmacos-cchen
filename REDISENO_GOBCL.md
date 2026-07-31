# Especificación de implementación — Rediseño app Radiofármacos CCHEN

> Documento de hand-off. Ejecutar **T0 → T13 en orden**. Cada tarea trae archivos, código y criterio de aceptación. Todo el texto de UI en español de Chile, sin emojis en la interfaz.

---

## 1. Contexto

App en `/home/bastin/Dropbox/CCHEN/Radiofarmacia/` — Streamlit + Supabase, puerto 8502. Registra la distribución de radiofármacos desde CCHEN (La Reina) a hospitales y clínicas de Chile. Hoy: formulario móvil anónimo para conductores + panel admin al que se llega por `?view=admin`.

**Objetivos:**

1. **Catálogo real:** CCHEN produce **3** radiofármacos — `Tc-99m`, `I-131`, `F-18`. Hoy el catálogo tiene 11 y el campo es *opcional*.
2. **Trazabilidad pública:** la confirmación promete *"Guarda el código RF-xxxxxxxx para consultas"* y **no existe pantalla de consulta**. Crearla, más un panel público de estadísticas con mapa de cobertura, sin login.
3. **Identidad Gobierno de Chile:** masthead azul marino con franja tricolor, tipografía oficial gobCL, paleta única. Hoy hay **cuatro paletas** descoordinadas y CSS que apunta a `data-testid` que Streamlit ya renombró.
4. **Explotar datos muertos:** `salida_dt`, `actividad_mbq` y `vida_media_h` se capturan y nunca se usan.

**Decisiones ya tomadas por el usuario — no volver a plantearlas:**

| Tema | Decisión |
|---|---|
| Acceso a estadísticas | **Panel público abierto.** Agregados + mapa sin login. Detalle de un envío solo con código. Nunca se expone el nombre del conductor. |
| Cadena de custodia | **`nombre_receptor` + `cargo_receptor`** en `rf_envios`. **Sin** foto de evidencia. |
| Catálogo | **3 productos + escape "Otro"**. Los otros 8 pasan a `activo=FALSE` (no se borran). |
| Métricas admin | **Tránsito y decaimiento**, **Actividad total (GBq)**, **Cobertura territorial**. **No** se pidió módulo de incidentes/embalaje — no construirlo. |

---

## 2. Hechos verificados contra el paquete instalado

Todo esto está comprobado contra `streamlit 1.50.0` / `plotly 6.6.0` instalados. **No re-investigar.**

### 2.1 Entorno

- streamlit **1.50.0**, plotly **6.6.0**, pandas, **openpyxl 3.1.5**, pytest instalados. `requirements.txt` pinnea `streamlit==1.45.0` (desactualizado).
- Proyecto Supabase de esta app: **`uhoeftavcvuzcqhukshi`**. ⚠️ El MCP de Supabase puede estar apuntando a `wbcffoqmwbyuvxfymzda`, que es el **observatorio** y no tiene tablas `rf_*`.
- Repo propio `github.com/Bastian963/radiofarmacos-cchen`, rama `main`, último commit `571d2ed`, con **7 modificados + 6 sin trackear** del refactor de seguridad de julio **sin commitear**.
- Fuentes gobCL en `/home/bastin/Proyectos/cchen-gestion-id/Dashboard/assets/fonts/gobCL_{Light,Regular,Bold,Heavy}.woff2`. Logos en `.../Dashboard/assets/logo_cchen360{,_oscuro}.png`.

### 2.2 ⚠️ Trampa de API — `st.plotly_chart` NO acepta `width`

Firma real: `plotly_chart(figure_or_data, use_container_width=True, *, theme, key, on_select, selection_mode, config, **kwargs)`.

`width="stretch"` **no es un parámetro**: cae en `**kwargs`, y el cuerpo hace

```python
if kwargs:
    show_deprecation_warning("The keyword arguments have been deprecated ... Use `config` instead")
```

→ una **caja amarilla de warning visible sobre cada gráfico**. La app hermana (`cchen-gestion-id/Dashboard/`) tiene ~60 llamadas así; **no portar ese patrón**.

**Regla correcta, por elemento:**

| Elemento | Forma correcta |
|---|---|
| `st.plotly_chart` | **`st.plotly_chart(fig)`** — sin `width`, sin `use_container_width` (ya viene `True` por defecto y no está deprecado acá) |
| `st.dataframe`, `st.button`, `st.download_button`, `st.image`, `st.container` | `width="stretch"` (acá sí, y `use_container_width` **sí** está deprecado) |

No hacer un `sed` global de `use_container_width`: el reemplazo depende del elemento.

### 2.3 Capacidades nativas de 1.50 que ahorran CSS (verificadas)

- **`st.container(*, border, key, width, height, horizontal, horizontal_alignment, vertical_alignment, gap)`**
  - `key=` genera una clase CSS **`st-key-<key>`** (documentado: *"class name prefixed with `st-key-`"`*) → **el gancho para acotar CSS a una página**, sin `:has()`.
  - `width=520` (int, px) y docs: si excede al padre, se ajusta al padre → seguro en un teléfono de 360 px.
  - `horizontal=True` → *"laid out horizontally and **will overflow to the next line** if they don't fit"* → **el wrap de las tarjetas KPI es nativo, cero media queries.**
- **`st.metric(label, value, delta, *, border=False, width, height, chart_data=None, chart_type='line')`** → tarjetas KPI nativas con borde y **sparkline**.
- **`st.segmented_control`**, **`st.badge`**, **`st.pills`**, directivas `:material/<nombre>:` y `:green-badge[…]`.
- **`[theme]` extendido**, opciones confirmadas: `linkColor`, `borderColor`, `dataframeBorderColor`, `dataframeHeaderBackgroundColor`, `codeBackgroundColor`, `showWidgetBorder`, `baseRadius`, `buttonRadius`, `baseFontSize`, `font`, `headingFont`, `codeFont`, `headingFontSizes`, `headingFontWeights`, `chartCategoricalColors`, **`chartSequentialColors`**, **`theme.fontFaces`**, y tripletes semánticos `{red,orange,yellow,green,blue,violet,gray}{Color,BackgroundColor,TextColor}`.
  - Los tripletes semánticos tematizan `st.error/warning/success/info` **y** las directivas badge → **las clases `.alert-*` del app hermana quedan de más**.
  - **`[[theme.fontFaces]]`** + `server.enableStaticServing = true` registra gobCL nativamente desde `static/fonts/`, disponible en el **primer paint** (masthead) y sin ~130 KB de base64 en el CSS.
- **`server.enableStaticServing`** sirve `./static` como `/app/static`. **`client.toolbarMode = "viewer"`** reemplaza el `#MainMenu, footer {visibility:hidden}`.
- **`st.set_page_config` es aditivo**: *"can be called multiple times in a script run… The calls are additive, with each successive call overriding only the parameters that are specified."* → **layout por página, nativo**, sin hacks de ancho.
- `st.navigation(pages, position="top")` acepta `Mapping[str, Sequence[Page]]`. `st.Page(page, *, title, icon, url_path, default)`, y el hash de página se calcula desde `url_path` (`calc_md5(self._url_path)`) — dato **cargante** para T9.
- **No existe** opción de tema para el fondo del `header` → el masthead azul marino **sí** requiere CSS. Es la aplicación correcta de "nativo primero, CSS solo para lo que el tema no expresa".

### 2.4 `[secrets] files` REEMPLAZA los defaults

Doc oficial: *"List of locations where secrets are searched… Order is important, import is first to last."* Es una lista de reemplazo, **no aditiva**.

**Consecuencia:** hoy `.streamlit/secrets.toml` **no se lee**. Es un archivo con forma de credenciales dentro de una carpeta sincronizada por Dropbox que Streamlit ni abre → **borrarlo** (T13). Y al reescribir `config.toml`, el bloque `[secrets] files` va **primero y textual**.

### 2.5 Bug confirmado: el choropleth nunca funcionó

`components/chile_map.py:144` une con `featureidkey="properties.Region"` y `locations="region"` (nombres cortos de la BD). Descargué el GeoJSON: sus valores son los nombres oficiales largos —

```
'Región Metropolitana de Santiago'   'Región del Bío-Bío'   'Región de La Araucanía'
"Región del Libertador Bernardo O'Higgins"   'Región de Aysén del Gral.Ibañez del Campo'
'Región de Valparaíso' … + 'Zona sin demarcar'      (17 features)
```

**Cero coincidencias.** Y "Bío-Bío" ≠ "Biobío", así que normalizar strings tampoco sirve (se rompe con tildes y con "del General Carlos Ibáñez del Campo"). El GeoJSON trae **`properties.codregion`** (código CUT, 1–16, y **0 = 'Zona sin demarcar'**): ese es el join key.

Mapa verificado codregion → región:
`1` Tarapacá · `2` Antofagasta · `3` Atacama · `4` Coquimbo · `5` Valparaíso · `6` O'Higgins · `7` Maule · `8` Biobío · `9` Araucanía · `10` Los Lagos · `11` Aysén · `12` Magallanes · `13` Metropolitana · `14` Los Ríos · `15` Arica y Parinacota · `16` Ñuble

### 2.6 El GeoJSON hay que **simplificarlo**, no solo vendorizarlo

`plotly.io.to_json()` **incrusta el dict `geojson` completo en el spec de la figura**, así que se manda al navegador en cada render del choropleth. El archivo crudo son **1,45 MB**.

Medí que redondear coordenadas a 3 decimales solo baja a 82% (1,30 MB) — **eso no sirve**. Lo que sirve es simplificar la *geometría* (T3).

### 2.7 Renombrar `pages/` es necesario y hay dos detalles finos

`pages/` es el directorio mágico: Streamlit decide con `Path(main_script_parent/"pages").exists()` y entonces ejecuta el router multipágina v1, que hace `glob("pages/*.py")` y **ejecuta el archivo como script** → `form.py`/`admin.py` solo *definen* `render()` → **página en blanco**.

1. Es un `.exists()`, así que **un `pages/__pycache__/` sobrante mantiene la trampa armada** → `rm -rf pages` y afirmarlo en un test.
2. El flag se resuelve **una vez por proceso** → **reiniciar el servidor** después del renombre.
3. `client.showSidebarNavigation=false` **no** es un arreglo: solo oculta la nav; las páginas fantasma siguen siendo alcanzables por URL.

---

## 3. Restricciones — no romper

1. **`[secrets] files = ["/home/bastin/.config/cchen/radiofarmacia.secrets.toml"]`** se conserva textual en `.streamlit/config.toml`, y va primero. Nunca escribir credenciales en el repo (ver `ROTACION_SECRETOS.md`).
2. **No tocar** la lógica de credenciales de `auth.py` (sha256 + `hmac.compare_digest`) ni `admin_sign_in`/`_admin_client`/`_admin_via_service_role` de `data_loader.py`.
3. **Conservar byte-idénticas** las 5 funciones puras ya testeadas de `data_loader.py:319-390` (`institucion_label`, `isotopo_label`, `opciones_instituciones`, `opciones_isotopos`, `merge_envios_display`). Son el contrato de join entre el label del selectbox y el id de la BD, y `test_labels_paso2_y_paso3_son_identicos` es la aserción que las mantiene honestas. No duplicar ese formato en ninguna vista.
4. **No borrar filas** de `rf_isotopes`: los envíos históricos las referencian por FK. Solo `activo = FALSE`.
5. **No commitear ni pushear.** El usuario decide.
6. Cada tarea deja la app **ejecutable**.
7. Contrato de errores de `data_loader.py`: lecturas `load_*` **nunca lanzan** (DataFrame vacío + log); escrituras **lanzan `RuntimeError`** y la vista decide la UI.

---

## 4. Árbol objetivo

```
Radiofarmacia/
├── app.py                    ~70 líneas: set_page_config, inject_css, st.logo,
│                             registro de nav → st.navigation(position="top").run()
├── nav.py              NEW   registro PURO (sin importar streamlit). Testeable.
├── auth.py                   ← git mv components/auth.py
├── data_loader.py            + load_envios_publico, consultar_envio, existe_envio_reciente
├── domain.py           NEW   lógica pura (regiones, decaimiento, tránsito, cobertura)
├── ui/                 NEW   capa reutilizable
│   ├── __init__.py
│   ├── tokens.py             ★ paleta única. NO importa streamlit.
│   ├── theme.py              ★ ÚNICO punto de inyección de CSS
│   ├── components.py         sec, page_header, kpi_row, estado_badge, recibo, stepper
│   ├── charts.py             style_fig, bar_h, donut, area_ts, box_por_producto
│   ├── maps.py               ← components/chile_map.py, plotly 6 + join codregion
│   └── export.py             make_csv, make_xlsx, download_row
├── views/              ← git mv pages views
│   ├── __init__.py
│   ├── form_conductor.py     ← form.py, 2 pasos
│   ├── form_rules.py   NEW   PURO: placeholders, validar_entrega, build_payload
│   ├── consulta.py     NEW   consulta pública por código + lote
│   ├── publico.py      NEW   panel público de distribución
│   ├── admin_panel.py  ← admin.py (KPIs, tránsito, actividad, cobertura, tabla)
│   └── admin_gestion.py NEW  instituciones + catálogo
├── static/fonts/gobCL_{Light,Regular,Bold,Heavy}.woff2   ← [[theme.fontFaces]]
├── assets/
│   ├── logo_cchen_claro.png · logo_cchen_oscuro.png
│   └── geo/chile_regiones.geojson    ← vendorizado + simplificado, ~200 KB
├── Database/
│   ├── migrate_2026_08_rediseno.sql  NEW
│   └── seed_isotopes_cchen.sql       NEW
├── tests/
│   ├── test_data_loader.py   existentes (8)
│   ├── test_domain.py  NEW
│   ├── test_form_rules.py NEW
│   ├── test_nav.py     NEW
│   └── test_tokens.py  NEW  (paleta↔config.toml, guard [secrets], guard no-pages/)
├── requirements.txt
└── requirements-dev.txt  NEW  pytest
```

**Se elimina:** `components/mobile_css.py`, el directorio `pages/`, `ADMIN_CSS`, las ~24 constantes pastel, los 19 `_SVG_PATHS` + `_ico`, los dos `@import url(Inter)`, `.streamlit/secrets.toml`.

**Nota de naming:** `views/` (no `sections/`) porque acá son páginas distintas — formulario público, consulta, admin — no secciones de un mismo dashboard como en la app hermana.

---

## T0 — Congelar

```bash
cd /home/bastin/Dropbox/CCHEN/Radiofarmacia
git status --short          # 7 modificados + 6 sin trackear del refactor de julio
git checkout -b rediseno-gobcl
```

Avisar al usuario que conviene commitear el trabajo de julio **aparte y primero**: el trabajo de auth/RLS es irrevisable si el diff del rediseño le cae encima. **No commitear tú.**

---

## T1 — Matar el directorio mágico (solo `git mv`, cero cambios de contenido)

```bash
git mv pages views
git mv views/form.py  views/form_conductor.py
git mv views/admin.py views/admin_panel.py
git mv components/auth.py auth.py
git mv components/chile_map.py ui/maps.py     # el contenido se reescribe en T7
git rm components/mobile_css.py
rm -rf pages                                   # ← incluye __pycache__: el chequeo es .exists()
rmdir components 2&gt;/dev/null || true
mkdir -p ui && touch ui/__init__.py views/__init__.py
```

Actualizar solo los imports (`from components.auth import …` → `from auth import …`), nada más. **Reiniciar el servidor** (el flag es de vida de proceso).

**Por qué el renombre va primero y solo:** en T10 `form_conductor.py` pierde más de la mitad de sus líneas. Si el renombre y la reescritura van en el mismo commit, cae bajo el umbral de detección de renombres de Git y `git log --follow` pierde la historia.

Agregar `tests/test_tokens.py::test_no_existe_directorio_pages` → `assert not Path("pages").exists()`.

**Aceptación T1:** `python -m pytest tests/ -q` verde (8 tests); `?view=admin` carga y **no aparece nav fantasma en el sidebar**.

---

## T2 — Piso de dependencias

`requirements.txt`:

```
streamlit>=1.50.0,<1.51   # [theme] extendido + [[theme.fontFaces]], st.container(horizontal=/width=/key=),
                          # st.metric(border=,chart_data=), st.segmented_control,
                          # set_page_config aditivo, st.navigation(position="top")
supabase==2.15.2
plotly>=6.0,<7            # px.scatter_map / px.choropleth_map / go.Scattermap / layout.map
pandas>=2.0.0
openpyxl>=3.1             # NUEVO — make_xlsx()
# requests: ELIMINADO — el GeoJSON queda vendorizado, sin red en runtime
```

`requirements-dev.txt` (nuevo): `pytest>=8`. Fuera de `requirements.txt` a propósito: `.dockerignore` ya excluye `tests/`.

El techo `<1.51` no es paranoia: parte del CSS depende de testids internos (`stMetricValue`, `stMetricLabel`, `stTopNavSection`, `stBaseButton-primary`) — exactamente lo que se rompió entre 1.45 y 1.50. Con el techo puesto y todo el CSS en un archivo, el próximo quiebre es una tarde.

`requests` solo se usaba en `chile_map.py:29-31`; confirmar con `grep -rn requests --include=*.py .` (supabase usa httpx).

---

## T3 — Assets

```bash
mkdir -p static/fonts assets/geo
cp /home/bastin/Proyectos/cchen-gestion-id/Dashboard/assets/fonts/gobCL_*.woff2 static/fonts/
cp /home/bastin/Proyectos/cchen-gestion-id/Dashboard/assets/logo_cchen360.png        assets/logo_cchen_claro.png
cp /home/bastin/Proyectos/cchen-gestion-id/Dashboard/assets/logo_cchen360_oscuro.png assets/logo_cchen_oscuro.png
```

Las fuentes van a **`static/fonts/`** (no `assets/`) porque `server.enableStaticServing` sirve `./static` como `/app/static`, que es lo que referencia `[[theme.fontFaces]]`.

`assets/` está **vacío** hoy, así que el `LOGO_PATH = assets/logo.png` de ambas páginas nunca resolvió y siempre cayó al wordmark de texto.

**GeoJSON — vendorizar simplificando** (una vez, documentar la receta en `assets/geo/README.md`):

```bash
curl -sL https://raw.githubusercontent.com/fcortes/Chile-GeoJSON/master/Regional.geojson -o /tmp/raw.geojson
npx mapshaper /tmp/raw.geojson -simplify 4% keep-shapes \
  -filter-fields codregion,Region \
  -o format=geojson precision=0.001 assets/geo/chile_regiones.geojson
```

1,45 MB → ~150–250 KB. **Obligatorio**, no cosmético: plotly incrusta el geojson en el spec de la figura (§2.6). Si `mapshaper` no está disponible, cualquier simplificación de geometría equivalente sirve; lo que **no** sirve es solo redondear coordenadas.

**Aceptación T3:** `ls static/fonts/` → 4 `.woff2`; `assets/geo/chile_regiones.geojson` &lt; 400 KB, parsea, y los 16 `codregion` de `domain.REGION_CODIGO` aparecen en él.

---

## T4 — Tema

### `ui/tokens.py` — paleta única, sin importar streamlit

```python
BLUE   = "#0F69B4"   # AZUL Gob.cl (PANTONE 293C) — primario
NAVY   = "#0A3D67"   # azul profundo — masthead, cifras KPI
SKY    = "#2E86C1"
RED    = "#EB3C46"   # ROJO Gob.cl (PANTONE 185C) — SOLO estado crítico
GREEN  = "#1E9E62"
AMBER  = "#C88A04"
PURPLE = "#7B2D8B"
CORAL  = "#C0603A"
TEAL   = "#0F766E"
SLATE  = "#667085"
MIST   = "#98A2B3"

# RED queda FUERA de la secuencia categórica a propósito: en series neutras se
# lee como error. Debe coincidir con chartCategoricalColors del config.toml.
PALETTE = [BLUE, TEAL, AMBER, PURPLE, SKY, GREEN, CORAL, SLATE]

COLOR_PRODUCTO = {"Tc-99m": BLUE, "I-131": TEAL, "F-18": AMBER}   # = rf_isotopes.color_hex
TIPO_COLOR = {"CCHEN": NAVY, "hospital": BLUE, "clinica": TEAL,
              "laboratorio": PURPLE, "otro": SLATE}
ESTADO_BADGE = {"entregado": "green", "incidente": "orange", "cancelado": "gray"}
```

`tests/test_tokens.py` afirma `PALETTE == tomllib.load(config.toml)["theme"]["chartCategoricalColors"]` para que no puedan divergir.

### `.streamlit/config.toml` (reemplazo completo)

```toml
# ── PRIMERO Y NO TOCAR: los secretos viven fuera de Dropbox a propósito. ──
# OJO: secrets.files REEMPLAZA los defaults, no los suma. Consecuencia:
# ./.streamlit/secrets.toml NO se lee (por eso se borra en T13).
[secrets]
files = ["/home/bastin/.config/cchen/radiofarmacia.secrets.toml"]

# Identidad Gobierno de Chile: azul #0F69B4 (PANTONE 293C), rojo #EB3C46
# (PANTONE 185C, reservado a estado crítico), tipografía oficial gobCL.
[theme]
base = "light"
primaryColor = "#0F69B4"
backgroundColor = "#EDF1F7"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#1F2937"
linkColor = "#0F69B4"
borderColor = "#E4E9F0"
dataframeBorderColor = "#E4E9F0"
dataframeHeaderBackgroundColor = "#EEF3F8"
showWidgetBorder = true
baseRadius = "10px"
buttonRadius = "6px"
font = "gobCL, system-ui, sans-serif"
headingFont = "gobCL, system-ui, sans-serif"
codeFont = "ui-monospace, monospace"
headingFontSizes = ["2.0rem", "1.2rem", "0.98rem"]
headingFontWeights = [800, 700, 700]
chartCategoricalColors = ["#0F69B4","#0F766E","#C88A04","#7B2D8B","#2E86C1","#1E9E62","#C0603A","#667085"]
chartSequentialColors  = ["#F0F6FF","#DCEAFB","#C3DBF6","#A5C9F0","#82B4E8","#5C9BDD","#3A80CE","#1F69B8","#12539B","#0A3D67"]
# Tripletes semánticos: tematizan st.error/warning/success/info Y las directivas
# badge → reemplazan las clases .alert-* del app hermana.
redColor = "#EB3C46"
greenColor = "#1E9E62"
yellowColor = "#C88A04"
blueColor = "#0F69B4"
grayColor = "#667085"
violetColor = "#7B2D8B"
orangeColor = "#C0603A"

[[theme.fontFaces]]
family = "gobCL"
url = "app/static/fonts/gobCL_Light.woff2"
weight = "300"
style = "normal"
[[theme.fontFaces]]
family = "gobCL"
url = "app/static/fonts/gobCL_Regular.woff2"
weight = "400"
style = "normal"
[[theme.fontFaces]]
family = "gobCL"
url = "app/static/fonts/gobCL_Bold.woff2"
weight = "700"
style = "normal"
[[theme.fontFaces]]
family = "gobCL"
url = "app/static/fonts/gobCL_Heavy.woff2"
weight = "800"
style = "normal"

[server]
headless = true
maxUploadSize = 5
enableStaticServing = true    # sirve ./static como /app/static — lo exige fontFaces

[client]
toolbarMode = "viewer"        # reemplaza el CSS #MainMenu, footer {visibility:hidden}
```

**Fallback si `[[theme.fontFaces]]` falla** (proxy, Cloud): portar `sections/theme.py::_font_faces()` de la app hermana — base64 `@font-face` armado al importar e inyectado con `st.markdown(..., unsafe_allow_html=True)`. Ese camino está probado en producción allá. **No** inyectar base64 por `st.html` sin verificar que sobrevive a DOMPurify.

### `ui/theme.py` — solo lo que el tema no expresa (~120 líneas)

`_CSS` se arma **una vez a nivel de módulo**; `inject_css()` es un solo `st.markdown`. Contenido:

1. **Masthead azul marino + franja tricolor** — no existe opción de tema para el fondo del header:
   ```css
   header[data-testid="stHeader"]{background:#0A3D67!important;height:3.6rem!important;position:relative}
   header[data-testid="stHeader"]::after{content:"";position:absolute;left:0;right:0;bottom:0;height:3px;
     background:linear-gradient(90deg,#0F69B4 0 33%,#FFF 33% 66%,#EB3C46 66% 100%)}
   ```
   Usar `::after`, **no** `border-bottom:3px solid transparent` + `border-image:… 1`: con slice `1` el border-image pinta los cuatro bordes y pelea en silencio con `[theme] borderColor`.
2. **Links del top-nav en blanco, acotados al masthead** — `header[data-testid="stHeader"] [data-testid="stTopNavSection"] a{…}`, `a[aria-current="page"]{border-bottom:2px solid #FFF}`, más `stTopNavPopover` sobre fondo oscuro y `stToolbar svg{fill:rgba(255,255,255,.9)}`. El acotado es lo que evita despintar los `st.page_link` del cuerpo.
3. **Jerarquía invertida sobre `st.metric` nativo** (~5 reglas): valor primero grande en NAVY, etiqueta después chica en versalitas.
   ```css
   [data-testid="stMetric"]{display:flex;flex-direction:column;gap:.3rem;
     border-top:4px solid var(--kpi-accent,#0F69B4)}
   [data-testid="stMetricValue"]{order:1;font-size:2.15rem!important;font-weight:800!important;
     color:#0A3D67!important;letter-spacing:-1px}
   [data-testid="stMetricLabel"]{order:2;font-size:.68rem!important;font-weight:700!important;
     text-transform:uppercase;letter-spacing:.8px;color:#667085!important}
   [data-testid="stMetricDelta"]{order:3}
   [data-testid="stMetric"]:hover{box-shadow:0 8px 22px rgba(10,61,103,.12);transform:translateY(-2px)}
   ```
4. **Estados `:hover`** de botones (no tematizables).
5. **`h1` en NAVY** (el peso ya lo da `headingFontWeights`).
6. **`.rf-recibo` / `.rf-ref-mono`** — la única tarjeta hecha a mano: el comprobante monoespaciado `RF-XXXXXXXX`. Sin equivalente nativo y es lo que el conductor más mira.
7. **Bloque móvil acotado por key** (ver T10).
8. **Scrollbar.**

**Borrado respecto del app hermana**, porque 1.50 lo hace nativo: `.alert-*` (tripletes semánticos), pesos de `h1/h2` (`headingFontWeights`), radios de botón/expander (`baseRadius`/`buttonRadius`), bordes de dataframe (`dataframeBorderColor`), color de texto de alertas (`*TextColor`), tabs (`primaryColor`).

> ⚠️ **Verificar los testids en DevTools antes de cerrar la tarea:** `stHeader`, `stTopNavSection`, `stTopNavPopover`, `stMetric`, `stMetricValue`, `stMetricLabel`, `stBaseButton-primary`. El CSS actual está roto justamente por hardcodear testids renombrados (`baseButton-primary` → `stBaseButton-primary`). Si algo no calza, corregirlo **solo acá**.

**Aceptación T4:** app con masthead azul marino y franja tricolor, tipografía gobCL (DevTools → Computed → font-family) y **cero requests a `fonts.googleapis.com`**.

---

## T5 — Componentes, gráficos y exportación

### `ui/components.py`

```python
def sec(titulo: str) -> None                      # barra vertical BLUE 3px + título
def page_header(titulo: str, bajada: str = "") -> None   # antetítulo ★ + st.title + bajada
def estado_badge(estado: str) -> None             # st.badge con ESTADO_BADGE (no HTML)
def alerta(texto: str, tono: str = "info") -> None  # st.info/warning/error/success nativos
def recibo(referencia: str, filas: list[tuple[str,str]]) -> None   # la ÚNICA tarjeta HTML
def stepper(paso: int, total: int, etiqueta: str) -> None
def kpi_row(*tarjetas) -> None
```

`kpi_row` usa contenedores nativos — **sin `.kpi-card`, sin `flex-wrap` CSS**, porque `horizontal=True` desborda a la línea siguiente por sí solo:

```python
def kpi_row(*tarjetas):
    """tarjetas = [(label, valor, delta, accent, spark), ...]"""
    with st.container(horizontal=True, gap="small"):
        for label, valor, delta, accent, spark in tarjetas:
            with st.container(key=f"kpi-{_slug(label)}"):
                st.metric(label, valor, delta=delta, border=True,
                          chart_data=spark, chart_type="area")
```

El acento por tarjeta va por una regla por key, **solo donde el color informa** (ej. incidentes → RED): `.st-key-kpi-incidentes [data-testid="stMetric"]{--kpi-accent:#EB3C46}`.

Los 19 `_SVG_PATHS` + `_ico()` se **eliminan**: usar directivas `:material/<nombre>:`.

`stepper`: se puede hacer con ~15 líneas de HTML (mantiene los puntos) o full nativo `st.progress((paso-1)/total, text=f"Paso {paso} de {total} · {etiqueta}")`. Para un formulario que se usa en 3G, preferir nativo; queda a criterio.

### `ui/charts.py`

Elimina las ~15 llamadas duplicadas a `update_layout` de `admin.py`.

```python
def style_fig(fig, *, height=300, showlegend=False, margin=None):
    """Estilo de la casa. Sin títulos de plotly: el sec() de arriba es el título."""
    fig.update_layout(
        height=height, showlegend=showlegend,
        margin=margin or dict(t=10, b=10, l=0, r=0),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="gobCL, system-ui, sans-serif", size=11, color="#334155"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left"),
    )
    fig.update_xaxes(showgrid=False, zerolinecolor="#E4E9F0")
    fig.update_yaxes(showgrid=True, gridcolor="#EEF3F8", zerolinecolor="#E4E9F0")
    return fig

def bar_h(df, *, valor, categoria, color=BLUE, height=300, top=10)
def donut(labels, values, *, color_map=None, height=300, centro="total")
def area_ts(df, *, x, y, color, color_map=None, height=280)
def box_por_producto(df, *, valor, producto, height=300)
```

Reglas: **`st.plotly_chart(fig)` — sin `width`, sin `use_container_width`** (§2.2). `color_discrete_sequence=PALETTE` para multi-serie, `[BLUE]` para una sola. Escalas secuenciales: **omitir `color_continuous_scale`** y dejar que las provea `[theme] chartSequentialColors` bajo `theme="streamlit"` — una paleta hardcodeada menos.

### `ui/export.py`

```python
def make_csv(df) -> bytes                        # utf-8-sig (BOM, para Excel)
def make_xlsx(df, sheet_name="Datos") -> bytes   # openpyxl, hoja truncada a 31 chars
def download_row(df, basename, key, *, sheet_name="Datos", label="Descargar") -> None
    """CSV + Excel lado a lado. Si el df está vacío, botones DESHABILITADOS,
    no ocultos: la descarga sigue siendo descubrible. width="stretch" en ambos."""
```

**Aceptación T5:** los tres módulos importan; un smoke que renderice `kpi_row` y `bar_h` **sin cajas amarillas de warning**.

---

## T6 — `domain.py` + `views/form_rules.py` + tests

Lógica pura: **sin streamlit, sin red**. Es el patrón que ya funciona en `data_loader.py:319-390`.

```python
# (nombre corto usado en la BD, codregion CUT del GeoJSON), norte→sur
REGIONES_CHILE: tuple[tuple[str, int], ...] = (
    ("Arica y Parinacota", 15), ("Tarapacá", 1), ("Antofagasta", 2),
    ("Atacama", 3), ("Coquimbo", 4), ("Valparaíso", 5),
    ("Metropolitana", 13), ("O'Higgins", 6), ("Maule", 7),
    ("Ñuble", 16), ("Biobío", 8), ("Araucanía", 9),
    ("Los Ríos", 14), ("Los Lagos", 10), ("Aysén", 11), ("Magallanes", 12),
)
REGION_CODIGO: dict[str, int] = {n: c for n, c in REGIONES_CHILE}
NOMBRES_REGIONES: tuple[str, ...] = tuple(n for n, _ in REGIONES_CHILE)
PRODUCTOS_CCHEN: tuple[str, ...] = ("Tc-99m", "I-131", "F-18")

def region_a_codigo(nombre) -> int | None
    """Tolerante a mayúsculas, tildes y al prefijo 'Región de '."""

def actividad_decaida(actividad_mbq, ref_dt, target_dt, vida_media_h) -> float | None
    """A = A0 · 2^(-Δh/t½). Δh negativo es VÁLIDO y da más que A0: en
    radiofarmacia es habitual calibrar la actividad a una hora futura.
    None si falta cualquier dato."""

def horas_transito(salida_dt, llegada_dt) -> float | None
    """None si falta una de las dos o si sale negativo (dato inconsistente)."""

def agregar_metricas_envio(envios, isotopes) -> pd.DataFrame
    """+ vida_media_h, transito_h, actividad_llegada_mbq, vidas_media, pct_restante.
    Primera vez que salida_dt se usa para algo."""

def cobertura_regional(envios, instituciones) -> pd.DataFrame
    """SIEMPRE 16 filas: [region, codregion, n_envios, actividad_mbq].
    El 0-fill es el punto: una región sin entregas debe verse como brecha de
    acceso, no como hueco sin datos (que es lo que hace hoy el choropleth)."""

def resumen_periodo(envios, desde, hasta) -> dict
    """KPIs + delta contra el período anterior de igual duración."""

def rutas_lonlat(envios, instituciones, n=30) -> tuple[list, list]
    """UNA polilínea: [o1,d1,None, o2,d2,None, ...] — reemplaza el loop de 30 traces."""

def normalizar_codigo_rf(texto) -> str | None
    """'RF-1A2B3C4D' | 'rf1a2b3c4d' | ' 1a2b3c4d ' → '1a2b3c4d'.
    None si no quedan 8 hex."""
```

`REGIONES_CHILE` **reemplaza** la lista hardcodeada de `pages/form.py:245-250` y pasa a alimentar el selectbox del formulario, el 0-fill del choropleth y el KPI de cobertura.

`views/form_rules.py` (puro): `PLACEHOLDER_*`, `OPCION_*`, `build_envio_payload(...)` y

```python
def validar_entrega(destino_sel, nueva_inst_id, lote, producto_sel, otro_texto) -> list[str]
    """Sucesora de pages/form.py::_validar_paso2 (hoy testeada). Mensajes exactos,
    en el orden de los campos:
      "Selecciona la institución destino."
      "Agrega la institución antes de continuar."
      "El número de lote es requerido."
      "Selecciona el radiofármaco."          ← NUEVO: ahora obligatorio
      "Especifica cuál radiofármaco."        ← eligió Otro sin texto
    """
```

### Tests

`tests/test_domain.py`:
- `actividad_decaida`: F-18 (t½=1.83 h) a 1 vida media → **50%**; a 2 → 25%; Δ negativo → **&gt;A0**; `vida_media_h=None` → `None`; `actividad_mbq=None` → `None`.
- `horas_transito`: normal; `salida_dt=None` → `None`; llegada &lt; salida → `None`.
- `cobertura_regional`: **siempre 16 filas**, también con `envios` vacío; regiones sin entregas en `0`; `codregion` únicos dentro de 1–16.
- `REGION_CODIGO`: `set(values) == set(range(1,17))`; los nombres coinciden con `Database/seed_instituciones.sql`.
- `region_a_codigo`: `"Región de Valparaíso"`, `"valparaiso"`, `"Valparaíso"` → `5`; basura → `None`.
- `resumen_periodo`: período anterior vacío → deltas `None`, sin división por cero.
- `normalizar_codigo_rf`: 3 variantes + `None` para basura y códigos cortos.
- `rutas_lonlat`: longitudes iguales, `None` cada 3 posiciones, respeta `n`.

`tests/test_form_rules.py`: los 5 mensajes de `validar_entrega` + camino feliz vacío.
`tests/test_data_loader.py`: **solo** cambia el import de `_validar_paso2` → `form_rules.validar_entrega`. Los otros 7 no se tocan.
`tests/test_tokens.py`: paleta↔`config.toml`, `[secrets] files` presente (parseado con `tomllib`), `not Path("pages").exists()`.

**Aceptación T6:** `python -m pytest tests/ -q` verde, incluidos los 8 previos.

---

## T7 — `ui/maps.py`

```python
@st.cache_resource(show_spinner=False)      # dict de solo lectura: evita la copia profunda de cache_data
def _chile_geojson() -> dict:
    return json.loads(_GEOJSON_PATH.read_text("utf-8"))   # assets/geo/chile_regiones.geojson
```

`mapa_instituciones(envios, instituciones, *, mostrar_rutas=True, height=520)`:
- `px.scatter_map(..., map_style="carto-positron", zoom=3.8, center={"lat":-33.45,"lon":-70.65}, color="tipo", color_discrete_map=TIPO_COLOR, size="size_col", size_max=40, height=520)`.
- Rutas: **un** `go.Scattermap` desde `domain.rutas_lonlat()`, `mode="lines"`, `line={"width":1.5,"color":"rgba(15,105,180,0.28)"}`, `hoverinfo="skip"`, `showlegend=False`. Los traces bajan de ~35 a `n_tipos + 1`.
- **Arreglar el orden de dibujo:** construir `fig = go.Figure()`, agregar **primero** el trace de líneas, después `fig.add_traces(px_fig.data)`, y copiar `px_fig.layout.map`. Hoy `add_scattermapbox()` después de `px.scatter_mapbox` dibuja las rutas **encima** de los marcadores; solo lo disimula el alpha bajo.
- `fig.update_layout(map=dict(...), margin=dict(t=0,b=0,l=0,r=0))` — **`map=`, no `mapbox=`**.
- Conservar el filtrado de instituciones sin `lat/lon` con el `st.info` accionable que ya existe.

`mapa_cobertura(cobertura_df, *, height=500)`:
- `px.choropleth_map(..., geojson=_chile_geojson(), featureidkey="properties.codregion", locations="codregion", color="n_envios", map_style="carto-positron", zoom=3.5, center={"lat":-35.5,"lon":-71.5}, height=500, opacity=0.72)`.
- **Omitir `color_continuous_scale`** → lo provee `chartSequentialColors`.
- **Sin `title=`** de plotly: `sec()` es el título. (Hoy `_section_stats` pone los dos → título duplicado.)

`centroide_region(codregion) -> tuple[float,float] | None`: centro del bounding box del GeoJSON vendorizado, para prellenar lat/lon al aprobar instituciones en vez del `-33.45/-70.65` fijo de `admin.py:479`.

`st.plotly_chart(fig)` en ambos — **sin `width`**.

**Aceptación T7:** `mapa_cobertura(cobertura_regional(...))` pinta regiones (hoy sale vacío). Sin warnings de deprecación de plotly. `grep -rn mapbox --include=*.py .` sin resultados.

---

## T8 — Base de datos + `data_loader.py`

### `Database/migrate_2026_08_rediseno.sql`

Mismo estilo que `migrate_auth_admins.sql`: `SECURITY DEFINER` + `SET search_path = public` + `REVOKE ALL FROM PUBLIC` + `GRANT EXECUTE` explícito.

```sql
BEGIN;

-- ── 1. Cadena de custodia ────────────────────────────────────
-- Hoy el registro no dice quién aceptó el paquete en el hospital:
-- la cadena de custodia se corta justo en la entrega.
ALTER TABLE rf_envios ADD COLUMN IF NOT EXISTS nombre_receptor TEXT;
ALTER TABLE rf_envios ADD COLUMN IF NOT EXISTS cargo_receptor  TEXT;

-- ── 2. Vista pública agregable ───────────────────────────────
-- Habilita el panel abierto exponiendo SOLO columnas no identificantes.
-- security_invoker = false (derechos del dueño) es DELIBERADO: es lo que
-- permite a anon leer agregados sin darle SELECT sobre rf_envios.
-- Excluidas: uuid, nombre_conductor, institucion_conductor, lote_numero,
-- observaciones, temperatura_c, nombre_receptor, cargo_receptor.
DROP VIEW IF EXISTS rf_envios_publico;
CREATE VIEW rf_envios_publico WITH (security_invoker = false) AS
SELECT envio_id, origen_id, destino_id, isotopo_id, isotopo_texto,
       actividad_mbq, actividad_ref_dt, salida_dt, llegada_dt,
       condicion_embalaje, estado, created_at
FROM rf_envios;
GRANT SELECT ON rf_envios_publico TO anon, authenticated;

-- ── 3. Consulta pública: código RF + lote como SEGUNDO FACTOR ─
-- El lote es obligatorio a propósito. Con solo 8 hex (4.3e9) el endpoint
-- sería una superficie de scraping enumerable; exigir además el lote lo
-- convierte en algo que solo puede responder quien recibió el paquete.
-- Omite nombre_conductor, observaciones, temperatura_c e institucion_conductor.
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
      LEFT JOIN rf_isotopes      i ON i.isotope_id     = e.isotopo_id
     WHERE e.uuid::text LIKE v_pref || '%'
       AND e.lote_numero = v_lote
     LIMIT 1;
END; $$;
REVOKE ALL ON FUNCTION rf_consultar_envio(TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rf_consultar_envio(TEXT, TEXT) TO anon, authenticated;

-- ── 4. Guardia anti-duplicado para el conductor ──────────────
-- anon no puede leer rf_envios, así que sin esta RPC el conductor no tiene
-- forma de saber si ya registró la entrega. El doble registro es el error
-- más probable en terreno.
CREATE OR REPLACE FUNCTION rf_existe_envio(p_lote TEXT, p_destino_id INT)
RETURNS BOOLEAN LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
    SELECT EXISTS (
        SELECT 1 FROM rf_envios
         WHERE lote_numero = p_lote AND destino_id = p_destino_id
           AND llegada_dt >= NOW() - INTERVAL '24 hours'
    );
$$;
REVOKE ALL ON FUNCTION rf_existe_envio(TEXT, INT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rf_existe_envio(TEXT, INT) TO anon, authenticated;

COMMIT;
```

### `Database/seed_isotopes_cchen.sql`

```sql
-- CCHEN produce exactamente 3 radiofármacos. Se DESACTIVA, no se borra:
-- los envíos históricos referencian estos isotope_id por FK y
-- load_isotopes() ya filtra activo == True.
UPDATE rf_isotopes SET activo = FALSE
 WHERE symbol NOT IN ('Tc-99m', 'I-131', 'F-18');
-- ↑ desactiva también la fila 'Otro' del catálogo, lo que elimina el
--   "Otro" DUPLICADO del selectbox (el formulario aporta su centinela).
UPDATE rf_isotopes SET activo = TRUE
 WHERE symbol IN ('Tc-99m', 'I-131', 'F-18');

-- Colores alineados a la paleta (mismo color en mapa, gráficos y tarjetas).
UPDATE rf_isotopes SET color_hex='#0F69B4', vida_media_h=6.02  WHERE symbol='Tc-99m';
UPDATE rf_isotopes SET color_hex='#0F766E', vida_media_h=192.0 WHERE symbol='I-131';
UPDATE rf_isotopes SET color_hex='#C88A04', vida_media_h=1.83  WHERE symbol='F-18';
```

### `data_loader.py` — agregar

```python
@st.cache_data(ttl=300, show_spinner=False)
def load_envios_publico() -> pd.DataFrame:
    """Envíos sin datos identificantes, legibles con la anon key."""
    try:
        return _fetch("rf_envios_publico", "llegada_dt")
    except Exception as e:
        _log.warning("Error cargando rf_envios_publico: %s", e)
        return pd.DataFrame()


def consultar_envio(codigo: str, lote: str) -> dict | None:
    """Consulta pública. Exige código + lote. None si no hay coincidencia."""
    cli = _client()
    if cli is None:
        raise RuntimeError("Supabase no disponible.")
    resp = cli.rpc("rf_consultar_envio",
                   {"p_codigo": codigo, "p_lote": lote}).execute()
    filas = list(resp.data or [])
    return filas[0] if filas else None


def existe_envio_reciente(lote: str, destino_id: int) -> bool:
    """¿Ya se registró este lote a este destino en las últimas 24 h?

    Degrada a False ante cualquier error: esta guardia NUNCA debe impedirle
    a un conductor registrar una entrega.
    """
    cli = _client()
    if cli is None:
        return False
    try:
        resp = cli.rpc("rf_existe_envio",
                       {"p_lote": lote, "p_destino_id": int(destino_id)}).execute()
        return bool(resp.data)
    except Exception as e:
        _log.warning("Chequeo de duplicado falló: %s", e)
        return False
```

Además: mover `_prep` de `admin.py` a `data_loader.prep_envios()` y **copiar internamente** — hoy muta su argumento y solo lo salva por accidente el `.copy()` del caller.

`insert_envio` no cambia: recibe un dict, basta con que el formulario mande los dos campos nuevos.

**Si no hay acceso al proyecto Supabase correcto:** dejar los `.sql` escritos, avisar que quedaron sin aplicar, y que `consulta.py`/`publico.py` degraden con `st.info("Consulta pública no habilitada todavía.")` ante error de permisos/`42883` — el contrato del módulo ya dice que las lecturas no lanzan.

**Aceptación T8:** exactamente 3 isótopos activos; `SELECT * FROM rf_envios_publico LIMIT 1` con anon key funciona y no trae `nombre_conductor` ni `lote_numero`; `rf_consultar_envio('RF-xxxxxxxx','LOTE')` devuelve 1 fila y con lote incorrecto devuelve 0. Correr `get_advisors` y anotar lo que marque de la vista (esperable: aviso por `security_invoker`; excepción revisada y documentada).

---

## T9 — Navegación

### `nav.py` — registro puro, sin importar streamlit

```python
GRUPO_PUBLICO = "Conductores"
GRUPO_ADMIN   = "Administración"

# nombre -> (modulo, slug, grupo, layout, icono)
SECTIONS = {
    "Registrar entrega": ("form_conductor", "registrar", GRUPO_PUBLICO, "centered", ":material/local_shipping:"),
    "Consultar entrega": ("consulta",       "consulta",  GRUPO_PUBLICO, "centered", ":material/search:"),
    "Distribución":      ("publico",        "panel",     GRUPO_PUBLICO, "wide",     ":material/public:"),
    "Panel":             ("admin_panel",    "admin",     GRUPO_ADMIN,   "wide",     ":material/monitoring:"),
    "Gestión":           ("admin_gestion",  "gestion",   GRUPO_ADMIN,   "wide",     ":material/domain:"),
}
DEFAULT_SECTION = "Registrar entrega"
ACCESO_SLUG = "admin"    # ← IGUAL al slug de "Panel". Cargante; ver abajo.

def nav_groups(is_admin: bool) -> list[tuple[str, list[str]]]
def slug(name), layout_for(name), group_of(name), icon_for(name)
```

### `app.py`

```python
def _make_page_fn(name: str):
    """FACTORY — nunca una lambda en un loop: st.Page identifica páginas por
    identidad del callable, y los closures del loop capturarían el último name."""
    def _page() -> None:
        st.set_page_config(layout=nav.layout_for(name))   # aditivo, por página
        _RENDER[name]()
    return _page

def _make_acceso_fn():
    def _page() -> None:
        st.set_page_config(layout="centered")
        require_admin_login()        # dibuja el gate; hace st.rerun() al autenticar
    return _page

_is_admin = is_admin_logged_in()
_nav: dict[str, list] = {}
for grupo, nombres in nav.nav_groups(_is_admin):
    _nav[grupo] = [
        st.Page(_make_page_fn(n), title=n, url_path=nav.slug(n),
                icon=nav.icon_for(n), default=(n == nav.DEFAULT_SECTION))
        for n in nombres
    ]
if not _is_admin:
    _nav[nav.GRUPO_ADMIN] = [st.Page(_make_acceso_fn(), title="Acceso",
                                     url_path=nav.ACCESO_SLUG, icon=":material/lock:")]

st.navigation(_nav, position="top").run()
```

Tres decisiones deliberadas:

1. **Nav condicional, no gate dentro de cada página.** Un conductor sin sesión no debe ver dos pestañas de administración; el grupo admin colapsa a una sola entrada "Acceso".
2. **`ACCESO_SLUG == slug("Panel") == "admin"`.** Por esto el rerun del login no te devuelve al formulario: el hash de página se calcula como `calc_md5(url_path)`, así que mismo `url_path` → mismo hash → tras autenticar, la misma URL resuelve sola a la página admin real en vez de un *page not found*. **Agregar test invariante**, porque es no obvio y un cambio descuidado de slug lo rompe.
3. **`layout` se fija en la factory en cada página, desde el registro.** Nunca confiar en el `set_page_config` de nivel superior, o el layout se queda pegado del último visitado. Test: todo `SECTIONS` tiene layout en `{"centered","wide"}`.

**Compatibilidad de marcadores:** el QR impreso que escanean los conductores apunta a `/`, que sigue siendo la página por defecto → **no hay que reimprimir QR**. Para marcadores `?view=admin`, un shim dentro de la página por defecto: `if st.query_params.get("view")=="admin": st.query_params.clear(); st.switch_page(_pagina_admin)` (`st.switch_page` no puede correr antes de `st.navigation`, por eso va dentro del callable).

El chip de sesión + `admin_logout` se renderiza **dentro** de cada callable admin, no antes de `st.navigation`, para que el orden de elementos funcione en `AppTest`.

Retoques cosméticos en `auth.py` — **la lógica de credenciales no se toca**: `#003B6F` (`auth.py:69`) → `NAVY`; `use_container_width` (`auth.py:78`) → `width="stretch"`; el markup del gate se mueve a `ui/components`.

**Aceptación T9:** nav superior con los grupos correctos; `/registrar` es la default; sin sesión el grupo admin es solo "Acceso"; **tras el login se cae en el Panel, no en el formulario**; sin sidebar ni páginas fantasma; navegar entre `/registrar` y `/panel` cambia el ancho correctamente en ambos sentidos.

---

## T10 — `views/form_conductor.py`

Contexto de uso: conductor en el andén de carga de un hospital, en el teléfono, una mano ocupada, mala señal.

Todo el cuerpo va dentro de:

```python
with st.container(key="rf_movil", width=520):
    ...
```

`width=520` es nativo y degrada al ancho del padre en un teléfono de 360 px. La única regla de centrado: `.st-key-rf_movil{margin-inline:auto}`. **Nada de `.block-container{max-width:…!important}`** — es justamente lo que hoy se filtra a la vista admin y no se puede desactivar por página. Los targets táctiles cuelgan de la key, así que es estructuralmente imposible que afecten a los dashboards:

```css
.st-key-rf_movil [data-testid="stTextInput"] input,
.st-key-rf_movil [data-testid="stNumberInput"] input,
.st-key-rf_movil [data-baseweb="select"] > div { min-height:54px; font-size:1.05rem }
.st-key-rf_movil [data-testid="stBaseButton-primary"] { min-height:58px; font-size:1.1rem }
```

**Cambios, de mayor a menor impacto:**

1. **3 pasos → 2.** El paso 1 existe hoy solo para dos campos **opcionales** (nombre e institución del conductor). Pasa a un chip arriba — *"Registra: Juan Pérez · CCHEN"* — editable en un `st.popover`. Ya se recuerda entre entregas en `rf_conductor_nombre`/`rf_conductor_inst`: **conservar** eso y que `_reset_form()` siga preservando esas dos claves.
2. **Radiofármaco obligatorio, en 3 opciones grandes.** Reemplazar el selectbox de 11 por `st.segmented_control("Radiofármaco *", options=[*PRODUCTOS_CCHEN, "Otro"], selection_mode="single", width="stretch")`, con la vida media como `help` y el color de `COLOR_PRODUCTO`. Si es "Otro" → `text_input` para `isotopo_texto`. Esto también borra el bloque CSS `stRadio … :has(input:checked)`.
   *El label→id sigue resolviéndose con `dl.opciones_isotopos()`; no armar el mapa a mano.*
3. **Quién recibe (nuevo).** `nombre_receptor` + `cargo_receptor` en el paso 2.
4. **Actividad estimada a la llegada, en vivo.** Con actividad + hora de referencia, mostrar *"≈ X MBq estimados al llegar"* vía `domain.actividad_decaida` con la `vida_media_h` del producto. Conservar la conversión a mCi que ya existe (`actividad_mbq/37`).
5. **Guardia anti-duplicado.** Antes de insertar, `dl.existe_envio_reciente(lote, destino_id)`; si `True`, advertir y exigir un checkbox de confirmación. **Nunca bloquear** si la RPC falla.
6. **Reintentar sin perder lo escrito.** Guardar el payload en `st.session_state["rf_payload_pendiente"]` y ofrecer **Reintentar** (hoy un insert fallido solo muestra `st.error`).
7. **Rutas con varias paradas.** En la confirmación, un botón **"Siguiente parada"** que conserva producto y lote y solo pide destino. Y listar **las entregas de esta sesión** (acumular en `st.session_state["rf_entregas_sesion"]`) para que el conductor verifique qué ya envió.
8. **Lote prellenado** con `CCH-{año}-`.
9. **Se cumple la promesa del comprobante:** la confirmación enlaza a la página de consulta con `st.page_link`, e **indica que además del código hay que tener el número de lote** (es el segundo factor de T8).

**Estructura:** chip de identidad · **Paso 1 Entrega** (destino + agregar institución con `NOMBRES_REGIONES` · producto · lote · expander datos técnicos) · **Paso 2 Recepción** (condición · recibido por: nombre + cargo · temperatura · observaciones · hora de llegada) · **Confirmación** (`ui.recibo()` + link + entregas de la sesión + siguiente parada).

`origen_id` se sigue resolviendo por `es_origen == True` (hoy `form.py:407`).

**Aceptación T10:** entrega completa en 2 pasos deja `nombre_receptor` y `cargo_receptor` poblados; reenviar el mismo lote+destino dispara la advertencia; a 390 px todo es cómodo con el pulgar; **el ancho del formulario no afecta a `/panel`**.

---

## T11 — Admin

### `views/admin_panel.py`

Gate `require_admin_login()`. Datos: `dl.load_envios()` → `dl.prep_envios()` → `dl.merge_envios_display()` → `domain.agregar_metricas_envio()`.

- **Selector de período global** (30 / 90 días / año / personalizado) que gobierna **todas** las secciones + filtro por producto (`st.segmented_control`). Hoy los KPIs están fijos en 30 días y no hay comparación.
- **KPIs con delta vs. período anterior** (`domain.resumen_periodo`): Entregas · **Actividad total GBq** · **Tiempo mediano de tránsito** · **Cobertura n/16**.
  → **Eliminar el KPI "Radiofarmacos"**: con 3 productos de techo no informa nada.
- **Cobertura territorial:** `mapa_instituciones` + `mapa_cobertura` + **lista explícita de regiones sin entregas** en el período.
- **Tránsito y decaimiento:** `box_por_producto` del tránsito · dispersión tránsito vs `pct_restante` · tabla de peores casos.
- **Actividad entregada:** GBq por mes y producto · por hospital (`bar_h`).
- **Últimas entregas:** el feed actual con la paleta nueva. **Arreglar el bug**: hoy `_section_feed` hace `recent["symbol"] = recent["radiofarmaco"]` y luego lee `row.get('symbol')`, sombreando la columna `symbol` que trae `merge_envios_display`. Usar `radiofarmaco` directo y borrar la reasignación.
- **Registro completo:** tabla filtrable (`width="stretch"`, `hide_index=True`) + `ui.export.download_row` (CSV **+ Excel**) + popover de cambio de estado (conservar `dl.update_envio_estado`).
- **Calidad de datos:** % de envíos sin radiofármaco, sin actividad, sin `salida_dt`; instituciones sin coordenadas. Sin esto el admin no puede saber si los números son confiables.

### `views/admin_gestion.py`

Sale de `_section_pendientes` (`pages/admin.py:451-516`), con tres mejoras:

- **Rechazar** además de Aprobar (hoy una propuesta errónea queda para siempre en la cola).
- **Aviso de nombre duplicado** al revisar (hoy nada impide acumular tres "H. San Juan de Dios"). Comparar normalizado: minúsculas, sin tildes.
- **lat/lon prellenadas** con `centroide_region(codregion)`.
- Catálogo de isótopos: conservar el alta, `color_picker` por defecto en `BLUE`.

**Aceptación T11:** mover el período recalcula KPIs, mapas y gráficos; el choropleth **pinta**; aprobar una institución llega con lat/lon precargada según región.

---

## T12 — Páginas públicas

### `views/consulta.py`

`page_header("Consultar una entrega", "Ingresa el código del comprobante y el número de lote")`. Dos inputs — código (normalizado con `domain.normalizar_codigo_rf`, acepta con o sin `RF-`) y **lote** — y `dl.consultar_envio(codigo, lote)`.

Resultado: **línea de tiempo de trazabilidad** — Salida de CCHEN → Llegada a destino — con tiempo de tránsito (`horas_transito`), actividad al despacho vs. **estimada a la llegada** con % restante (`actividad_decaida`), condición del embalaje y estado (`ui.estado_badge`). Estados vacío / "no encontrado" explícitos: aclarar que el código son los 8 caracteres del comprobante **y** que el lote debe coincidir.

### `views/publico.py`

`page_header("Distribución de radiofármacos", "Centro Chileno de Energía Nuclear")`. Fuente: `dl.load_envios_publico()` (anon).

- **KPIs:** entregas del período · actividad total **GBq** · instituciones atendidas · **cobertura n/16 regiones**
- **Mapa:** `mapa_instituciones` + `mapa_cobertura` en `st.tabs`
- **Por producto:** donut de los 3 + tendencia mensual (`area_ts`)
- **Tiempo medio de tránsito por región** (`bar_h`)
- **Tabla agregada por institución** + `download_row` (CSV + Excel)
- Selector de período simple (año / últimos 12 meses / todo)

**Sin nombres de conductores, sin lotes, sin observaciones** — lo garantiza la vista `rf_envios_publico`, que no expone esas columnas. **No** agregar joins que las traigan por otra vía.

**Aceptación T12:** en ventana privada **sin sesión**, `/panel` carga KPIs, mapa y cobertura; `/consulta` con código+lote correctos devuelve la línea de tiempo, con lote incorrecto un "no encontrado" limpio. Revisar tabla y archivos descargados: **ningún** nombre de conductor ni número de lote.

---

## T13 — Cierre

- **Borrar `.streamlit/secrets.toml`** — Streamlit **no lo lee** (§2.4) y es un archivo con forma de credenciales en una carpeta sincronizada por Dropbox. Conservar `secrets.toml.example`.
- Actualizar `Database/README_db.md`: orden de aplicación, los 3 productos, la vista y las RPC nuevas con su justificación.
- Agregar a `README`/`CLAUDE.md`: **nunca crear un directorio llamado `pages/`** en la raíz de esta app, y por qué.
- `static/fonts/README.md`: procedencia de gobCL (copiadas de `cchen-gestion-id`), fuente institucional del Gobierno de Chile.
- `assets/geo/README.md`: la receta de mapshaper.
- Opcional: `tests/test_app_smoke.py` con `AppTest`.

---

## Verificación final

**Tests** — desde `Radiofarmacia/`: `python -m pytest tests/ -q`. Los 8 previos + los nuevos.

**Base de datos** — MCP apuntando a **`uhoeftavcvuzcqhukshi`** (no al del observatorio): las 2 columnas nuevas; `rf_envios_publico` sin `nombre_conductor` ni `lote_numero`; las 2 RPC ejecutan como `anon`; 3 isótopos activos. `get_advisors` y anotar.

**App** — `streamlit run app.py --server.port 8502`:

1. **Conductor:** entrega en 2 pasos → comprobante. Reenviar mismo lote+destino → guardia de duplicado.
2. **Consulta:** código + lote → línea de tiempo con tránsito y actividad decaída. Lote incorrecto → "no encontrado".
3. **Público:** `/panel` en ventana privada sin sesión → carga. Verificar que descargas y tabla no traen conductores ni lotes.
4. **Admin:** login → **cae en el Panel**; el período recalcula todo; el choropleth **pinta**; institución con lat/lon precargada.
5. **Móvil:** DevTools 390 px → `/registrar` angosto y táctil; volver a `/panel` y confirmar que sigue ancho.
6. **Limpieza:**
   - **Cero cajas amarillas de warning sobre los gráficos** (es el síntoma de `width=` en `plotly_chart`).
   - `grep -rn "mapbox\|fonts.googleapis\|baseButton-" --include=*.py .` sin resultados.
   - `grep -rn "use_container_width" --include=*.py .` → solo donde el elemento aún lo acepte sin deprecación; nunca en `plotly_chart`.
   - `python -c "from pathlib import Path; assert not Path('pages').exists()"`.
   - Sin warnings de deprecación de plotly en consola.

**No commitear ni pushear.** Entregar resumen de archivos tocados y pendientes.
```

---

## Apéndice — bugs preexistentes a corregir de paso

| Archivo | Problema |
|---|---|
| `pages/admin.py::_prep()` | Muta su argumento (`df[col] = …`); solo lo salva el `.copy()` del caller. Copiar adentro (pasa a `data_loader.prep_envios`). |
| `pages/admin.py::_section_stats` | Pone `title=` de plotly **y** llama `_section()` arriba → título duplicado. |
| `pages/admin.py::_section_feed` | `recent["symbol"] = recent["radiofarmaco"]` sombrea la columna `symbol` de `merge_envios_display`. |
| `components/chile_map.py` | Las rutas se dibujan **encima** de los marcadores; solo lo disimula el alpha bajo. |
| `pages/form.py` | Dos opciones "Otro" en el selectbox (fila del catálogo + centinela del formulario). Lo resuelve `seed_isotopes_cchen.sql`. |
| Ambas páginas | `LOGO_PATH = assets/logo.png` nunca existió: `assets/` está vacío. |
| `components/mobile_css.py` | `VIEWPORT_META` es código muerto (Streamlit ya emite el meta viewport) **y** un anti-patrón de accesibilidad: `user-scalable=no` bloquea el pinch-zoom. Se borra con el archivo. |
