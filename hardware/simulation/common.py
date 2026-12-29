"""Shared inputs for the outdoor-assembly checks (units: mm, N, MPa, tonne/mm3 unless noted)."""
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parent
GEO, OUT = ROOT / "geometry", ROOT / "results"
OUT.mkdir(exist_ok=True)

# --- Polymaker PolyLite ASA -------------------------------------------------
# Published values differ between the product page and TDS V5.4; the lower one is used.
E_XY, E_Z, NU = 2379.0, 1965.0, 0.38          # MPa
S_XY, S_Z = 38.6, 30.0                        # tensile strength, MPa, 23 C, 100 % infill
RHO = 1.07e-9                                 # t/mm3 (1.07 g/cm3)
CTE_ASA, CTE_STEEL = 95e-6, 17e-6             # 1/K (ASA: typical value, not in the TDS)
K_TEMP = 0.75                                 # strength left on a hot part (~60 C), assumed
K_LAYER = 0.70                                # Z strength with Pedro's 10-35 % fan vs TDS, assumed
K_INFILL = 1.6                                # stress increase: 5 walls + 40 % gyroid vs solid model
# Bolt preload never goes away: keep it under ~30 % of the cold strength of solid plastic (creep).
CREEP_XY, CREEP_Z = 0.30 * S_XY, 0.30 * S_Z * K_LAYER
ALLOW_XY = S_XY * K_TEMP / K_INFILL           # MPa, already includes heat and infill
ALLOW_Z = S_Z * K_TEMP * K_LAYER / K_INFILL

# --- Site and assembly ------------------------------------------------------
G = 9.81
RHO_AIR = 1.18                                # kg/m3
CD = 1.1                                      # cylinder/bluff body, upper value
WIND = {"gust 100 km/h": 100 / 3.6, "gust 150 km/h": 150 / 3.6,
        "gust 200 km/h": 200 / 3.6}          # gust speeds, m/s
R_ARM = 220.0                                 # mast axis to hub axis
Z_HUB_BOT, Z_HUB_TOP = 5.2, 42.268            # clamp bottom = z 0
D_MAST = 29.7
SHIFT = {"radiation_shield": (R_ARM, 0, Z_HUB_BOT - 145.7), "rain_gauge": (R_ARM, 0, Z_HUB_TOP),
         "mast_clamp_and_arm": (0, 0, 0)}
STEEL_AT_HUB_KG = 0.075                       # rods, nuts, screws, pin, bucket water (estimate)


def q(v):
    """Dynamic pressure in MPa for v in m/s."""
    return 0.5 * RHO_AIR * v**2 * 1e-6


def save(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, indent=2, default=float))


def load(name):
    return json.loads((OUT / f"{name}.json").read_text())
