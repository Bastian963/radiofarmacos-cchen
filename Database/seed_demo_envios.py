"""
Inserta ~60 envíos simulados en rf_envios para demo del dashboard admin.
Ejecutar una sola vez: python Database/seed_demo_envios.py
"""
import random
import datetime
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import toml
from supabase import create_client

secrets = toml.load(os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                  ".streamlit", "secrets.toml"))
url = secrets["supabase"]["url"]
key = secrets["supabase"]["service_role_key"]
sb = create_client(url, key)

# ── Catálogos ──────────────────────────────────────────────────────────────────
# isotopo_id → (symbol, actividad_tipica_MBq, peso_relativo)
ISOTOPES = [
    (1,  "I-131",  3700, 30),   # el más frecuente
    (2,  "Tc-99m", 7400, 25),
    (3,  "Lu-177", 7400, 15),
    (4,  "Ga-68",   185, 10),
    (5,  "F-18",    370,  8),
    (6,  "Sm-153", 3700,  5),
    (7,  "Y-90",   3700,  4),
    (9,  "In-111",  185,  3),
]

# destino_id → (region, distancia_h) — excluye CCHEN (id=1, es_origen)
DESTINOS = [
    (2,  "RM",       0.3),
    (3,  "RM",       0.4),
    (4,  "RM",       0.5),
    (5,  "RM",       0.5),
    (6,  "RM",       0.6),
    (7,  "RM",       0.7),
    (8,  "RM",       0.4),
    (9,  "RM",       0.5),
    (10, "RM",       0.4),
    (11, "Valparaíso", 1.5),
    (12, "Valparaíso", 1.5),
    (13, "Biobío",   4.5),
    (14, "La Araucanía", 6.0),
    (15, "Los Ríos", 7.5),
    (16, "Los Lagos", 9.0),
    (17, "Antofagasta", 2.0),
    (18, "Arica",    3.5),
]

CONDUCTORES = [
    ("Carlos Muñoz",       "H. San Juan"),
    ("Pedro Rojas",        "H. del Salvador"),
    ("Ana González",       "Clínica Las Condes"),
    ("Juan Fernández",     "H. Barros Luco"),
    ("Luis Herrera",       "H. Van Buren"),
    ("María Soto",         "H. Regional Concepción"),
    ("Roberto Díaz",       "H. Temuco"),
    ("Claudia Morales",    "H. DIPRECA"),
    ("Felipe Castro",      "Clínica Santa María"),
    ("Marcela Vega",       "H. Puerto Montt"),
]

CONDICIONES = ["ok"] * 12 + ["revisar"] * 2 + ["danado"] * 1
ESTADOS     = ["entregado"] * 14 + ["incidente"] * 1

LOTES_PREFIJOS = ["CAP", "LOT", "ENV", "RF"]

today = datetime.date.today()
TZ = datetime.timezone(datetime.timedelta(hours=-3))  # Chile approx.

records = []
random.seed(42)

for day_offset in range(45, 0, -1):
    fecha = today - datetime.timedelta(days=day_offset)
    # entre 0 y 4 envíos por día, más frecuente en días hábiles
    weekday = fecha.weekday()
    n = random.choices([0, 1, 2, 3, 4],
                       weights=[5 if weekday >= 5 else 2, 10, 15, 10, 5])[0]

    for _ in range(n):
        iso_id, iso_sym, act_base, _ = random.choices(
            ISOTOPES, weights=[x[3] for x in ISOTOPES])[0]
        dest_id, region, dist_h = random.choice(DESTINOS)
        conductor, inst_cond = random.choice(CONDUCTORES)

        # Hora de salida: 6–10 AM
        salida_h = random.randint(6, 10)
        salida_m = random.randint(0, 59)
        salida_dt = datetime.datetime(fecha.year, fecha.month, fecha.day,
                                      salida_h, salida_m, tzinfo=TZ)

        # Llegada = salida + distancia + algo de tráfico
        llegada_dt = salida_dt + datetime.timedelta(
            hours=dist_h + random.uniform(0, dist_h * 0.4))

        # Actividad con ±20% variación
        act_mbq = round(act_base * random.uniform(0.8, 1.2), 1)

        # Fecha de referencia: 2–8 horas antes de salida
        ref_dt = salida_dt - datetime.timedelta(hours=random.uniform(2, 8))

        lote = f"{random.choice(LOTES_PREFIJOS)}-{fecha.year % 100}{fecha.month:02d}-{random.randint(100,999)}"

        records.append({
            "nombre_conductor":     conductor,
            "institucion_conductor": inst_cond,
            "origen_id":            1,   # CCHEN La Reina
            "destino_id":           dest_id,
            "isotopo_id":           iso_id,
            "lote_numero":          lote,
            "actividad_mbq":        act_mbq,
            "actividad_ref_dt":     ref_dt.isoformat(),
            "salida_dt":            salida_dt.isoformat(),
            "llegada_dt":           llegada_dt.isoformat(),
            "condicion_embalaje":   random.choice(CONDICIONES),
            "temperatura_c":        round(random.uniform(2, 8), 1),
            "estado":               random.choice(ESTADOS),
            "observaciones":        None,
        })

print(f"Insertando {len(records)} envíos demo...")
resp = sb.table("rf_envios").insert(records).execute()
print(f"✅  {len(resp.data)} registros insertados.")
