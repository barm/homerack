"""3D stress model of the network mounts, using the mesher and solver in ../mac-mini-shelf/fea.py.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py MOUNT [--h 4]

Same assumptions as the Mac shelves. The HDHomeRun is weight only (0.3 kg, a guess), and two screws a side
hold the panel. Coupler loads go into the ledge they
lock onto, and the weight of rear cables into the shelf.
"""
import argparse, importlib.util, json, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import network as n
from build123d import export_step

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("shelf_fea", HERE.parent / "mac-mini-shelf" / "fea.py")
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mount"); ap.add_argument("--h", type=float, default=4.0)
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"{a.mount}_h{a.h:g}"; wd.mkdir(parents=True, exist_ok=True)
    export_step(n.MOUNTS[a.mount]().solids()[0], str(wd / "body.step"))
    xyz, tets, _ = f.mesh(wd / "body.step", a.h, wd / "m.msh", h_min=0.8)
    tets = f.to_ccx_order(xyz, tets)
    vol = np.abs(np.einsum("ij,ij->i", np.cross(xyz[tets[:, 1]] - xyz[tets[:, 0]], xyz[tets[:, 2]] - xyz[tets[:, 0]]), xyz[tets[:, 3]] - xyz[tets[:, 0]])) / 6
    tets = tets[vol > 1e-4 * np.median(vol)]
    used = np.unique(tets); re = -np.ones(len(xyz), int); re[used] = np.arange(len(used)); xyz, tets = xyz[used], re[tets]
    bf = f.boundary_faces(xyz, tets); c, nn = bf["cen"], bf["n"]
    x, y, z = xyz.T
    fix = np.zeros(len(xyz), bool)
    for hx in (-n.HOLE_X, n.HOLE_X):
        for h in (n.UNIT_HOLES[0], n.UNIT_HOLES[-1]):
            fix |= (np.hypot(x - hx, z - h + n.PANEL_GAP / 2) < 5.5) & (y < 1e-3)
    fixed = np.nonzero(fix)[0]
    load = lambda m, v: f.uniform(bf, m, v)
    rest, cases = [], []
    if a.mount == "hdhomerun":
        x0 = -n.TRAY_W / 2
        inside = (c[:, 0] > x0) & (c[:, 0] < x0 + n.TRAY_W)
        up = inside & (nn[:, 2] > .99) & (np.abs(c[:, 2] - n.TRAY_Z - n.TRAY_T) < .02) & (c[:, 1] > n.THICK_T)
        rest = [load(up, [0, 0, -0.3 * 9.81])]
        lips = inside & (nn[:, 1] < -.3) & (c[:, 1] > n.TRAY_END - 1) & (c[:, 2] > n.TRAY_Z + n.TRAY_T + 1)
        cases += [("everyday weight", []), ("50 N press on the back edge", [load(up & (c[:, 1] > n.TRAY_END - 6), [0, 0, -50.])]),
                  ("30 N yank on the coax", [load(lips, [0, 30., 0])])]
    if a.mount == "patch-panel":
        places = n.ROW
        near = lambda p: (np.abs(c[:, 0] - p[0]) < n.KEY_BODY / 2) & (c[:, 2] > n.KEY_Z - 1.5) & (c[:, 2] < n.KEY_Z + n.COUPLER_H + 5)
        # pulling forward: ribs on the ledge's back face; pushing in: hook and latch on its front face
        ribs = [near(p) & (nn[:, 1] > .99) & (np.abs(c[:, 1] - n.KEY_STOP) < .02) & (np.abs(c[:, 0] - p[0]) > n.KEY_W / 2) for p in places]
        catch = [near(p) & (nn[:, 1] < -.99) & (np.abs(c[:, 1] - n.KEY_STOP + n.LEDGE) < .02) & (np.abs(c[:, 0] - p[0]) < 5.2) for p in places]
        tail = lambda p: near(p) & (nn[:, 2] > .99) & (np.abs(c[:, 2] - n.KEY_Z + n.GAP) < .02) & (c[:, 1] > n.COUPLER_D - 6)
        mid = 5
        cases += [("40 N pulling one plug forward", [load(ribs[mid], [0, -40., 0])]),
                  ("40 N pushing one plug in", [load(catch[mid], [0, 40., 0])]),
                  ("90 N on all 9 cables", [load(m, [0, -10., 0]) for m in ribs]),
                  ("20 N down on one rear cable", [load(tail(places[mid]), [0, 0, -20.])]),
                  ("45 N down across all rear cables", [load(tail(p), [0, 0, -5.]) for p in places])]
    steps = f.solve(wd, "s", (xyz, tets, fixed), [(f.merge(*(rest + l)) if rest + l else {}, True) for _, l in cases])
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3
    mass = vol.sum() * f.RHO * 1e6
    print(a.mount, "h", a.h, len(xyz), "nodes", round(mass), "g solid", round(time.time() - t0), "s")
    out = {}
    for (name, l), st in zip(cases, steps):
        S, D = st["S"], np.linalg.norm(st["U"], axis=1)
        vm, layer = f.von_mises(S), np.sqrt(np.clip(S[:, 1], 0, None) ** 2 + 3 * (S[:, 3] ** 2 + S[:, 4] ** 2))
        i, j = np.argmax(np.where(ok, vm, 0)), np.argmax(np.where(ok, layer, 0))
        total = sum((v for d in rest + l for v in d.values()), np.zeros(3)) + [0, 0, -vol.sum() * f.RHO * 9810]
        out[name] = dict(move=float(D.max()), layer=float(layer[j]), at=xyz[j].round(0).tolist(), vm=float(vm[i]), vm_at=xyz[i].round(0).tolist(),
                         margin=float(min(f.STRENGTH / vm[i], f.LAYER_STRENGTH / layer[j])), balance=float(np.abs(st["RF"][fixed].sum(0) + total).max()))
        o = out[name]
        print(f"  {name:31s} move {o['move']:.2f} mm | layer {o['layer']:.2f} at {o['at']} | overall {o['vm']:.2f} at {o['vm_at']} | margin {o['margin']:.1f} | balance {o['balance']:.3f}")
    (wd / "results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
