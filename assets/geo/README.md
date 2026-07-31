# GeoJSON regional de Chile

Fuente: `fcortes/Chile-GeoJSON`, archivo `Regional.geojson`.

Receta reproducible:

```bash
curl -fsSL https://raw.githubusercontent.com/fcortes/Chile-GeoJSON/master/Regional.geojson -o /tmp/rf_chile_regional.geojson
npx --yes mapshaper /tmp/rf_chile_regional.geojson -simplify 4% keep-shapes \
  -filter-fields codregion,Region \
  -o format=geojson precision=0.001 assets/geo/chile_regiones.geojson
```

El mapa une por `properties.codregion` (CUT 1–16), no por nombres regionales. La simplificación evita enviar el GeoJSON original de 1,45 MB en cada render de Plotly.
