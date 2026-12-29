"""Wind area, mass and hub loads, measured on the real geometry."""
import gmsh
import numpy as np
from PIL import Image, ImageDraw
from common import *

PRINTED = {"rain_gauge": [1, 2, 3, 4], "radiation_shield": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
           "mast_clamp_and_arm": [3]}


def triangles(step, tags):
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.importShapes(str(GEO / f"{step}.step"))
    gmsh.model.occ.remove([e for e in gmsh.model.occ.getEntities(3) if e[1] not in tags], recursive=True)
    gmsh.model.occ.synchronize()
    vol = sum(gmsh.model.occ.getMass(3, t) for t in tags)
    com = sum(gmsh.model.occ.getMass(3, t) * np.array(gmsh.model.occ.getCenterOfMass(3, t)) for t in tags) / vol
    gmsh.option.setNumber("Mesh.MeshSizeMax", 6); gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 24)
    gmsh.model.mesh.generate(2)
    ids, xyz, _ = gmsh.model.mesh.getNodes(); _, c = gmsh.model.mesh.getElementsByType(2); gmsh.finalize()
    lut = {int(i): k for k, i in enumerate(ids)}
    T = xyz.reshape(-1, 3)[np.array([lut[int(i)] for i in c]).reshape(-1, 3)]
    return T + np.array(SHIFT[step]), vol, com + np.array(SHIFT[step])


def silhouette(T, along, px=0.25):
    """Projected area (mm2) and its centroid, seen along x (0) or y (1)."""
    h = 1 - along
    P = T[:, :, [h, 2]]; lo = P.min((0, 1)); n = np.ceil((P.max((0, 1)) - lo) / px).astype(int) + 2
    im = Image.new("1", tuple(n)); d = ImageDraw.Draw(im)
    for t in (P - lo) / px:
        d.polygon([tuple(v) for v in t], fill=1)
    v, u = np.nonzero(np.array(im))
    return len(u) * px * px, lo + np.array([u.mean(), v.mean()]) * px


res = {}
for step, tags in PRINTED.items():
    T, vol, com = triangles(step, tags)
    res[step] = {"mass_kg": vol * RHO * 1000, "com": com.tolist()}
    for a, n in ((0, "x"), (1, "y")):
        A, c = silhouette(T, a)
        res[step][f"area_{n}"], res[step][f"centroid_{n}"] = A, c.tolist()
    print(step, {k: (np.round(v, 1).tolist() if not isinstance(v, float) else round(v, 3)) for k, v in res[step].items()})

g, s, a = res["rain_gauge"], res["radiation_shield"], res["mast_clamp_and_arm"]
cases = {}
for name, v in WIND.items():
    p = CD * q(v)
    c = {"q_MPa": q(v), "gauge_N": p * g["area_y"], "shield_N": p * s["area_y"], "arm_N": p * a["area_y"]}
    c["gauge_lever"] = g["centroid_y"][1] - Z_HUB_TOP       # above the hub top
    c["shield_lever"] = Z_HUB_BOT - s["centroid_y"][1]      # below the hub bottom
    c["side_total_N"] = c["gauge_N"] + c["shield_N"] + c["arm_N"]
    c["mast_torque_Nm"] = ((c["gauge_N"] + c["shield_N"]) * R_ARM + c["arm_N"] * a["centroid_y"][0]) / 1000
    cases[name] = c
    print(name, {k: round(x, 5 if k == "q_MPa" else 1) for k, x in c.items()})
save("loads", {"parts": res, "cases": cases})
