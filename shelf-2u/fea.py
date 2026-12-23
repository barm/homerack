"""3D stress model of the 2U shelf, using the mesher and solver in ../mac-mini-shelf/fea.py.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py [--h 5] [--screws 2]

Same assumptions as the Mac shelves, but the layers here are horizontal: the shelf prints on its floor.
The floor is mostly infill, so by default it's modelled as a solid one of the same bending stiffness (counting only its
skins, 3 layers below and 5 above); --solid uses the drawn thickness.
Walls and ears count as solid, which is only true when sliced with --walls 6.
"""
import argparse, importlib.util, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import open_shelf as t
from build123d import export_step

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("shelf_fea", HERE.parent / "mac-mini-shelf" / "fea.py")
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)
TOP = (t.UNITS - 1) * t.U
SCREWS = {2: (t.UNIT_HOLES[0], TOP + t.UNIT_HOLES[-1]), 4: (t.UNIT_HOLES[0], t.UNIT_HOLES[-1], TOP + t.UNIT_HOLES[0], TOP + t.UNIT_HOLES[-1])}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h", type=float, default=5.0); ap.add_argument("--screws", type=int, choices=(2, 4), default=4); ap.add_argument("--solid", action="store_true")
    a = ap.parse_args(); t0 = time.time()
    if not a.solid:
        lo, hi = .6, 1.0; t.FLOOR = (12 * lo * hi / (lo + hi) * (t.FLOOR - (lo + hi) / 2) ** 2) ** (1 / 3)
    wd = HERE / "fea" / f"h{a.h:g}-{a.screws}{'-solid' if a.solid else ''}"; wd.mkdir(parents=True, exist_ok=True)
    export_step(t.shelf().solids()[0], str(wd / "body.step"))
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
    top = (nn[:, 2] > .99) & (np.abs(c[:, 2] - t.FLOOR) < .02)
    near = lambda y0, y1, half: top & (c[:, 1] > y0) & (c[:, 1] < y1) & (np.abs(c[:, 0]) < half)
    kg = lambda m, k: f.uniform(bf, m, [0, 0, -k * 9.81])
    one, two = kg(top, 1), kg(top, 3)
    back = f.uniform(bf, (nn[:, 1] < -.9) & (np.abs(c[:, 1] - t.INSIDE_D) < .02), [0, 30., 0])
    cases = [("1 kg spread out", [one]), ("3 kg spread out", [two]), ("1 kg, and 5 kg pressed at the back", [one, kg(near(t.INSIDE_D - 25, t.INSIDE_D, 40), 5.1)]),
             ("1 kg, and 5 kg in the middle", [one, kg(near(t.DEPTH / 2 - 25, t.DEPTH / 2 + 25, 40), 5.1)]),
             ("1 kg, and 5 kg on the front edge", [one, kg(near(0, 15, 40), 5.1)]), ("1 kg, and 30 N against the back wall", [one, back])]
    steps = f.solve(wd, "s", (xyz, tets, fixed), [(f.merge(*l), True) for _, l in cases])
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3
    print(f"floor {t.FLOOR:.1f} mm,", a.screws, "screws a side, h", a.h, len(xyz), "nodes", round(vol.sum() * f.RHO * 1e6), "g solid", round(time.time() - t0), "s")
    for (name, l), st in zip(cases, steps):
        S, D = st["S"], st["U"]
        vm, layer = f.von_mises(S), np.sqrt(np.clip(S[:, 2], 0, None) ** 2 + 3 * (S[:, 4] ** 2 + S[:, 5] ** 2))
        i, j = np.argmax(np.where(ok, vm, 0)), np.argmax(np.where(ok, layer, 0))
        total = sum((v for d in l for v in d.values()), np.zeros(3)) + [0, 0, -vol.sum() * f.RHO * 9810]
        print(f"  {name:37s} sags {-D[:, 2].min():.2f} mm | layer {layer[j]:.2f} at {xyz[j].round(0).tolist()} | overall {vm[i]:.2f} at {xyz[i].round(0).tolist()} | "
              f"margin {min(f.STRENGTH / vm[i], f.LAYER_STRENGTH / layer[j]):.1f} | balance {np.abs(st['RF'][fixed].sum(0) + total).max():.3f}")


if __name__ == "__main__":
    main()
