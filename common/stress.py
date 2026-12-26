"""Shared parts of the stress models: solid -> gmsh (C3D10) -> CalculiX, and reading the results back.

Assumptions (not measured): isotropic PETG, E 1500 MPa to allow for sparse infill. CCX overrides the solver's path.
"""
import os, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

CCX = os.environ.get("CCX", str(Path.home() / ".local/share/mm/root/envs/fea/bin/ccx"))
E, NU, RHO = 1500.0, 0.38, 1.27e-9
STRENGTH, LAYER_STRENGTH = 40.0, 15.0      # MPa, along layers / between layers (deliberately low)
PROCS = int(os.environ.get("PROCS", 6))    # solvers run side by side, one thread each


def mesh(step_path, h, msh_path, h_min=None):
    last = None
    # (3D algorithm, 2D algorithm, Netgen optimiser): HXT first, then fallbacks for awkward surfaces
    for algo, alg2, ng in ((10, 6, 1), (10, 6, 0), (1, 6, 0), (10, 5, 0), (1, 1, 0)):
        try:
            return _mesh(step_path, h, msh_path, h_min, algo, alg2, ng)
        except Exception as exc:                 # noqa: BLE001
            last = exc
            try:
                import gmsh
                gmsh.finalize()
            except Exception:
                pass
    raise last


def _mesh(step_path, h, msh_path, h_min, algo3d, alg2=6, netgen=1):
    import gmsh
    gmsh.initialize(["-nt", "2"])
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setNumber("General.NumThreads", 2)
    gmsh.option.setNumber("Geometry.OCCFixDegenerated", 1)
    gmsh.option.setNumber("Geometry.OCCFixSmallEdges", 1)
    gmsh.option.setNumber("Geometry.OCCFixSmallFaces", 1)
    gmsh.option.setNumber("Geometry.OCCSewFaces", 1)
    gmsh.model.occ.importShapes(str(step_path))
    gmsh.model.occ.synchronize()
    vols = gmsh.model.getEntities(3)
    if len(vols) > 1:
        gmsh.model.occ.fragment(vols[:1], vols[1:]); gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h_min or h / 4)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 12)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 1)
    gmsh.option.setNumber("Mesh.Algorithm", alg2)
    gmsh.option.setNumber("Mesh.Algorithm3D", algo3d)
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 1)
    gmsh.option.setNumber("Mesh.HighOrderOptimize", 0)
    gmsh.option.setNumber("Mesh.Optimize", 1)
    gmsh.option.setNumber("Mesh.OptimizeNetgen", netgen)
    gmsh.model.mesh.generate(3)
    nt, nc, _ = gmsh.model.mesh.getNodes()
    xyz = nc.reshape(-1, 3)
    et, etags, enodes = gmsh.model.mesh.getElements(3)
    tets = None
    for t, en in zip(et, enodes):
        if t == 11:                                   # 10-node tet
            tets = en.reshape(-1, 10)
    nvol = len(gmsh.model.getEntities(3))
    gmsh.finalize()
    idx = {int(t): i for i, t in enumerate(nt)}
    tets = np.vectorize(idx.get)(tets.astype(np.int64))
    used = np.unique(tets)
    remap = -np.ones(len(xyz), int); remap[used] = np.arange(len(used))
    return xyz[used], remap[tets], nvol


def to_ccx_order(xyz, tets):
    """Reorder each tet's mid-side nodes to Abaqus/ccx C3D10 order (0-1, 1-2, 2-0, 0-3, 1-3, 2-3) by
    geometry, and flip negative tets."""
    c = tets[:, :4]
    pairs = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
    mids = tets[:, 4:]
    mp = xyz[mids]                                                       # (n, 6, 3)
    out = np.empty_like(tets); out[:, :4] = c
    for j, (a, b) in enumerate(pairs):
        target = (xyz[c[:, a]] + xyz[c[:, b]]) / 2
        d = np.linalg.norm(mp - target[:, None, :], axis=2)
        out[:, 4 + j] = mids[np.arange(len(tets)), np.argmin(d, axis=1)]
    v = np.einsum("ij,ij->i", np.cross(xyz[out[:, 1]] - xyz[out[:, 0]], xyz[out[:, 2]] - xyz[out[:, 0]]),
                  xyz[out[:, 3]] - xyz[out[:, 0]])
    neg = v < 0
    if neg.any():                                                        # swap corners 1<->2 and their mids
        o = out[neg].copy()
        o[:, [1, 2]] = o[:, [2, 1]]
        o[:, [4, 6]] = o[:, [6, 4]]                                      # 0-1 <-> 0-2
        o[:, [7, 8, 9]] = o[:, [7, 9, 8]]                                # 1-3 <-> 2-3
        out[neg] = o
    return out


