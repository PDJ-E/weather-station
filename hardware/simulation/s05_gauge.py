"""Rain gauge base bolted to the hub, loaded by the wind on the collector."""
from common import *
from fea import *

L = load("loads"); g = L["parts"]["rain_gauge"]; out = {}
P = Part(mesh_solid("rain_gauge", 1, 5.0, 1.4))
scr = [(25 * np.cos(a), 25 * np.sin(a)) for a in np.radians([45, 135, 225, 315])]
hub = P.facets(lambda x: (np.abs(x[2]) < .02) & (np.hypot(x[0], x[1]) < 32))
seat = P.facets(lambda x: np.any([(np.hypot(x[0] - a, x[1] - b) < 4.6) & (np.hypot(x[0] - a, x[1] - b) > 2.3) for a, b in scr], axis=0) & (x[2] > 1) & (x[2] < 9))
lip = P.facets(lambda x: (np.hypot(x[0], x[1]) > 77) & (x[2] > 15.2) & (np.hypot(x[0], x[1]) < 81.5))
print("hub", len(hub), "seat", len(seat), "lip", len(lip))
ign = lambda x: np.any([(np.hypot(x[0] - a, x[1] - b) < 2.6) for a, b in scr], axis=0)
c = (0, 0, 25.0); W = 0.35 * G
for bc, sets in (("seats only", [seat]), ("seats + hub contact", [seat, hub])):
    P.fix(*sets)
    for name, k in L["cases"].items():
        worst = None
        for a in np.radians([0, 45, 90]):
            d = np.array([np.cos(a), np.sin(a), 0]); M = np.cross([0, 0, k["gauge_lever"] - 25], k["gauge_N"] * d)
            r = P.report(P.solve(P.force(lip, F=k["gauge_N"] * d + [0, 0, -W], M=M, at=c)), ign)[0]
            if worst is None or r["safety"] < worst["safety"]: worst = r
        out[f"{name}, {bc}"] = worst
for k, v in out.items():
    print(f"{k:40s} s1 {v['max_principal']:5.2f}  layers {v['across_layers']:5.2f}  safety {v['safety']:6.1f}  move {v['disp_max']:.2f}  at {v['at']}")
save("gauge", out)
