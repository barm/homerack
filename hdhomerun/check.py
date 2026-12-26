"""Fit checks for the HDHomeRun mount.

    uv run --python 3.12 --with build123d check.py
"""
import tray as t
from build123d import *
from rack import RACK_OPENING


def vol(a, b):
    r = a & b
    return round(sum(q.volume for q in r.solids()), 2) if r else 0


def device(top=0.0):
    """The HDHomeRun in place. top extends it upward, for the path it drops in by."""
    x, z = t.TRAY_X + t.WALL + t.CLEAR / 2, t.TRAY_Z + t.TRAY_T + .01
    return t.box(x, x + t.HDHR_W, t.THICK_T + t.CLEAR / 2, t.THICK_T + t.CLEAR / 2 + t.HDHR_D, z, z + t.HDHR_H + top)


def main():
    p = t.mount()
    b, behind = p.bounding_box(), (p & t.box(-200, 200, t.EAR_T + 1e-5, 200, -100, 100)).bounding_box()
    side = RACK_OPENING / 2 - max(abs(behind.min.X), behind.max.X)
    checks = [("one valid solid", p.is_valid and len(p.solids()) == 1),
              (f"clears the rack rails ({side:.2f} mm a side)", side > 0.4),
              ("stays inside 1U", b.min.Z > -.01 and b.max.Z < t.HEIGHT + .01),
              ("the HDHomeRun fits and drops straight in", vol(p, device(60)) == 0),
              ("it can't slide out of the back", vol(p, Pos(0, 1, 0) * device()) > 0)]
    for name, ok in checks:
        print("ok  " if ok else "FAIL", name)
    raise SystemExit(not all(ok for _, ok in checks))


if __name__ == "__main__":
    main()
