"""Sanity check of fea.py: cantilever beam against beam theory."""
import numpy as np
from skfem import MeshTet
from fea import Part
from common import E_Z

L, b, h, F = 100.0, 10.0, 12.0, 20.0
m = MeshTet.init_tensor(np.linspace(0, L, 41), np.linspace(0, b, 5), np.linspace(0, h, 7))
P = Part(m, nu=0.0)
P.fix(P.facets(lambda x: x[0] < 1e-6))
tip = P.facets(lambda x: x[0] > L - 1e-6)
u = P.solve(P.force(tip, F=(0, 0, -F), at=(L, b / 2, h / 2)))
I = b * h**3 / 12
theory = F * L**3 / (3 * E_Z * I) + F * L / (5 / 6 * (E_Z / 2) * b * h)
fe = -P.rigid(u, tip, (L, b / 2, h / 2))[2]
r = P.reaction.reshape(-1)
Rz = P.reaction[P.D][np.isin(P.D, P.b.get_dofs(P.facets(lambda x: x[0] < 1e-6)).all(["u^3"]))].sum()
print(f"tip deflection FEA {fe:.4f} mm, theory {theory:.4f} mm, error {100*(fe/theory-1):.2f} %; reaction {Rz:.2f} N of {F}")
assert abs(fe / theory - 1) < 0.02
