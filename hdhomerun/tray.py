"""A 1U mount for an HDHomeRun Flex Duo.

    uv run --python 3.12 --with build123d tray.py

The tray is the Mac shelf's cradle, remixed from "Mac Mini M4 10 Inch Rack (New Versions!)" by Sp3lllz, licensed
CC BY-NC 4.0: https://www.printables.com/model/1154323-mac-mini-m4-10-inch-rack-new-versions
So this folder has the same license.

Axes as in ../common/rack.py: X = rack width, Y = depth (0 = front face, on the bed), Z = up; z = 0 is the panel's bottom edge.
"""
import sys
from pathlib import Path

from build123d import *

for folder in ("mac-mini-shelf", "common"):
    sys.path.insert(1, str(Path(__file__).resolve().parent.parent / folder))
from rack import EAR_T, HOLE_X, PANEL_GAP, THICK_T, U, UNIT_HOLES, box, buttress, panel_1u, stadium_y  # noqa: E402,F401
from shelf import cradle  # noqa: E402

HEIGHT = U - PANEL_GAP

# HDHomeRun Flex Duo, measured with calipers; the height includes 0.5 mm feet
HDHR_W, HDHR_D, HDHR_H = 97.0, 97.0, 19.5
CLEAR, WALL, LIP = 0.4, 4.0, 3.0             # clearance is the total, so 0.2 mm a side
TRAY_T = 5.0                               # floor thickness
TRAY_W = HDHR_W + CLEAR + 2 * WALL
TRAY_Z = (HEIGHT - HDHR_H) / 2 - TRAY_T    # underside; centres the device in the panel
TRAY_X = -TRAY_W / 2                       # left edge; the tray sits in the middle
TRAY_END = THICK_T + HDHR_D + CLEAR


def mount():
    """1U panel with an open tray. The HDHomeRun drops in; its ports face the back."""
    p, x0 = panel_1u(), TRAY_X
    x1, xm, floor = x0 + TRAY_W, x0 + TRAY_W / 2, TRAY_Z + TRAY_T
    depth, top = TRAY_END + LIP + 3.7, floor + HDHR_H
    t = Pos(0, 0, TRAY_Z + 2) * cradle(x0, x1, depth, 5, 2, (0, 0), top - TRAY_Z - 2)     # cradle() starts at z = -2
    px0, px1 = x0 + WALL, x1 - WALL
    plan = Polyline((px0, THICK_T), (px1, THICK_T), (px1, TRAY_END), (px1 - LIP, TRAY_END + LIP), (px1 - LIP, depth + 5),
                    (px0 + LIP, depth + 5), (px0 + LIP, TRAY_END + LIP), (px0, TRAY_END), close=True)
    p += t - Pos(0, 0, floor) * extrude(make_face(plan), 60)
    for x, inward in ((x0, 1), (x1, -1)):
        p += buttress(x, inward, 6.0, 2, 0, TRAY_Z, 65)
    p -= Pos(0, 0, floor) * extrude(make_face(plan), 60)
    # front window, floor opening and side slots
    p -= Pos(xm, 0, floor + HDHR_H / 2) * Rot(90, 0, 0) * extrude(SlotOverall(HDHR_W - 2 * LIP, HDHR_H - 2 * LIP), 15, both=True)
    p -= Pos(xm, 0, TRAY_Z - 1) * stadium_y(HDHR_W * 0.74, THICK_T + 6, TRAY_END - 6, TRAY_T + 2)
    h = top - floor - 10
    return p - Pos(x0 - 1, 0, floor + 4 + h / 2) * Rot(0, 90, 0) * stadium_y(h, THICK_T + 28, TRAY_END - 10, TRAY_W + 2)


if __name__ == "__main__":
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    p = mount()
    assert p.is_valid and len(p.solids()) == 1, (p.is_valid, len(p.solids()))
    export_step(p, str(out / "hdhomerun.step"))
    export_stl(p, str(out / "hdhomerun.stl"), tolerance=0.01, angular_tolerance=0.06)
    bed = Rot(90, 0, 0) * p
    export_stl(Pos(0, 0, -bed.bounding_box().min.Z) * bed, str(out / "hdhomerun-print.stl"), tolerance=0.01, angular_tolerance=0.06)
    s = p.bounding_box().size
    print(f"hdhomerun: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3")
