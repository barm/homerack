"""3D stress model of the tablet shelf, using the mesher and solver in ../mac-mini-shelf/fea.py.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py [--h 5] [--shelf kindle-shelf]

Same assumptions as the Mac shelves: solid plastic, four screws a side (--screws 2 for two). The iPad is taken as 0.7 kg with a case.
"""
import argparse, importlib.util, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import tablet as t
from build123d import export_step

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("shelf_fea", HERE.parent / "mac-mini-shelf" / "fea.py")
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)

TOP = (t.UNITS - 1) * t.U
SCREWS = {2: (t.UNIT_HOLES[0], TOP + t.UNIT_HOLES[-1]), 4: (t.UNIT_HOLES[0], t.UNIT_HOLES[-1], TOP + t.UNIT_HOLES[0], TOP + t.UNIT_HOLES[-1])}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h", type=float, default=5.0); ap.add_argument("--screws", type=int, choices=(2, 4), default=4); ap.add_argument("--shelf", choices=t.PARTS, default="ipad-shelf")
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"h{a.h:g}-{a.screws}-{a.shelf}"; wd.mkdir(parents=True, exist_ok=True)
    depth, rise = t.PARTS[a.shelf]; y0 = t.stop(a.shelf)
    export_step(t.shelf(a.shelf).solids()[0], str(wd / "body.step"))
    xyz, tets, _ = f.mesh(wd / "body.step", a.h, wd / "m.msh", h_min=1.0)
    tets = f.to_ccx_order(xyz, tets)
    vol = np.abs(np.einsum("ij,ij->i", np.cross(xyz[tets[:, 1]] - xyz[tets[:, 0]], xyz[tets[:, 2]] - xyz[tets[:, 0]]), xyz[tets[:, 3]] - xyz[tets[:, 0]])) / 6
    tets = tets[vol > 1e-4 * np.median(vol)]
    used = np.unique(tets); re = -np.ones(len(xyz), int); re[used] = np.arange(len(used)); xyz, tets = xyz[used], re[tets]
    bf = f.boundary_faces(xyz, tets); c, nn = bf["cen"], bf["n"]
    x, y, z = xyz.T
    fix = np.zeros(len(xyz), bool)
    for hx in (-t.HOLE_X, t.HOLE_X):
        for h in SCREWS[a.screws]:
            fix |= (np.hypot(x - hx, z - h + t.PANEL_GAP / 2) < 5.5) & (y < 1e-3)
    fixed = np.nonzero(fix)[0]
    top = (nn[:, 2] > .99) & (np.abs(c[:, 2] - t.FLOOR_TOP) < .02) & (c[:, 1] > t.THICK_T)
    ipad = f.uniform(bf, top & (np.abs(c[:, 0]) < 89), [0, 0, -0.7 * 9.81])
    back = f.uniform(bf, top & (c[:, 1] > y0 - 14) & (np.abs(c[:, 0]) < 40), [0, 0, -50.])
    middle = f.uniform(bf, top & (np.abs(c[:, 1] - depth / 2) < 25) & (np.abs(c[:, 0]) < 40), [0, 0, -50.])
    stop = f.uniform(bf, (nn[:, 1] < -.9) & (np.abs(c[:, 1] - y0) < .02) & (c[:, 2] > t.FLOOR_TOP), [0, 30., 0])
    cases = [("iPad's weight", [ipad]), ("and 50 N on the floor at the back", [ipad, back]), ("and 50 N in the middle", [ipad, middle]),
             ("and 30 N pushing on the back stop", [ipad, stop])]
    steps = f.solve(wd, "s", (xyz, tets, fixed), [(f.merge(*l), True) for _, l in cases])
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3
    print(a.shelf, a.screws, "screws a side, h", a.h, len(xyz), "nodes", round(vol.sum() * f.RHO * 1e6), "g solid", round(time.time() - t0), "s")
    for (name, l), st in zip(cases, steps):
        S, U = st["S"], st["U"]
        vm, layer = f.von_mises(S), np.sqrt(np.clip(S[:, 1], 0, None) ** 2 + 3 * (S[:, 3] ** 2 + S[:, 4] ** 2))
        i, j = np.argmax(np.where(ok, vm, 0)), np.argmax(np.where(ok, layer, 0))
        total = sum((v for d in l for v in d.values()), np.zeros(3)) + [0, 0, -vol.sum() * f.RHO * 9810]
        print(f"  {name:34s} sags {-U[:, 2].min():.2f} mm | layer {layer[j]:.2f} at {xyz[j].round(0).tolist()} | overall {vm[i]:.2f} | "
              f"margin {min(f.STRENGTH / vm[i], f.LAYER_STRENGTH / layer[j]):.1f} | balance {np.abs(st['RF'][fixed].sum(0) + total).max():.3f}")


if __name__ == "__main__":
    main()
