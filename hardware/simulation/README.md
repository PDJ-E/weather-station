# Outdoor assembly - load checks

Finite element and hand checks for the printed outdoor parts: mast clamp, arm, rain gauge and radiation shield.

```bash
pip install -r requirements.txt
python run_all.py        # about 3 minutes on 2 cores
```

The STEP files in `geometry/` are exported from Fusion and are not tracked by git. Export them again after a design change:
`mast_clamp_and_arm`, `radiation_shield`, `rain_gauge`.

| Script | What it checks |
|---|---|
| `common.py` | Material, site, wind cases, allowable stress |
| `fea.py` | Linear-elastic solver: gmsh mesh, quadratic tetrahedra, scikit-fem |
| `check_fea.py` | The solver against beam theory (error 0.00 %) |
| `s01_loads.py` | Wind area, mass and hub loads from the real geometry |
| `s02_arm.py` | Arm stress, movement and stiffness |
| `s03_clamp.py` | Clamp halves: permanent bolt load, plus wind |
| `s04_shield.py` | Shield plates A and C |
| `s05_gauge.py` | Rain gauge base |
| `s06_system.py` | Clamp slip, screw pull-out, mast, vibration, heat |

## Results, 2026-12-29

Allowed stress already includes a hot part (-25 %), weak layers (-30 %) and infill (/1.6). A safety factor of 1 means "at that limit".

| Check | Gust 100 km/h | 150 km/h | 200 km/h |
|---|---|---|---|
| Side force on the station | 28 N | 62 N | 111 N |
| Arm, safety factor | 19.7 | 9.6 | 5.1 |
| Arm, movement at the tip | 0.3 mm | 0.6 mm | 1.0 mm |
| Shield plate A, safety factor | 13.4 | 5.8 | 3.2 |
| Rain gauge base, safety factor | 33.9 | 16.2 | 9.3 |
| Clamp slip, bolts just tightened | 2.5 | 1.1 | **0.6** |
| Clamp slip, half the bolt force lost | 1.2 | **0.5** | **0.3** |

- **Clamp bolts:** at 400 N each (0.4 N.m on a lightly greased stainless thread, about 0.6 N.m dry; nut factors 0.2 and 0.3 are assumed) the permanent stress is 94 % of the creep limit in the front half and 82 % in the rear half.
  At 500 N it was over the limit, so the nut seat went from 3.5 to 4.5 mm and the bolt force from 500 to 400 N.
- **Slip is the first thing to give**, and it does not break anything: the arm turns on the mast until it points downwind.
- **Mast**, 200 km/h: safety factor 2.9 with a 2 mm wall, 1.6 with 1 mm. The wall and the steel grade are assumed.
- **Vibration:** first mode at 23-27 Hz. Wind of 67-80 km/h could excite it, up to about 1 mm. Stress stays small, but it could cause false bucket tips.
- **Heat:** the ASA stack of the shield grows 0.38 mm more than its steel rods at +35 K. It will settle and leave the rods 0.1 mm or more loose when it cools. Use a lock nut and tighten again.

## What this does not prove

- Printed ASA is modelled as uniform. The TDS strength, the hot-part and layer factors, Cd 1.1, friction 0.30, 2 % damping and the insert limit (250 N) are assumptions, not tests.
- Preload loss is assumed (50 %), not computed. No fatigue, impact or UV ageing. No water.
- The wind is a steady gust from one side, without the shelter or turbulence of the roof walls.
