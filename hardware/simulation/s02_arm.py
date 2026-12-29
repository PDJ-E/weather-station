"""Arm: stress and stiffness with wind from the side, from the front and with weight."""
from common import *
from fea import *

L = load("loads"); g, s = L["parts"]["rain_gauge"], L["parts"]["radiation_shield"]
m = mesh_solid("mast_clamp_and_arm", 3, 5.0, 1.6)
P = Part(m)
# held by the clamp socket: side faces and floor inside x < 76
sock = P.facets(lambda x: (x[0] < 76) & (np.abs(np.abs(x[1]) - 18) < .05))
floor = P.facets(lambda x: (x[0] < 76) & (np.abs(x[2] - 5.2) < .05))
P.fix(sock, floor)
r = lambda x: np.hypot(x[0] - R_ARM, x[1])
top = P.facets(lambda x: (np.abs(x[2] - Z_HUB_TOP) < .05) & (r(x) < 31.8) & (x[0] > 195))
bot = P.facets(lambda x: (np.abs(x[2] - Z_HUB_BOT) < .05) & (r(x) < 31.4) & (x[0] > 190))
ct, cb = (R_ARM, 0, Z_HUB_TOP), (R_ARM, 0, Z_HUB_BOT)
W = [(g["mass_kg"] + STEEL_AT_HUB_KG / 2) * G, (s["mass_kg"] + STEEL_AT_HUB_KG / 2) * G]
weight = P.force(top, F=(0, 0, -W[0]), at=ct) + P.force(bot, F=(0, 0, -W[1]), at=cb)
out = {"elements": int(m.nelements)}
near = lambda x: x[0] < 78                          # the fixed zone is not real there; clamp has its own check
u = P.solve(weight); out["weight only"] = P.report(u, near)[0]
for name, c in L["cases"].items():
    Fg, Fs, zg, zs = c["gauge_N"], c["shield_N"], c["gauge_lever"], c["shield_lever"]
    k = g["area_x"] / g["area_y"], s["area_x"] / s["area_y"]
    side = P.force(top, F=(0, Fg, 0), M=(-Fg * zg, 0, 0), at=ct) + P.force(bot, F=(0, Fs, 0), M=(Fs * zs, 0, 0), at=cb)
    front = P.force(top, F=(-Fg * k[0], 0, 0), M=(0, -Fg * k[0] * zg, 0), at=ct) + P.force(bot, F=(-Fs * k[1], 0, 0), M=(0, Fs * k[1] * zs, 0), at=cb)
    for w, f in (("side", side), ("front", front), ("back", -front)):
        u = P.solve(weight + f); out[f"{name}, {w}"] = P.report(u, near)[0]
# 6x6 compliance of the hub, for the vibration check
c0 = (R_ARM, 0, (Z_HUB_TOP + Z_HUB_BOT) / 2); both = np.concatenate([top, bot])
C = np.array([P.rigid(P.solve(P.force(both, F=np.eye(6)[i][:3], M=np.eye(6)[i][3:], at=c0)), both, c0) for i in range(6)]).T
out["hub_compliance"] = C.tolist()
print("elements", m.nelements, "| hub stiffness N/mm  x %.0f  y %.0f  z %.0f" % tuple(1 / C[i, i] for i in range(3)))

for k, v in out.items():
    if isinstance(v, dict):
        print(f"{k:28s} s1 {v['max_principal']:5.2f}  layers {v['across_layers']:5.2f}  safety {v['safety']:6.1f}  move {v['disp_max']:5.2f} mm  at {v['at']}")
save("arm", out)
