"""3D stress model of the HDHomeRun mount, using the mesher and solver in ../common/stress.py.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py [--h 4]

Same assumptions as the Mac shelves. The HDHomeRun is weight only (0.3 kg, a guess), and two screws a side hold the panel.
"""
import argparse, json, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import tray as n  # first: it adds ../common to the path
import stress as f
from build123d import export_step

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h", type=float, default=4.0)
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"h{a.h:g}"; wd.mkdir(parents=True, exist_ok=True)
    export_step(n.mount().solids()[0], str(wd / "body.step"))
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
    x0 = n.TRAY_X
    inside = (c[:, 0] > x0) & (c[:, 0] < x0 + n.TRAY_W)
    up = inside & (nn[:, 2] > .99) & (np.abs(c[:, 2] - n.TRAY_Z - n.TRAY_T) < .02) & (c[:, 1] > n.THICK_T)
    rest = [load(up, [0, 0, -0.3 * 9.81])]
    lips = inside & (nn[:, 1] < -.3) & (c[:, 1] > n.TRAY_END - 1) & (c[:, 2] > n.TRAY_Z + n.TRAY_T + 1)
    cases = [("everyday weight", []), ("50 N press on the back edge", [load(up & (c[:, 1] > n.TRAY_END - 6), [0, 0, -50.])]),
             ("30 N yank on the coax", [load(lips, [0, 30., 0])])]
    steps = f.solve(wd, "s", (xyz, tets, fixed), [(f.merge(*(rest + l)), True) for _, l in cases])
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3
    mass = vol.sum() * f.RHO * 1e6
    print("hdhomerun h", a.h, len(xyz), "nodes", round(mass), "g solid", round(time.time() - t0), "s")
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
