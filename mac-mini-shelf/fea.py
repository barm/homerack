"""3D stress model of a whole printed shelf: build123d solid -> gmsh (C3D10) -> CalculiX.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py MODEL [--h 5]
    MODEL: original | original-blend | current | upper | upper-no-ssd | no-tie | no-ribs | 4screws | ear3 | ear5

Meshing and result helpers are copied from nc-miata/tools/fea.py.

Each load is solved three ways: the Mac as weight only; as a rigid body with 0.2 mm of play that can push on
the floor and pocket walls but not pull; and the same with the rack rail supporting the ears from behind.

Compare the original as "original-blend", which rounds the inside corner behind each ear like the 1.5U shelves.
With a sharp corner the peak there has no true value: it depends on the mesh and reads too low.

Assumptions (not measured): isotropic PETG, E 1500 MPa to allow for sparse infill; no friction; the SSD is
weight only; screws in the top and bottom slot on each side (all four in the 4screws models), with only the
area under each screw head fixed.
Layers are stacked along Y, so stress_yy (pull) and the shear on that plane are what split layers.
"""
import argparse, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shelf as s
from build123d import export_step

CCX = os.environ.get("CCX", str(Path.home() / ".local/share/mm/root/envs/fea/bin/ccx"))
E, NU, RHO = 1500.0, 0.38, 1.27e-9
STRENGTH, LAYER_STRENGTH = 40.0, 15.0      # MPa, along layers / between layers (deliberately low)
PROCS = int(os.environ.get("PROCS", 6))    # solvers run side by side, one thread each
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
    """Solid, screw heights, Mac centre, has SSD, ear thickness."""
    if model.startswith("original"):
        v = dict(s.VARIANTS["solo"], ear_blend=s.EAR_BLEND if "blend" in model else 0.0)
        return s.build(**v), v["holes"], 0.0, False, s.PANEL_T
    if model == "upper-no-ssd":
        v = s.VARIANTS["duo-upper"]
        return s.build(**v), v["holes"], s.mac_centre(False), False, v["ear_t"]
    v = dict(s.VARIANTS["duo-upper-ssd" if model == "upper" else "duo-lower-ssd"])
    if model.startswith("ear"):
        v["ear_t"] = float(model[3:])
    p, cx = s.build(**v), s.mac_centre(True)
    if model == "no-tie":
        p -= s.box(s.ssd_x()[1], cx - s.BODY_W / 2, s.THICK_T, 200, s.Z0 - 20, s.WALL_TOP)
    if model == "no-ribs":
        p -= s.box(-200, 200, s.THICK_T, 200, s.Z0 - 20, s.Z0)
    return p, v["holes"], cx, True, v["ear_t"]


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


def contact_patches(bf, cx, ear_t):
    """Patches the Mac (floor, pocket sides) and the rack rail can push on: (kind, mask, push direction, play)."""
    c, n, a = bf["cen"], bf["n"], bf["area"]
    dx, dy = c[:, 0] - cx, c[:, 1] - 63.5
    out = []

    def add(kind, m, play):
        if a[m].sum() > 8:
            d = -(n[m] * a[m, None]).sum(0)
            out.append((kind, m, d / np.linalg.norm(d), play))

    floor = (n[:, 2] > 0.99) & (np.abs(c[:, 2] - s.FLOOR) < 0.02) & (np.abs(dx) < 63.8) & (np.abs(dy) < 63.8)
    ang = np.floor((np.degrees(np.arctan2(dy, dx)) + 180) / 30).astype(int) % 12
    for k in range(12):
        add("mac", floor & (ang == k), 0.0)
    # vertical faces on the pocket outline, facing the Mac
    half, r = s.POCKET_W / 2, s.POCKET_R
    qx, qy = np.maximum(np.abs(dx) - (half - r), 0), np.maximum(np.abs(dy) - (half - r), 0)
    side = (np.abs(np.hypot(qx, qy) - r) < 0.15) & (np.abs(n[:, 2]) < 0.1) & (c[:, 2] > s.FLOOR + 0.1)
    side &= (n[:, 0] * dx + n[:, 1] * dy) < 0
    zone = np.where(qy <= 0, np.floor((dy + half - r) / ((half - r) * 2 / 3)).clip(0, 2), np.where(dy < 0, 3, 4))
    for sx in (-1, 1):
        for zn in range(5):
            for lo in (6.5, 21.0, 35.5):
                add("mac", side & (np.sign(dx) == sx) & (zone == zn) & (c[:, 2] > lo) & (c[:, 2] <= lo + 14.5), 0.2)
    ear = (n[:, 1] > 0.99) & (np.abs(c[:, 1] - ear_t) < 0.02) & (np.abs(c[:, 0]) > s.RACK_OPENING / 2 + 0.2)
    z0, z1 = c[ear, 2].min(), c[ear, 2].max()
    for sx in (-1, 1):
        for k in range(6):
            add("rail", ear & (np.sign(c[:, 0]) == sx) & (np.floor((c[:, 2] - z0) / (z1 - z0 + 1e-6) * 6) == k), 0.0)
    return out


