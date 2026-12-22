"""3D stress model of a whole printed shelf: build123d solid -> gmsh (C3D10) -> CalculiX.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with pyvista fea.py MODEL [--h 4]
    MODEL: original | current | upper | no-tie | no-ribs | 4screws | ear5 | ear5-4screws

Meshing and result helpers are copied from nc-miata/tools/fea.py.

Assumptions (not measured): isotropic PETG, E 1500 MPa to allow for sparse infill; screws in the top and
bottom slot on each side (all four in the 4screws models), with only the area under each screw head fixed (no help from the rail behind).
Layers are stacked along Y, so stress_yy (pull) and the shear on that plane are what split layers.
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shelf as s
from build123d import export_step

CCX = os.environ.get("CCX", str(Path.home() / ".local/share/mm/root/envs/fea/bin/ccx"))
E, NU, RHO = 1500.0, 0.38, 1.27e-9
STRENGTH, LAYER_STRENGTH = 40.0, 15.0      # MPa, along layers / between layers (deliberately low)
MAC_N, SSD_N = 0.73 * 9.81, 0.25 * 9.81    # M4 Pro; D700 plus a drive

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


def geometry(model):
    """Solid, screw heights, Mac centre, has SSD."""
    if model == "original":
        v = s.VARIANTS["solo"]
        return s.build(**v), v["holes"], 0.0, False
    if model.startswith("ear5"):
        s.PANEL_T = 5.0
    v = s.VARIANTS["duo-upper-ssd" if model == "upper" else "duo-lower-ssd"]
    p, cx = s.build(**v), s.mac_centre(True)
    if model == "no-tie":
        p -= s.box(s.ssd_x()[1], cx - s.BODY_W / 2, s.THICK_T, 200, s.Z0 - 20, s.WALL_TOP)
    if model == "no-ribs":
        p -= s.box(-200, 200, s.THICK_T, 200, s.Z0 - 20, s.Z0)
    return p, v["holes"], cx, True


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("model"); ap.add_argument("--h", type=float, default=4.0)
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"{a.model}_h{a.h:g}"; wd.mkdir(parents=True, exist_ok=True)
    part, holes, cx, ssd = geometry(a.model)
    solid = part.solids()[0]; export_step(solid, str(wd / "body.step"))
    xyz, tets, _ = mesh(wd / "body.step", a.h, wd / "m.msh", h_min=1.0)
    tets = to_ccx_order(xyz, tets)
    vol = np.abs(np.einsum("ij,ij->i", np.cross(xyz[tets[:, 1]] - xyz[tets[:, 0]], xyz[tets[:, 2]] - xyz[tets[:, 0]]),
                           xyz[tets[:, 3]] - xyz[tets[:, 0]])) / 6
    tets = tets[vol > 1e-4 * np.median(vol)]
    used = np.unique(tets); re = -np.ones(len(xyz), int); re[used] = np.arange(len(used)); xyz, tets = xyz[used], re[tets]
    bf = boundary_faces(xyz, tets); c, n = bf["cen"], bf["n"]
    x, y, z = xyz.T

    screws = [(sx * s.HOLE_X, h) for sx in (-1, 1) for h in (holes if "4screws" in a.model else (min(holes), max(holes)))]
    fix = np.zeros(len(xyz), bool)
    for hx, hz in screws:
        fix |= (np.hypot(x - hx, z - hz) < 5.5) & (y < 1e-3)
    fixed = np.nonzero(fix)[0]

    up = (n[:, 2] > 0.99) & (np.abs(c[:, 2] - s.FLOOR) < 0.02)
    in_mac = np.abs(c[:, 0] - cx) < 63.8
    mac = up & in_mac & (c[:, 1] < 127.2)
    rear = up & in_mac & (c[:, 1] > 121)
    lips = in_mac & (n[:, 1] < -0.3) & (c[:, 1] > 112) & (c[:, 1] < 127.3) & (c[:, 2] > s.FLOOR + 1)
    rest = [uniform(bf, mac, [0, 0, -MAC_N])]
    if ssd:
        x0, x1 = s.ssd_x()
        in_ssd = (c[:, 0] > x0) & (c[:, 0] < x1)
        rest.append(uniform(bf, up & in_ssd & (c[:, 1] > s.THICK_T), [0, 0, -SSD_N]))
    cases = [("everyday weight", rest),
             ("50 N press on the back edge", rest + [uniform(bf, rear, [0, 0, -50.0])]),
             ("50 N yank on the Mac's cables", rest + [uniform(bf, lips, [0, 50.0, 0])])]
    if ssd:
        slips = in_ssd & (n[:, 1] < -0.3) & (c[:, 1] > s.SSD_FRONT + s.SSD_L - 1) & (c[:, 2] > s.FLOOR + 1)
        cases.append(("30 N yank on the SSD cable", rest + [uniform(bf, slips, [0, 30.0, 0])]))

    L = ["*HEADING", "shelf", "*NODE"] + [f"{i+1},{p[0]:.6f},{p[1]:.6f},{p[2]:.6f}" for i, p in enumerate(xyz)]
    L += ["*ELEMENT,TYPE=C3D10,ELSET=EALL"] + [f"{i+1}," + ",".join(str(k + 1) for k in t) for i, t in enumerate(tets)]
    L += ["*NSET,NSET=NFIX"] + [str(i + 1) for i in fixed]
    L += ["*MATERIAL,NAME=M", "*ELASTIC", f"{E},{NU}", "*DENSITY", f"{RHO}", "*SOLID SECTION,ELSET=EALL,MATERIAL=M",
          "*BOUNDARY", "NFIX,1,3,0"]
    for _, loads in cases:
        L += ["*STEP", "*STATIC", "*DLOAD,OP=NEW", "EALL,GRAV,9810.,0.,0.,-1.", "*CLOAD,OP=NEW"]
        L += [f"{nd+1},{k+1},{f[k]:.6e}" for nd, f in merge(*loads).items() for k in range(3) if abs(f[k]) > 1e-12]
        L += ["*NODE FILE", "U,RF", "*EL FILE", "S", "*END STEP"]
    (wd / "model.inp").write_text("\n".join(L) + "\n")
    r = subprocess.run([CCX, "model"], cwd=wd, capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "3"})
    if "Job finished" not in r.stdout: sys.exit(r.stdout[-2000:] + r.stderr[-500:])
    steps = read_frd(wd / "model.frd", len(xyz))

    # stress right at the clamped screw patches is an artefact of fixing them rigidly
    from scipy.spatial import cKDTree
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3.0
    out = dict(model=a.model, h=a.h, nodes=len(xyz), mass_g=round(vol.sum() * RHO * 1e6), cases={})
    for (name, loads), st in zip(cases, steps):
        S, U = st["S"], st["U"]; vm = von_mises(S)
        layer = np.sqrt(np.clip(S[:, 1], 0, None) ** 2 + 3 * (S[:, 3] ** 2 + S[:, 4] ** 2))
        i, j, d = (np.argmax(np.where(ok, q, 0)) for q in (vm, layer, np.linalg.norm(U, axis=1)))
        root = ok & (y > 9.5) & (y < 14)
        applied = sum(f for l in loads for f in l.values()) + np.array([0, 0, -vol.sum() * RHO * 9810])
        out["cases"][name] = dict(
            sag=round(float(-U[:, 2].min()), 3), move=round(float(np.linalg.norm(U[d])), 3), move_at=xyz[d].round(0).tolist(),
            vm=round(float(vm[i]), 2), vm_at=xyz[i].round(0).tolist(), layer=round(float(layer[j]), 2), layer_at=xyz[j].round(0).tolist(),
            layer_p999=round(float(np.percentile(layer[ok], 99.9)), 2), root_layer=round(float(layer[root].max()), 2),
            margin=round(float(min(STRENGTH / vm[i], LAYER_STRENGTH / layer[j])), 1),
            balance=np.abs(st["RF"][fixed].sum(0) + applied).round(2).tolist())
    np.savez_compressed(wd / "result.npz", xyz=xyz, cor=bf["cor"], **{f"U{k}": t["U"] for k, t in enumerate(steps)},
                        **{f"S{k}": t["S"] for k, t in enumerate(steps)})
    for f in ("model.inp", "model.frd", "model.dat", "model.cvg", "model.sta", "spooles.out"): (wd / f).unlink(missing_ok=True)
    (wd / "results.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out)); print("seconds", round(time.time() - t0))


if __name__ == "__main__":
    main()
