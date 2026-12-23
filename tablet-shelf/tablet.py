"""2U shelves for an iPad Pro 11 and a Kindle Paperwhite, lying flat, each printed in one piece.

    uv run --python 3.12 --with build123d tablet.py

Axes as in ../mac-mini-shelf/shelf.py: X = rack width, Y = depth (0 = front face, on the bed), Z = up.
The iPad's shelf is as deep as a P1S can print (250 mm), so the iPad sticks out a little at the front. A full-height
back would be a 212 mm bridge; instead the floor turns up at 45 degrees, which prints without support.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac-mini-shelf"))
from build123d import *
from shelf import (EAR_BLEND, EAR_T, EAR_THICK_W, FACE_R, HOLE_X, PANEL_GAP, PANEL_W, SLOT_H, SLOT_W, THICK_T, U,
                   UNIT_HOLES, box, stadium_y)

UNITS = 2
HEIGHT = UNITS * U - PANEL_GAP
EDGE = EAR_THICK_W / 2
WALL, FLOOR_T, FLOOR_Z = 3.0, 4.0, 9.0     # FLOOR_Z is the underside, with room for the ribs and 2 mm to flex
FLOOR_TOP = FLOOR_Z + FLOOR_T
INSIDE_W = 2 * (EDGE - WALL)
RIB_H, RIB_T, RIB_PITCH = 7.0, 3.0, 80.0   # ribs across the underside, sloped at 45 degrees in front
TOP_BAR = 8.0                              # across the top of the front opening
# The back edge, up from the floor: a short square step that stops the tablet, a 45 degree slope, and a flat top
STEP, TOP_T = 3.0, 3.0
PARTS = {"ipad-shelf": (248.0, 14.0), "kindle-shelf": (212.0, 20.0)}       # total depth, and height of the back edge above the floor
WALL_ABOVE = 14.0                          # side walls slope down to this much above the back edge
SLOTS, SLOT_PITCH, VENT_W = 5, 40.0, 24.0
CABLE_W, CABLE_DROP = 36.0, 1.5            # gap in the back edge for a USB-C plug, cut slightly into the floor


def stop(name):
    """Depth at which the tablet meets the back edge."""
    depth, rise = PARTS[name]
    return depth - TOP_T - (rise - STEP)


def shelf(name):
    depth, rise = PARTS[name]
    low = FLOOR_TOP + rise + WALL_ABOVE
    p = box(-EDGE, EDGE, 0, THICK_T, 0, HEIGHT) + box(-PANEL_W / 2, PANEL_W / 2, 0, EAR_T, 0, HEIGHT)
    p = fillet([e for e in p.edges().filter_by(Axis.Z) if abs((e @ .5).Y - EAR_T) < .01 and abs(abs((e @ .5).X) - EDGE) < .01], EAR_BLEND)
    p = fillet([e for e in p.edges().filter_by(Axis.Y) if abs(abs((e @ .5).X) - PANEL_W / 2) < .01], FACE_R)
    along = lambda pts, half: Pos(-half, 0, 0) * extrude(Plane.YZ * make_face(Polyline(*pts, close=True)), 2 * half, dir=(1, 0, 0))
    p += along([(0, FLOOR_Z), (depth, FLOOR_Z), (depth, low), (THICK_T + 8, HEIGHT - 4), (0, HEIGHT - 4)], EDGE) \
        - box(-INSIDE_W / 2, INSIDE_W / 2, THICK_T, depth + 20, FLOOR_TOP, HEIGHT + 20)
    # the front opening is level with the floor, so the tablet can lie flat and stick out
    z1 = HEIGHT - TOP_BAR
    p -= Pos(0, 0, (FLOOR_TOP + z1) / 2) * Rot(90, 0, 0) * extrude(RectangleRounded(INSIDE_W, z1 - FLOOR_TOP, 8), THICK_T + .01, both=True)
    y0 = stop(name)
    edge = along([(y0, FLOOR_TOP - .5), (y0, FLOOR_TOP + STEP), (depth - TOP_T, FLOOR_TOP + rise), (depth, FLOOR_TOP + rise), (depth, FLOOR_TOP - .5)], EDGE - 1)
    gap = Pos(0, 0, FLOOR_TOP + 25 - CABLE_DROP) * Rot(90, 0, 0) * extrude(RectangleRounded(CABLE_W, 50, 4), 400, both=True)
    p = p + edge - (gap & box(-CABLE_W, CABLE_W, y0 - 2, depth + 5, 0, HEIGHT))
    n, start = round(depth / RIB_PITCH), THICK_T
    for y in [depth * (i + 1) / n for i in range(n)]:
        front = y - RIB_H - RIB_T
        end = min(front, y0 - 4) - 2
        for i in range(SLOTS):
            p -= Pos((i - (SLOTS - 1) / 2) * SLOT_PITCH, 0, 0) * stadium_y(VENT_W, start + 8, end, FLOOR_TOP + 1)
        p += along([(front, FLOOR_Z + .01), (y - RIB_T, FLOOR_Z - RIB_H), (y, FLOOR_Z - RIB_H), (y, FLOOR_Z + .01)], EDGE)
        start = y
    for unit in range(UNITS):
        for h in UNIT_HOLES:
            for sx in (-1, 1):
                p -= Pos(sx * HOLE_X, 0, unit * U + h - PANEL_GAP / 2) * Rot(90, 0, 0) * extrude(SlotOverall(SLOT_W, SLOT_H), 20, both=True)
    return p


def export(name):
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    p = shelf(name)
    assert p.is_valid and len(p.solids()) == 1, (name, p.is_valid, len(p.solids()))
    export_step(p, str(out / f"{name}.step"))
    export_stl(p, str(out / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.1)
    bed = Rot(90, 0, 0) * p
    bed = Pos(0, 0, -bed.bounding_box().min.Z) * bed
    export_stl(bed, str(out / f"{name}-print.stl"), tolerance=0.02, angular_tolerance=0.1)
    s = p.bounding_box().size
    return f"{name}: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3, tablet stops at {stop(name):.0f} mm"


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as pool:
        for line in pool.map(export, PARTS):
            print(line)
