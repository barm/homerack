"""1U mounts for an HDHomeRun Flex Duo and 8 UniFi Cat6A keystone couplers, styled like the Mac shelves.

    uv run --python 3.12 --with build123d network.py

Axes as in ../mac-mini-shelf/shelf.py: X = rack width, Y = depth (0 = front face, on the bed), Z = up.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac-mini-shelf"))
from build123d import *
from shelf import (EAR_BLEND, EAR_T, EAR_THICK_W, FACE_R, HOLE_X, PANEL_GAP, PANEL_W, SLOT_H, SLOT_W, THICK_T, U,
                   UNIT_HOLES, box, buttress, cradle, stadium_y)

HEIGHT = U - PANEL_GAP                     # z = 0 is the panel's bottom edge
EDGE = EAR_THICK_W / 2

# HDHomeRun Flex Duo, measured with calipers; the height includes 0.5 mm feet
HDHR_W, HDHR_D, HDHR_H = 97.0, 97.0, 19.5
CLEAR, WALL, LIP = 0.8, 4.0, 3.0
TRAY_T = 5.0                               # floor thickness
TRAY_W = HDHR_W + CLEAR + 2 * WALL
TRAY_Z = (HEIGHT - HDHR_H) / 2 - TRAY_T    # underside; centres the device in the panel
TRAY_END = THICK_T + HDHR_D + CLEAR

# Keystone couplers, upright. Measured: front face 14.5 x 16.1 mm, 16.8 mm wide at the white
# plastic sections. Ubiquiti gives 31.2 mm overall length. The lip and latch room are typical keystone figures, not measured: print coupon() first.
KEY_W, KEY_H = 14.8, 16.4                  # opening, 0.3 mm over the measured face
COUPLER_W = 16.8                           # widest point of the coupler
KEY_LIP, KEY_BODY = 2.0, COUPLER_W + 0.4   # panel left at the opening; clear width behind it
KEY_HOOK, KEY_LATCH = 1.5, 5.0             # extra room behind the panel for the fixed hook and the springy latch
KEY_PITCH = 19.2                           # leaves 2 mm walls between couplers

# Switch ports, scaled from a photo of the rack (UniFi Flex 2.5G 8): good to about 3 mm
PORT_1, PORT_PITCH = -85.5, 14.0
PORTS = [PORT_1 + i * PORT_PITCH for i in range(8)]
# One row. The couplers are wider than the port pitch, so they can't all line up: start as far left as the
# panel allows (3.4 mm of wall), which keeps the row as close to the ports as it goes.
ROW = [(-EDGE + 3.4 + KEY_BODY / 2 + i * KEY_PITCH, HEIGHT / 2) for i in range(8)]


def panel():
    p = box(-EDGE, EDGE, 0, THICK_T, 0, HEIGHT) + box(-PANEL_W / 2, PANEL_W / 2, 0, EAR_T, 0, HEIGHT)
    p = fillet([e for e in p.edges().filter_by(Axis.Z) if abs((e @ .5).Y - EAR_T) < .01 and abs(abs((e @ .5).X) - EDGE) < .01], EAR_BLEND)
    p = fillet([e for e in p.edges().filter_by(Axis.Y) if abs(abs((e @ .5).X) - PANEL_W / 2) < .01], FACE_R)
    for h in UNIT_HOLES:
        for sx in (-1, 1):
            p -= Pos(sx * HOLE_X, 0, h - PANEL_GAP / 2) * Rot(90, 0, 0) * extrude(SlotOverall(SLOT_W, SLOT_H), 20, both=True)
    return p


def add_tray(p, x0):
    """Open tray for the HDHomeRun with its left edge at x0. The device drops in; its ports face the back."""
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


def add_couplers(p, places):
    """Openings for upright couplers, latch at the top."""
    for x, z in places:
        p -= box(x - KEY_W / 2, x + KEY_W / 2, -1, THICK_T + 1, z - KEY_H / 2, z + KEY_H / 2)
        p -= box(x - KEY_BODY / 2, x + KEY_BODY / 2, KEY_LIP, THICK_T + 1, z - KEY_H / 2 - KEY_HOOK, z + KEY_H / 2 + KEY_LATCH)
    return p


def coupon():
    """One coupler opening on its own, to test the fit before printing the panel."""
    return add_couplers(box(-12, 12, 0, THICK_T, -13, 17), [(0, 0)])


MOUNTS = {
    "hdhomerun": lambda: add_tray(panel(), -TRAY_W / 2),
    "patch-panel": lambda: add_couplers(panel(), ROW),
    "coupler-test": coupon,
}


def export(name):
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    p = MOUNTS[name]()
    assert p.is_valid and len(p.solids()) == 1, (name, p.is_valid, len(p.solids()))
    export_step(p, str(out / f"{name}.step"))
    export_stl(p, str(out / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.06)
    bed = Rot(90, 0, 0) * p
    bed = Pos(0, 0, -bed.bounding_box().min.Z) * bed
    export_stl(bed, str(out / f"{name}-print.stl"), tolerance=0.01, angular_tolerance=0.06)
    s = p.bounding_box().size
    return f"{name}: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3"


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(export, MOUNTS):
            print(line)
