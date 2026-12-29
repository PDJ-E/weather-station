"""Clamp halves: bolt preload (permanent, creep) and wind through the arm socket."""
from common import *
from fea import *

L = load("loads"); PRE = 400.0                     # N per M5, about 0.4 N.m greased or 0.6 N.m dry on stainless
BOLTS = [(y, z) for y in (-21.5, 21.5) for z in (10, 50)]
out = {"preload_N": PRE}


def bolt_faces(P, sign):
    """Faces square to x that carry a nut or a head, near each bolt axis."""
    mp = P.m.p[:, P.m.facets].mean(axis=1); bf = P.m.boundary_facets(); sets = []
    fb = FacetBasis(P.m, P.el, facets=bf, intorder=1); nx = fb.normals.value[0].mean(axis=1)
    for y, z in BOLTS:
        d = np.hypot(mp[1, bf] - y, mp[2, bf] - z)
        ok = bf[(d > 2.7) & (d < 4.9) & (nx * sign > .99)]
        xs = np.round(mp[0, ok], 1); sets.append((ok, xs))
    return sets


def bore(P):
    return P.facets(lambda x: (np.abs(np.hypot(x[0], x[1]) - D_MAST / 2) < .12))


# rear half: heads push it towards +x
P = Part(mesh_solid("mast_clamp_and_arm", 2, 3.0, 1.0)); P.fix(bore(P))
f = 0
for (y, z), (ok, xs) in zip(BOLTS, bolt_faces(P, -1)):
    v, n = np.unique(xs, return_counts=True); s = ok[xs == v[np.argmax(n)]]
    f = f + P.force(s, F=(PRE, 0, 0), at=(0, y, z))
print("rear seat x", v)
u = P.solve(f); out["rear, preload"] = P.report(u, lambda x: np.hypot(x[0], x[1]) < 15.2)[0]

# front half: nuts pull it towards -x; socket carries the arm
P = Part(mesh_solid("mast_clamp_and_arm", 1, 3.5, 1.0)); P.fix(bore(P)); f = 0
for (y, z), (ok, xs) in zip(BOLTS, bolt_faces(P, 1)):
    v = np.unique(xs); lo = ok[(xs < 9.4) & (xs > 1.5)]
    f = f + P.force(lo, F=(-PRE, 0, 0), at=(5, y, z))
print("front nut face x", v)
ign = lambda x: np.hypot(x[0], x[1]) < 15.2
u = P.solve(f); out["front, preload"] = P.report(u, ign)[0]
walls = P.facets(lambda x: (x[0] > 36) & (x[0] < 75.9) & (np.abs(np.abs(x[1]) - 18.2) < .05))
g, s = L["parts"]["rain_gauge"], L["parts"]["radiation_shield"]
W = (g["mass_kg"] + s["mass_kg"] + L["parts"]["mast_clamp_and_arm"]["mass_kg"] + STEEL_AT_HUB_KG) * G
c = (56, 0, 24)
wt = P.force(walls, F=(0, 0, -W), M=(0, W * (R_ARM - 56), 0), at=c)
u = P.solve(wt); out["front, weight only"] = P.report(u, ign)[0]
for name, k in L["cases"].items():
    Fy = k["side_total_N"]; Mz = k["mast_torque_Nm"] * 1000 - Fy * 56
    Mx = -(k["gauge_N"] * (Z_HUB_TOP - 24 + k["gauge_lever"]) - k["shield_N"] * (24 - Z_HUB_BOT + k["shield_lever"]))
    u = P.solve(f + wt + P.force(walls, F=(0, Fy, 0), M=(Mx, 0, Mz), at=c))
    out[f"front, preload + {name}"], ut = P.report(u, ign)
for k, v in out.items():
    if isinstance(v, dict):
        if "preload" in k:                         # walls and bolt seats print solid, so no infill factor
            v["creep_use"] = max(v["max_principal"] / CREEP_XY, v["across_layers"] / CREEP_Z)
            v["cold_safety"] = min(S_XY / v["max_principal"], S_Z * K_LAYER / max(v["across_layers"], 1e-9))
            print("   creep use %.2f   short-term safety %.1f" % (v["creep_use"], v["cold_safety"]))
        print(f"{k:34s} s1 {v['max_principal']:5.2f}  layers {v['across_layers']:5.2f}  vM {v['von_mises']:5.2f}  safety {v['safety']:5.1f}  move {v['disp_max']:.2f}  at {v['at']}")
save("clamp", out)
