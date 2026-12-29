"""Small linear-elastic FEA helper: gmsh mesh from STEP, quadratic tets, direct solver.

Isotropic model with the lower printed modulus. Strength is checked by direction:
tension across layers against the Z strength, the largest principal stress against XY.
"""
import gmsh
import numpy as np
from skfem import (Basis, ElementTetP2, ElementVector, FacetBasis, LinearForm, BilinearForm,
                   MeshTet, asm, condense)
from skfem.helpers import ddot, dot, eye, sym_grad, trace
import pypardiso
from common import ALLOW_XY, ALLOW_Z, E_Z, NU, GEO


def mesh_solid(step, tag, size, fine=None):
    """Mesh one solid of a STEP file. `size` in mm; curvature refinement down to `fine`."""
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.importShapes(str(GEO / f"{step}.step"))
    gmsh.model.occ.remove([e for e in gmsh.model.occ.getEntities(3) if e[1] != tag], recursive=True)
    gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", size)
    gmsh.option.setNumber("Mesh.MeshSizeMin", fine or size / 3)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 14)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.model.mesh.generate(3)
    ids, xyz, _ = gmsh.model.mesh.getNodes()
    lut = np.zeros(int(ids.max()) + 1, int)
    lut[ids.astype(int)] = np.arange(len(ids))
    _, conn = gmsh.model.mesh.getElementsByType(4)
    gmsh.finalize()
    p, t = xyz.reshape(-1, 3).T, lut[conn.astype(int)].reshape(-1, 4).T
    used = np.unique(t)
    re = np.zeros(p.shape[1], int); re[used] = np.arange(len(used))
    return MeshTet(p[:, used], re[t])


class Part:
    def __init__(self, mesh, E=E_Z, nu=NU):
        self.m, self.E = mesh, E
        self.lam, self.mu = E * nu / ((1 + nu) * (1 - 2 * nu)), E / (2 * (1 + nu))
        self.el = ElementVector(ElementTetP2())
        self.b = Basis(mesh, self.el, intorder=2)
        lam, mu = self.lam, self.mu

        @BilinearForm
        def k(u, v, w):
            e = sym_grad(u)
            return ddot(2 * mu * e + lam * eye(trace(e), 3), sym_grad(v))
        self.K = asm(k, self.b).tocsr()
        self.lu = None

    def facets(self, test):
        return self.m.facets_satisfying(test, boundaries_only=True)

    def fix(self, *facet_sets):
        self.D = np.unique(np.concatenate([self.b.get_dofs(f).all() for f in facet_sets]))
        self.I = np.setdiff1d(np.arange(self.b.N), self.D)
        self.Kii = self.K[self.I][:, self.I].tocsr()
        self.solver = pypardiso.PyPardisoSolver()
        self.solver.factorize(self.Kii)

    def force(self, facets, F=(0, 0, 0), M=(0, 0, 0), at=(0, 0, 0)):
        """Traction a + b x r on `facets` whose resultant is F and M about `at`."""
        fb = FacetBasis(self.m, self.el, facets=facets, intorder=2)
        x, dx, c = fb.global_coordinates().value, fb.dx, np.array(at, float)
        r = x - c[:, None, None]
        S = np.zeros((6, 6))
        def skew(j):
            e = np.zeros(3); e[j] = 1
            return np.cross(e, np.moveaxis(r, 0, -1))
        base = [np.broadcast_to(np.eye(3)[j], r.shape[1:] + (3,)) for j in range(3)] + [skew(j) for j in range(3)]
        rr = np.moveaxis(r, 0, -1)
        for j, tj in enumerate(base):
            S[:3, j] = (tj * dx[..., None]).sum((0, 1))
            S[3:, j] = (np.cross(rr, tj) * dx[..., None]).sum((0, 1))
        s = np.linalg.solve(S, np.r_[np.array(F, float), np.array(M, float)])
        tr = np.moveaxis(sum(sj * tj for sj, tj in zip(s, base)), -1, 0)

        @LinearForm
        def f(v, w):
            return tr[0] * v[0] + tr[1] * v[1] + tr[2] * v[2]
        return asm(f, fb)

    def pressure(self, facets, p):
        fb = FacetBasis(self.m, self.el, facets=facets, intorder=2)

        @LinearForm
        def f(v, w):
            return -p * dot(w.n, v)
        return asm(f, fb)

    def solve(self, f):
        u = np.zeros(self.b.N)
        u[self.I] = self.solver.solve(self.Kii, f[self.I])
        self.reaction = (self.K @ u - f)
        return u

    def stress(self, u):
        e = sym_grad(self.b.interpolate(u)).value if hasattr(sym_grad(self.b.interpolate(u)), "value") else sym_grad(self.b.interpolate(u))
        s = 2 * self.mu * e
        for i in range(3):
            s[i, i] += self.lam * (e[0, 0] + e[1, 1] + e[2, 2])
        return s                                   # (3,3,nel,nq)

    def report(self, u, ignore=None, layer=2):
        """Worst values, volume percentile 99.95 to skip mesh singularities, and their place."""
        s = np.moveaxis(self.stress(u), (0, 1), (-2, -1)).mean(axis=1)   # element mean
        x = self.m.p[:, self.m.t].mean(axis=1)
        vol = self.b.dx.sum(axis=1)
        keep = np.ones(x.shape[1], bool) if ignore is None else ~ignore(x)
        w = np.linalg.eigvalsh(s)
        s1, sn = w[:, 2], s[:, layer, layer]
        vm = np.sqrt(((w[:, 0] - w[:, 1])**2 + (w[:, 1] - w[:, 2])**2 + (w[:, 2] - w[:, 0])**2) / 2)
        util = np.maximum(s1 / ALLOW_XY, sn / ALLOW_Z)
        o = np.argsort(util[keep]); cv = np.cumsum(vol[keep][o]) / vol[keep].sum()
        k = np.flatnonzero(keep)[o[min(np.searchsorted(cv, 0.9995), len(o) - 1)]]
        U = self.b.interpolate(u).value
        return dict(max_principal=s1[k], across_layers=sn[k], von_mises=vm[k], at=x[:, k].round(1).tolist(),
                    util=util[k], safety=1 / util[k], disp_max=float(np.sqrt((U**2).sum(0)).max()),
                    n_el=int(self.m.nelements)), util

    def rigid(self, u, facets, at):
        """Mean displacement and rotation of a face (least squares)."""
        n = np.unique(self.m.facets[:, facets]); x = self.m.p[:, n].T - np.array(at, float)
        d = u[self.b.nodal_dofs[:, n]].T
        A = np.zeros((3 * len(n), 6)); A[0::3, 0] = A[1::3, 1] = A[2::3, 2] = 1
        A[0::3, 4], A[0::3, 5] = x[:, 2], -x[:, 1]
        A[1::3, 3], A[1::3, 5] = -x[:, 2], x[:, 0]
        A[2::3, 3], A[2::3, 4] = x[:, 1], -x[:, 0]
        return np.linalg.lstsq(A, d.reshape(-1), rcond=None)[0]