def boundary_faces(xyz, tets):
    """Exterior 6-node faces with outward normals and areas."""
    F = [((0, 1, 2), (4, 5, 6), 3), ((0, 1, 3), (4, 8, 7), 2), ((1, 2, 3), (5, 9, 8), 0), ((0, 2, 3), (6, 9, 7), 1)]
    cor, mid, opp = [], [], []
    for (a, b, c), (m1, m2, m3), o in F:
        cor.append(tets[:, [a, b, c]]); mid.append(tets[:, [m1, m2, m3]]); opp.append(tets[:, o])
    cor = np.vstack(cor); mid = np.vstack(mid); opp = np.concatenate(opp)
    key = np.sort(cor, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    ext = cnt[inv.ravel()] == 1
    cor, mid, opp = cor[ext], mid[ext], opp[ext]
    p0, p1, p2 = xyz[cor[:, 0]], xyz[cor[:, 1]], xyz[cor[:, 2]]
    n = np.cross(p1 - p0, p2 - p0); area = np.linalg.norm(n, axis=1) / 2; n /= (2 * area)[:, None]
    cen = (p0 + p1 + p2) / 3
    flip = np.einsum("ij,ij->i", n, xyz[opp] - cen) > 0
    n[flip] *= -1
    return dict(cor=cor, mid=mid, n=n, area=area, cen=cen)


def distribute(bf, m, weights, force_vec_per_face):
    """Consistent nodal loads for 6-node triangles under uniform traction: corners 0, mid-sides 1/3."""
    loads = {}
    for i in np.nonzero(m)[0]:
        f = force_vec_per_face[i] * weights[i]
        for nd in bf["mid"][i]:
            loads[nd] = loads.get(nd, 0) + f / 3.0
    return loads


def uniform(bf, m, F):
    a = np.where(m, bf["area"], 0.0)
    if a.sum() <= 0:
        raise RuntimeError("uniform: empty selection")
    return distribute(bf, m, a, np.tile(np.asarray(F) / a.sum(), (len(a), 1)))


def merge(*ds):
    out = {}
    for d in ds:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v
    return out


def read_frd(path, nn):
    """Displacements and stresses per step from an ASCII .frd."""
    steps = []; cur = None; block = None
    with open(path) as fh:
        for line in fh:
            if line.startswith("    1PSTEP"):
                continue
            if line.startswith(" -4"):
                name = line.split()[1]
                block = name
                if name == "DISP":
                    cur = dict(U=np.zeros((nn, 3)), S=np.zeros((nn, 6)), RF=np.zeros((nn, 3))); steps.append(cur)
                continue
            if line.startswith(" -1") and block in ("DISP", "STRESS", "FORC"):
                nid = int(line[3:13]) - 1
                vals = [float(line[13 + 12 * k: 25 + 12 * k]) for k in range((len(line.rstrip()) - 13) // 12)]
                if block == "DISP":
                    cur["U"][nid] = vals[:3]
                elif block == "STRESS":
                    cur["S"][nid] = vals[:6]
                elif block == "FORC":
                    cur["RF"][nid] = vals[:3]
            if line.startswith(" -3"):
                block = None
    return steps


def von_mises(S):
    sx, sy, sz, txy, tyz, tzx = S.T
    return np.sqrt(0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) + 3 * (txy ** 2 + tyz ** 2 + tzx ** 2))


def solve(wd, tag, model, steps, only=None):
    """Run load steps [(nodal loads, gravity on?)] split over parallel solvers; returns one result per step."""
    xyz, tets, fixed = model
    L = ["*HEADING", "shelf", "*NODE"] + [f"{i+1},{p[0]:.6f},{p[1]:.6f},{p[2]:.6f}" for i, p in enumerate(xyz)]
    L += ["*ELEMENT,TYPE=C3D10,ELSET=EALL"] + [f"{i+1}," + ",".join(str(k + 1) for k in t) for i, t in enumerate(tets)]
    L += ["*NSET,NSET=NFIX"] + [str(i + 1) for i in fixed]
    if only is not None:
        L += ["*NSET,NSET=NOUT"] + [str(i + 1) for i in only]
    L += ["*MATERIAL,NAME=M", "*ELASTIC", f"{E},{NU}", "*DENSITY", f"{RHO}", "*SOLID SECTION,ELSET=EALL,MATERIAL=M",
          "*BOUNDARY", "NFIX,1,3,0"]
    head = "\n".join(L)
    chunks = [c for c in np.array_split(np.arange(len(steps)), min(PROCS, len(steps))) if len(c)]

    def one(k):
        S = []
        for j in chunks[k]:
            loads, grav = steps[j]
            S += ["*STEP", "*STATIC", "*DLOAD,OP=NEW", f"EALL,GRAV,{9810.0 if grav else 0.0},0.,0.,-1.", "*CLOAD,OP=NEW"]
            S += [f"{nd+1},{d+1},{f[d]:.6e}" for nd, f in loads.items() for d in range(3) if abs(f[d]) > 1e-12]
            S += ["*NODE FILE,NSET=NOUT", "U"] if only is not None else ["*NODE FILE", "U,RF", "*EL FILE", "S"]
            S += ["*END STEP"]
        job = f"{tag}{k}"
        (wd / f"{job}.inp").write_text(head + "\n" + "\n".join(S) + "\n")
        r = subprocess.run([CCX, job], cwd=wd, capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1"})
        if "Job finished" not in r.stdout:
            raise RuntimeError(r.stdout[-1500:] + r.stderr[-500:])
        res = read_frd(wd / f"{job}.frd", len(xyz))
        for f in wd.glob(f"{job}.*"):
            f.unlink()
        assert len(res) == len(chunks[k]), (len(res), len(chunks[k]))
        return res

    with ThreadPoolExecutor(PROCS) as pool:
        return [r for part in pool.map(one, range(len(chunks))) for r in part]
