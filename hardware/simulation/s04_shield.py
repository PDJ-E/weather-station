"""Radiation shield: top plate hanging from three M4 screws, and one wing plate in the wind."""
from common import *
from fea import *

L = load("loads"); s = L["parts"]["radiation_shield"]; out = {}
P = Part(mesh_solid("radiation_shield", 1, 3.5, 1.0)); mp = P.m.p[:, P.m.facets].mean(axis=1)
hub = P.facets(lambda x: (np.abs(x[2] - 145.7) < .02) & (np.hypot(x[0], x[1]) < 32))
seat = P.facets(lambda x: np.any([(np.hypot(x[0] - 25 * np.cos(a), x[1] - 25 * np.sin(a)) < 4.3) & (x[2] < 142) & (x[2] > 140.6)
                                  for a in np.radians([60, 180, 300])], axis=0))
rods = [(40 * np.cos(a), 40 * np.sin(a)) for a in np.radians([0, 120, 240])]
zlow = 145.7 - 16.29
sp = P.facets(lambda x: np.any([(np.hypot(x[0] - a, x[1] - b) < 5.05) for a, b in rods], axis=0) & (x[2] < 131))
print("seat facets", len(seat), "spacer facets", len(sp), "z", np.unique(mp[2, sp].round(2))[:4])
W = (s["mass_kg"] + 0.06) * G; c = (0, 0, float(np.median(mp[2, sp])))
for bc, sets in (("on screw seats only", [seat]), ("seats + hub contact", [seat, hub])):
    P.fix(*sets)
    ign = lambda x: np.any([(np.hypot(x[0] - 25 * np.cos(a), x[1] - 25 * np.sin(a)) < 2.4) for a in np.radians([60, 180, 300])], axis=0)
    u = P.solve(P.force(sp, F=(0, 0, -W), at=c)); out[f"plate A, weight, {bc}"] = P.report(u, ign)[0]
    for name, k in L["cases"].items():
        F = k["shield_N"]; lev = c[2] - (145.7 - k["shield_lever"])
        worst = None
        for a in np.radians([0, 30, 60, 90, 180, 270]):
            d = np.array([np.cos(a), np.sin(a), 0]); M = np.cross([0, 0, -lev], F * d)
            u = P.solve(P.force(sp, F=F * d + [0, 0, -W], M=M, at=c)); r, ut = P.report(u, ign)
            if worst is None or r["safety"] < worst["safety"]:
                worst = r; worst["wind_deg"] = float(np.degrees(a)); keep = ut
        out[f"plate A, {name}, {bc}"] = worst
# plate C: wind pressure on the windward half of the wing
P = Part(mesh_solid("radiation_shield", 3, 3.5, 0.8)); mp = P.m.p[:, P.m.facets].mean(axis=1)
P.fix(P.facets(lambda x: np.any([(np.hypot(x[0] - a, x[1] - b) < 5.05) for a, b in rods], axis=0)))
top = mp[2].max(); wing = P.facets(lambda x: (np.hypot(x[0], x[1]) > 47) & (x[0] < 0) & (x[2] < 80))
for name, k in L["cases"].items():
    u = P.solve(P.pressure(wing, 1.5 * k["q_MPa"])); out[f"plate C, {name}"] = P.report(u)[0]
P2 = P.facets(lambda x: (np.hypot(x[0], x[1]) > 64) & (x[0] > 0) & (np.abs(x[1]) < 12))
u = P.solve(P.force(P2, F=(0, 0, -20.0), at=(65, 0, 57))); out["plate C, 20 N push on the rim (handling)"] = P.report(u)[0]
for k, v in out.items():
    print(f"{k:52s} s1 {v['max_principal']:5.2f}  layers {v['across_layers']:5.2f}  safety {v['safety']:6.1f}  move {v['disp_max']:.2f}  at {v['at']}")
save("shield", out)
