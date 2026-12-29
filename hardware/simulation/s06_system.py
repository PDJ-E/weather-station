"""Whole-assembly checks: clamp slip, screws, vibration, heat and the mast itself."""
from common import *
from scipy.linalg import eigh

L, A = load("loads"), load("arm"); P = L["parts"]; out = {}
g, s, a = P["rain_gauge"], P["radiation_shield"], P["mast_clamp_and_arm"]

# 1. clamp grip: two halves, two bolts on each side
MU = 0.30                                              # ASA on painted or galvanised steel, assumed
r = D_MAST / 2000
W = (g["mass_kg"] + s["mass_kg"] + a["mass_kg"] + 0.11 + STEEL_AT_HUB_KG) * G
slip = {}
for label, pre in (("fresh, 400 N per bolt", 400), ("half lost to creep, 200 N per bolt", 200)):
    N = 4 * pre                                        # squeezing force between the halves
    cap = 2 * MU * N * r                               # lower bound (contact at one line per half)
    slip[label] = {"torque_capacity_Nm": cap, "vertical_FS": 2 * MU * N / W,
                   **{k: cap / c["mast_torque_Nm"] for k, c in L["cases"].items()}}
    # torque grows with the square of the wind
    vmax = np.sqrt(cap / L["cases"]["gust 100 km/h"]["mast_torque_Nm"]) * 100
    slip[label]["turns_at_kmh"] = vmax
out["clamp_slip_FS"] = slip

# 2. screws: overturning at the hub, taken by the farthest screw (lever = half the PCD + rim)
scr = {}
for k, c in L["cases"].items():
    Mg, Ms = c["gauge_N"] * c["gauge_lever"], c["shield_N"] * c["shield_lever"]
    scr[k] = {"gauge M4 pull N": Mg / (32 + 25 * np.cos(np.pi / 4)) / 2 * 1.5,
              "shield M4 pull N": Ms / (32 + 12.5) + s["mass_kg"] * G / 3}
out["insert_pull"] = {"allowable_N": 250, "note": "M4 brass insert, 4-6 mm long, ASA; low end of published pull-out divided by 2", **scr}

# 3. mast, and vibration of the whole thing: rigid gauge + shield on the arm, the arm on the mast
FREE = 450.0 + 30.0                                    # base of the mast to the middle of the clamp
def mast(wall, L_=FREE, E=200e3, Gs=77e3):
    I = np.pi / 64 * (D_MAST**4 - (D_MAST - 2 * wall)**4)
    EI, GJ = E * I, Gs * 2 * I
    c = np.zeros((6, 6))                               # tip compliance of a cantilever along z
    c[0, 0] = c[1, 1] = L_**3 / (3 * EI); c[2, 2] = L_ / (E * np.pi * (D_MAST - wall) * wall)
    c[3, 3] = c[4, 4] = L_ / EI; c[5, 5] = L_ / GJ
    c[0, 4] = c[4, 0] = L_**2 / (2 * EI); c[1, 3] = c[3, 1] = -L_**2 / (2 * EI)
    return I, c

for wall in (2.0, 1.0):
    I, c = mast(wall); w = L["cases"]["gust 200 km/h"]
    top = 950.0                                        # full mast height above the base
    Mb = w["side_total_N"] * FREE + 1.1 * q(200 / 3.6) * D_MAST * top**2 / 2
    tau = w["mast_torque_Nm"] * 1000 * D_MAST / 2 / (2 * I); sb = np.hypot(Mb, W * R_ARM) * D_MAST / 2 / I
    vm = np.sqrt(sb**2 + 3 * tau**2)
    out[f"mast, wall {wall} mm, gust 200 km/h"] = {"von_mises_MPa": vm, "FS on 210 MPa": 210 / vm,
        "sway_mm": w["side_total_N"] * c[1, 1], "twist_deg": np.degrees(w["mast_torque_Nm"] * 1000 * c[5, 5])}

C = np.array(A["hub_compliance"]); C = (C + C.T) / 2
z0 = (Z_HUB_TOP + Z_HUB_BOT) / 2
off = np.array([R_ARM, 0, z0 - 30])                    # hub seen from the clamp
S = np.array([[0, -off[2], off[1]], [off[2], 0, -off[0]], [-off[1], off[0], 0]])
T = np.eye(6); T[:3, 3:] = -S                          # rigid arm: hub motion from clamp motion
M = np.zeros((6, 6))
def add(m, c, size):
    s_ = np.array([[0, -c[2], c[1]], [c[2], 0, -c[0]], [-c[1], c[0], 0]])
    d, h = size; It = m * (d * d / 16 + h * h / 12) * 1.5; Iz = m * d * d / 8 * 1.5   # hollow parts
    M[:3, :3] += m * np.eye(3); M[:3, 3:] += -m * s_; M[3:, :3] += m * s_
    M[3:, 3:] += np.diag([It, It, Iz]) - m * s_ @ s_
t = 1e-3                                               # kg -> tonne
add((g["mass_kg"] + .04) * t, np.array(g["com"]) - [R_ARM, 0, z0], (164, 170))
add((s["mass_kg"] + .04) * t, np.array(s["com"]) - [R_ARM, 0, z0], (140, 146))
add(a["mass_kg"] * 0.35 * t, np.zeros(3), (64, 37))
D_G, ST, ZETA, CL = 0.164, 0.2, 0.02, 0.15             # rain gauge width, Strouhal, damping, lift (short body)
vib = {}
for name, Ct in (("arm only", C), ("arm + mast 2 mm", C + T @ mast(2.0)[1] @ T.T), ("arm + mast 1 mm", C + T @ mast(1.0)[1] @ T.T)):
    f = np.sqrt(eigh(np.linalg.inv(Ct), M, eigvals_only=True)) / (2 * np.pi)
    r_ = {"Hz": f[:3].tolist(), "wind_that_can_excite_it_kmh": (f[:3] * D_G / ST * 3.6).tolist()}
    v = f[0] * D_G / ST
    F = 0.5 * RHO_AIR * v**2 * g["area_y"] * 1e-6 * CL / (2 * ZETA)          # resonant equivalent static force
    r_["resonant_force_N"], r_["amplitude_mm"] = F, F * Ct[1, 1]
    r_["accel_g"] = F * Ct[1, 1] * 1e-3 * (2 * np.pi * f[0])**2 / G
    vib[name] = r_
out["vibration"] = vib

# 5. heat: ASA stack clamped by three M3 steel rods
Ls = 139.1                                             # nut to nut, mm (z 4.0 to 143.1)
Er, Ar = 193e3, 5.03; Ea, Aa = E_Z * 0.7, 3 * np.pi / 4 * (10**2 - 3.4**2) / 3   # one spacer column per rod
ks, kr = Ea * Aa / Ls, Er * Ar / Ls
heat = {}
for dT in (20, 35):                                    # above the temperature at assembly
    free = (CTE_ASA - CTE_STEEL) * dT * Ls
    F = free / (1 / ks + 1 / kr)
    heat[f"+{dT} K"] = {"free_growth_mm": free, "rod_force_N": F, "column_stress_MPa": F / Aa,
                        "nut_bearing_MPa": F / (np.pi / 4 * (5.5**2 * 1.1 - 3.4**2))}
heat["-10 K (night), slack mm"] = (CTE_ASA - CTE_STEEL) * 10 * Ls
out["rods_heat"] = heat
print(json.dumps(out, indent=1, default=lambda v: round(float(v), 3)))
save("system", out)
