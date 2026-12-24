"""3D stress model of the three-Mac mount, using the mesher and solver in ../mac-mini-shelf/fea.py.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py [--h 4] [--screws 2]

Same assumptions as the Mac shelves: PETG at E 1500 MPa, 40 MPa along the layers and 15 between them, layers stacked
along Y. Walls count as solid, so slice with --walls 5. The Macs only add load; in reality they also stiffen the mount.
Cable forces go entirely onto the top bar, though the floor's curve takes about half.
"""
import argparse, importlib.util, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import trio as t
from build123d import export_step

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("shelf_fea", HERE.parent / "mac-mini-shelf" / "fea.py")
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h", type=float, default=4.0); ap.add_argument("--screws", type=int, choices=(1, 2), default=2)
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"h{a.h:g}-{a.screws}"; wd.mkdir(parents=True, exist_ok=True)
    export_step(t.shelf().solids()[0], str(wd / "body.step"))
    xyz, tets, _ = f.mesh(wd / "body.step", a.h, wd / "m.msh", h_min=1.0)
    tets = f.to_ccx_order(xyz, tets)
    vol = np.abs(np.einsum("ij,ij->i", np.cross(xyz[tets[:, 1]] - xyz[tets[:, 0]], xyz[tets[:, 2]] - xyz[tets[:, 0]]), xyz[tets[:, 3]] - xyz[tets[:, 0]])) / 6
    tets = tets[vol > 1e-4 * np.median(vol)]
    used = np.unique(tets); re = -np.ones(len(xyz), int); re[used] = np.arange(len(used)); xyz, tets = xyz[used], re[tets]
    bf = f.boundary_faces(xyz, tets); c, n = bf["cen"], bf["n"]
    x, y, z = xyz.T
    fix = np.zeros(len(xyz), bool)
    for hx in (-t.HOLE_X, t.HOLE_X):
        for h in (t.HOLES[0], t.HOLES[-1]) if a.screws == 2 else t.HOLES[:1]:
            fix |= (np.hypot(x - hx, z - h) < 5.5) & (y < 1e-3)
    fixed = np.nonzero(fix)[0]

    floor = (n[:, 2] > .99) & (np.abs(c[:, 2] - t.Z0 - t.FLOOR) < .02)
    bay = lambda i: (c[:, 0] > t.bay_x(i)[1] - .4) & (c[:, 0] < t.bay_x(i)[1] + t.BODY_H + .5)
    high = lambda z1: (c[:, 2] > t.CZ + 46) & (c[:, 2] < z1)
    weight = [f.uniform(bf, floor & bay(i), [0, 0, -f.MAC_N]) for i in range(t.BAYS)]
    bar = lambda i: (n[:, 1] < -.9) & (np.abs(c[:, 1] - t.Y1) < .02) & high(t.CZ + 58) & bay(i)
    front = lambda i: (n[:, 1] > .9) & (np.abs(c[:, 1] - t.Y0) < .02) & high(t.CZ + 58) & bay(i)
    edge = (n[:, 2] > .9) & (np.abs(c[:, 2] - t.TOP) < .02) & (c[:, 1] > t.Y1) & (np.abs(c[:, 0]) < 35)
    wall = (n[:, 0] < -.9) & (np.abs(c[:, 0] + t.BAY / 2 + t.WALL) < .02) & (c[:, 2] > t.TOP - 14) & (np.abs(c[:, 1] - t.CY) < 25)
    cases = [("three Macs", []), ("50 N yank on the middle Mac's cables", [f.uniform(bf, bar(1), [0, 50., 0])]),
             ("50 N yank on an outer Mac's cables", [f.uniform(bf, bar(2), [0, 50., 0])]),
             ("50 N push on the middle Mac's cables", [f.uniform(bf, front(1), [0, -50., 0])]),
             ("50 N press on the top rear bar", [f.uniform(bf, edge, [0, 0, -50.])]),
             ("30 N sideways on top of a divider", [f.uniform(bf, wall, [30., 0, 0])])]
    steps = f.solve(wd, "s", (xyz, tets, fixed), [(f.merge(*weight, *l), True) for _, l in cases])
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3
    print(a.screws, "screw(s) a side, h", a.h, len(xyz), "nodes", round(vol.sum() * f.RHO * 1e6), "g solid", round(time.time() - t0), "s")
    for (name, l), st in zip(cases, steps):
        S, D = st["S"], st["U"]
        vm, layer = f.von_mises(S), np.sqrt(np.clip(S[:, 1], 0, None) ** 2 + 3 * (S[:, 3] ** 2 + S[:, 4] ** 2))
        i, j = np.argmax(np.where(ok, vm, 0)), np.argmax(np.where(ok, layer, 0))
        total = sum((v for d in weight + l for v in d.values()), np.zeros(3)) + [0, 0, -vol.sum() * f.RHO * 9810]
        print(f"  {name:37s} moves {np.linalg.norm(D, axis=1).max():.2f} mm | layer {layer[j]:.2f} at {xyz[j].round(0).tolist()} | overall {vm[i]:.2f} at {xyz[i].round(0).tolist()} | "
              f"margin {min(f.STRENGTH / vm[i], f.LAYER_STRENGTH / layer[j]):.1f} | balance {np.abs(st['RF'][fixed].sum(0) + total).max():.3f}")
    np.savez_compressed(wd / "result.npz", xyz=xyz, cor=bf["cor"], names=[k for k, _ in cases], U=np.array([s["U"] for s in steps], "f4"), S=np.array([s["S"] for s in steps], "f4"))


if __name__ == "__main__":
    main()
