"""Fit checks for the network mounts.

    uv run --python 3.12 --with build123d check.py
"""
import network as n
from build123d import *
from shelf import RACK_OPENING


def vol(a, b):
    r = a & b
    return round(sum(q.volume for q in r.solids()), 2) if r else 0


def device(x0, top=0.0):
    x, z = x0 + n.WALL + n.CLEAR / 2, n.TRAY_Z + n.TRAY_T + .01
    return n.box(x, x + n.HDHR_W, n.THICK_T + n.CLEAR / 2, n.THICK_T + n.CLEAR / 2 + n.HDHR_D, z, z + n.HDHR_H + top)


def couplers(places):
    """Bodies behind the lip, with 40 mm behind the panel for the rear plug and its boot."""
    out = [n.box(x - 8, x + 8, n.KEY_LIP + .05, 31.2, z - 8, z + 8) for x, z in places]
    return out, [n.box(x - 7, x + 7, 31.2, 71, z - 6, z + 6) for x, z in places]


def main():
    failed = []

    def check(name, ok):
        print("ok  " if ok else "FAIL", name)
        if not ok:
            failed.append(name)

    built = {k: f() for k, f in n.MOUNTS.items()}
    trays = {"hdhomerun": -n.TRAY_W / 2, "combined": n.EDGE - n.TRAY_W}
    rows = {"patch-panel": n.STAGGERED, "combined": n.BLOCK}
    for k, p in built.items():
        check(f"{k}: one valid solid", p.is_valid and len(p.solids()) == 1)
        if k == "coupler-test":
            continue
        b = (p & n.box(-200, 200, n.EAR_T + 1e-5, 200, -100, 100)).bounding_box()
        side = RACK_OPENING / 2 - max(abs(b.min.X), b.max.X)
        check(f"{k}: clears the rack rails ({side:.2f} mm a side)", side > 0.4)
        check(f"{k}: stays inside 1U", p.bounding_box().min.Z > -.01 and p.bounding_box().max.Z < n.HEIGHT + .01)
    for k, x0 in trays.items():
        check(f"{k}: HDHomeRun fits and drops straight in", vol(built[k], device(x0, 60)) == 0)
    for k, places in rows.items():
        bodies, plugs = couplers(places)
        check(f"{k}: couplers and rear plugs clear the mount", all(vol(built[k], b) == 0 for b in bodies + plugs))
        check(f"{k}: couplers don't touch each other", all(vol(a, b) == 0 for i, a in enumerate(bodies) for b in bodies[:i]))
        if k in trays:
            check(f"{k}: couplers clear the HDHomeRun", all(vol(device(trays[k]), b) == 0 for b in bodies + plugs))
        off = [round(x - q, 1) for (x, _), q in zip(places, n.PORTS)]
        print(f"     {k}: coupler minus switch port, mm: {off}")
    raise SystemExit(f"{len(failed)} check(s) failed" if failed else 0)


if __name__ == "__main__":
    main()