def find_contact(C, w0, patches, pts, cx, force, moment_at, use):
    """Push on each patch: no pull, no overlap, and the rigid Mac in balance. Friction is ignored."""
    import quadprog
    k = [i for i, p in enumerate(patches) if p[0] in use]
    centre = np.array([cx, 63.5, 28.0])
    R = np.array([np.r_[patches[i][2], np.cross(pts[i] - centre, patches[i][2])] if patches[i][0] == "mac" else np.zeros(6) for i in k])
    W = np.r_[force, np.cross(np.array(moment_at) - centre, force)] + np.r_[0, 0, -MAC_N, 0, 0, 0]
    G = C[np.ix_(k, k)]; G = (G + G.T) / 2 + 1e-7 * np.eye(len(k))
    R = R / np.r_[1, 1, 1, 50, 50, 50]; W = W / np.r_[1, 1, 1, 50, 50, 50]
    play = np.array([patches[i][3] for i in k])
    lam = quadprog.solve_qp(G, -(play + w0[k]), np.c_[R, np.eye(len(k))], np.r_[W, np.zeros(len(k))], 6)[0]
    full = np.zeros(len(patches)); full[k] = np.clip(lam, 0, None)
    return full


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("model"); ap.add_argument("--h", type=float, default=5.0)
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"{a.model}_h{a.h:g}"; wd.mkdir(parents=True, exist_ok=True)
    part, holes, cx, ssd, ear_t = geometry(a.model)
    export_step(part.solids()[0], str(wd / "body.step"))
    xyz, tets, _ = mesh(wd / "body.step", a.h, wd / "m.msh", h_min=1.0)
    tets = to_ccx_order(xyz, tets)
    vol = np.abs(np.einsum("ij,ij->i", np.cross(xyz[tets[:, 1]] - xyz[tets[:, 0]], xyz[tets[:, 2]] - xyz[tets[:, 0]]),
                           xyz[tets[:, 3]] - xyz[tets[:, 0]])) / 6
    tets = tets[vol > 1e-4 * np.median(vol)]
    used = np.unique(tets); re = -np.ones(len(xyz), int); re[used] = np.arange(len(used)); xyz, tets = xyz[used], re[tets]
    bf = boundary_faces(xyz, tets); c, n = bf["cen"], bf["n"]
    x, y, z = xyz.T

    fix = np.zeros(len(xyz), bool)
    for hx in (-s.HOLE_X, s.HOLE_X):
        for hz in (holes if "4screws" in a.model else (min(holes), max(holes))):
            fix |= (np.hypot(x - hx, z - hz) < 5.5) & (y < 1e-3)
    fixed = np.nonzero(fix)[0]; model = (xyz, tets, fixed)

    up = (n[:, 2] > 0.99) & (np.abs(c[:, 2] - s.FLOOR) < 0.02)
    in_mac = np.abs(c[:, 0] - cx) < 63.8
    mac_floor = up & in_mac & (c[:, 1] < 127.2)
    lips = in_mac & (n[:, 1] < -0.3) & (c[:, 1] > 112) & (c[:, 1] < 127.3) & (c[:, 2] > s.FLOOR + 1)
    ssd_rest = []
    if ssd:
        x0, x1 = s.ssd_x(); in_ssd = (c[:, 0] > x0) & (c[:, 0] < x1)
        ssd_rest = [uniform(bf, up & in_ssd & (c[:, 1] > s.THICK_T), [0, 0, -SSD_N])]
    O, port = np.zeros(3), (cx, 127.0, 18.0)
    # name, loads straight on the shelf, force on the Mac at its rear ports, stand-in for that force with no Mac
    cases = [("everyday weight", [], O, []),
             ("50 N press on the back edge", [uniform(bf, up & in_mac & (c[:, 1] > 121), [0, 0, -50.0])], O, []),
             ("50 N yank on the Mac's cables", [], np.array([0, 50.0, 0]), [uniform(bf, lips, [0, 50.0, 0])])]
    if ssd:
        slips = in_ssd & (n[:, 1] < -0.3) & (c[:, 1] > s.SSD_FRONT + s.SSD_L - 1) & (c[:, 2] > s.FLOOR + 1)
        cases.append(("30 N yank on the SSD cable", [uniform(bf, slips, [0, 30.0, 0])], O, []))

    patches = contact_patches(bf, cx, ear_t)
    unit = [uniform(bf, m, d) for _, m, d, _ in patches]
    pts = [np.average(c[m], axis=0, weights=bf["area"][m]) for _, m, _, _ in patches]
    only = np.unique([nd for u in unit for nd in u])
    res = solve(wd, "unit", model, [(u, False) for u in unit] + [(merge(*(ssd_rest + d)), True) for _, d, _, _ in cases], only)
    along = lambda r: np.array([sum(f @ r["U"][nd] for nd, f in u.items()) for u in unit])
    C = np.array([along(r) for r in res[: len(unit)]]).T
    base = [along(r) for r in res[len(unit):]]

    runs, names = [], []
    for (name, direct, pull, stand_in), w0 in zip(cases, base):
        runs.append((merge(*(ssd_rest + direct + stand_in + [uniform(bf, mac_floor, [0, 0, -MAC_N])])), True))
        names.append(("weight only", name, None))
        for label, use in (("solid Mac", ("mac",)), ("solid Mac + rail", ("mac", "rail"))):
            lam = find_contact(C, w0, patches, pts, cx, pull, port, use)
            runs.append((merge(*(ssd_rest + direct + [{k: f * l for k, f in u.items()} for u, l in zip(unit, lam) if l > 1e-6])), True))
            names.append((label, name, lam))
    steps = solve(wd, "final", model, runs)

    # stress right at the clamped screw patches is an artefact of fixing them rigidly
    from scipy.spatial import cKDTree
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3.0
    tops = [int(np.argmin(np.linalg.norm(xyz - [cx + sx * 66.5, 118, s.WALL_TOP], axis=1))) for sx in (-1, 1)]
    weight = np.array([0, 0, -vol.sum() * RHO * 9810])
    out = dict(model=a.model, h=a.h, nodes=len(xyz), mass_g=round(vol.sum() * RHO * 1e6), patches=len(patches), runs=[])
    for (label, name, lam), (loads, _), st in zip(names, runs, steps):
        S, U = st["S"], st["U"]; vm = von_mises(S)
        layer = np.sqrt(np.clip(S[:, 1], 0, None) ** 2 + 3 * (S[:, 3] ** 2 + S[:, 4] ** 2))
        i, j = np.argmax(np.where(ok, vm, 0)), np.argmax(np.where(ok, layer, 0))
        side = 0.0 if lam is None else sum(l for l, p in zip(lam, patches) if p[0] == "mac" and abs(p[2][2]) < 0.5)
        out["runs"].append(dict(
            inside=label, case=name, move=round(float(np.linalg.norm(U, axis=1).max()), 3),
            pinch=round(float(U[tops[0], 0] - U[tops[1], 0]), 3), mac_side_push_N=round(float(side), 1),
            vm=round(float(vm[i]), 2), vm_at=xyz[i].round(0).tolist(), layer=round(float(layer[j]), 2), layer_at=xyz[j].round(0).tolist(),
            layer_p999=round(float(np.percentile(layer[ok], 99.9)), 2),
            margin=round(float(min(STRENGTH / vm[i], LAYER_STRENGTH / layer[j])), 1),
            balance=round(float(np.abs(st["RF"][fixed].sum(0) + sum(loads.values()) + weight).max()), 3)))
    np.savez_compressed(wd / "result.npz", xyz=xyz, cor=bf["cor"], names=[f"{l}|{m}" for l, m, _ in names],
                        U=np.array([t["U"] for t in steps], "f4"), S=np.array([t["S"] for t in steps], "f4"))
    (wd / "results.json").write_text(json.dumps(out, indent=1))
    print(a.model, out["nodes"], "nodes", out["mass_g"], "g", len(patches), "patches", round(time.time() - t0), "s")
    for r in out["runs"]:
        print(f"  {r['case']:30s} {r['inside']:17s} move {r['move']:.2f} pinch {r['pinch']:+.2f} mm | side push {r['mac_side_push_N']:5.1f} N | "
              f"layer {r['layer']:.2f} at {r['layer_at']} p99.9 {r['layer_p999']:.2f} | margin {r['margin']:4.1f} | balance {r['balance']}")


if __name__ == "__main__":
    main()
