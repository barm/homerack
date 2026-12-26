"""3D stress model of the switch mount, using the mesher and solver in ../common/stress.py.

    uv run --python 3.12 --with build123d --with gmsh --with scipy --with quadprog fea.py [--h 4]

Two screws a side hold the panel. The switch is weight only (395 g per its spec sheet) and adds no stiffness of its own.
"""
import argparse, json, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import switch_tray as t  # first: it adds ../common to the path
import stress as f
from build123d import export_step

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h", type=float, default=4.0)
    a = ap.parse_args(); t0 = time.time()
    wd = HERE / "fea" / f"h{a.h:g}"; wd.mkdir(parents=True, exist_ok=True)
    export_step(t.mount().solids()[0], str(wd / "body.step"))
    xyz, tets, _ = f.mesh(wd / "body.step", a.h, wd / "m.msh", h_min=0.8)
    tets = f.to_ccx_order(xyz, tets)
    vol = np.abs(np.einsum("ij,ij->i", np.cross(xyz[tets[:, 1]] - xyz[tets[:, 0]], xyz[tets[:, 2]] - xyz[tets[:, 0]]), xyz[tets[:, 3]] - xyz[tets[:, 0]])) / 6
    tets = tets[vol > 1e-4 * np.median(vol)]
    used = np.unique(tets); re = -np.ones(len(xyz), int); re[used] = np.arange(len(used)); xyz, tets = xyz[used], re[tets]
    bf = f.boundary_faces(xyz, tets); c, nn = bf["cen"], bf["n"]
    x, y, z = xyz.T
    fix = np.zeros(len(xyz), bool)
    for hx in (-t.HOLE_X, t.HOLE_X):
        for h in (t.UNIT_HOLES[0], t.UNIT_HOLES[-1]):
            fix |= (np.hypot(x - hx, z - h + t.PANEL_GAP / 2) < 5.5) & (y < 1e-3)
    fixed = np.nonzero(fix)[0]
    load = lambda m, v: f.uniform(bf, m, v)
    up, back = nn[:, 2] > .99, (nn[:, 1] > .99) & (np.abs(c[:, 1] - t.EAR_T) < .02)
    floor = up & (np.abs(c[:, 2] - t.FLOOR) < .02)
    feet = floor & (np.abs(c[:, 0]) > t.FEET[0]) & (np.abs(c[:, 0]) < t.FEET[1])
    rest = [load(feet, [0, 0, -.395 * 9.81])]
    rim = up & (np.abs(c[:, 2] - t.FLOOR - t.RIM_H) < .02)
    corner = lambda s: (nn[:, 1] < -.5) & (s * nn[:, 0] < -.5) & (s * c[:, 0] > t.LIP_X) & (c[:, 1] > t.Y1 - t.CORNER) & (c[:, 2] > t.FLOOR + t.ROOT_R)
    # the switch is rigid, so it leans on the ends of the bar above it, and on the sill next to the port
    above = lambda s: back & (np.abs(s * c[:, 0] - 86) < 6) & (c[:, 2] > t.FLOOR + t.WINDOW[3]) & (c[:, 2] < t.FLOOR + t.SWITCH_H)
    below = back & (np.abs(c[:, 0] - t.PORTS[5]) < 12) & (c[:, 2] < t.FLOOR + t.WINDOW[2] + .5) & (c[:, 2] > t.FLOOR)
    bar = (nn[:, 1] < -.99) & (np.abs(c[:, 0]) < 10) & (c[:, 1] < .02) & (c[:, 2] > t.FLOOR + t.WINDOW[3])
    # the rear corners wedge the walls apart: each takes half the push at 45 degrees
    cases = [("everyday weight", []),
             ("20 N of cables hanging in front", [load(floor & (c[:, 1] < t.Y0 + 8), [0, 0, -20.])]),
             ("50 N press on the back edge", [load(rim & (np.abs(c[:, 0]) < 25), [0, 0, -50.])]),
             ("50 N pushing a plug in", [load(corner(s), [s * 25., 25., 0]) for s in (-1, 1)]),
             ("50 N pulling a plug out", [load(above(1), [0, -13., 0]), load(above(-1), [0, -13., 0]), load(below, [0, -24., 0])]),
             ("10 N pull on the bar above", [load(bar, [0, -10., 0])])]
    steps = f.solve(wd, "s", (xyz, tets, fixed), [(f.merge(*(rest + l)), True) for _, l in cases])
    ok = cKDTree(xyz[fixed]).query(xyz)[0] > 3
    mass = vol.sum() * f.RHO * 1e6
    print("unifi-switch h", a.h, len(xyz), "nodes", round(mass), "g solid", round(time.time() - t0), "s")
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
