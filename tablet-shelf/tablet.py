"""2U open shelf for a tablet or e-reader lying flat. Print two to fill 4U.

    uv run --python 3.12 --with build123d tablet.py

Axes as in ../mac-mini-shelf/shelf.py: X = rack width, Y = depth (0 = front face, on the bed), Z = up.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac-mini-shelf"))
from build123d import *
from shelf import (EAR_BLEND, EAR_T, EAR_THICK_W, FACE_R, HOLE_X, PANEL_GAP, PANEL_W, SLOT_H, SLOT_W, THICK_T, U,
                   UNIT_HOLES, box, stadium_y)

UNITS = 2
HEIGHT = UNITS * U - PANEL_GAP
EDGE = EAR_THICK_W / 2
DEPTH = 180.0                              # an 11-inch iPad is 250 long: it balances on this, and sticks out at the back
WALL, FLOOR_T, FLOOR_Z = 3.0, 4.0, 2.5     # FLOOR_Z is the underside: room to flex above whatever is below
LIP, TOP_BAR = 6.0, 8.0                    # front lip above the floor, which stops things sliding out; bar across the top
WALL_BACK = 22.0                           # side walls slope down to this height at the back
INSIDE_W = 2 * (EDGE - WALL)
FLOOR_TOP = FLOOR_Z + FLOOR_T
SLOTS, SLOT_PITCH, VENT_W = 5, 40.0, 26.0


def shelf():
    p = box(-EDGE, EDGE, 0, THICK_T, 0, HEIGHT) + box(-PANEL_W / 2, PANEL_W / 2, 0, EAR_T, 0, HEIGHT)
    p = fillet([e for e in p.edges().filter_by(Axis.Z) if abs((e @ .5).Y - EAR_T) < .01 and abs(abs((e @ .5).X) - EDGE) < .01], EAR_BLEND)
    p = fillet([e for e in p.edges().filter_by(Axis.Y) if abs(abs((e @ .5).X) - PANEL_W / 2) < .01], FACE_R)
    side = Polyline((0, FLOOR_Z), (DEPTH, FLOOR_Z), (DEPTH, WALL_BACK), (THICK_T + 8, HEIGHT - 4), (0, HEIGHT - 4), close=True)
    tray = Pos(-EDGE, 0, 0) * extrude(Plane.YZ * make_face(side), 2 * EDGE, dir=(1, 0, 0))
    tray = fillet([e for e in tray.edges().filter_by(Axis.Y) if (e @ .5).Z < FLOOR_Z + .1], 3)
    inside = box(-INSIDE_W / 2, INSIDE_W / 2, THICK_T, DEPTH + 20, FLOOR_TOP, HEIGHT + 20)
    inside = fillet([e for e in inside.edges().filter_by(Axis.Y) if (e @ .5).Z < FLOOR_TOP + .1], 3)
    p += tray - inside
    z0, z1 = FLOOR_TOP + LIP, HEIGHT - TOP_BAR
    p -= Pos(0, 0, (z0 + z1) / 2) * Rot(90, 0, 0) * extrude(RectangleRounded(INSIDE_W, z1 - z0, 8), THICK_T + .01, both=True)
    for i in range(SLOTS):
        p -= Pos((i - (SLOTS - 1) / 2) * SLOT_PITCH, 0, 0) * stadium_y(VENT_W, THICK_T + 12, DEPTH - 14, FLOOR_TOP + 1)
    for unit in range(UNITS):
        for h in UNIT_HOLES:
            for sx in (-1, 1):
                p -= Pos(sx * HOLE_X, 0, unit * U + h - PANEL_GAP / 2) * Rot(90, 0, 0) * extrude(SlotOverall(SLOT_W, SLOT_H), 20, both=True)
    return p


if __name__ == "__main__":
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    p = shelf()
    assert p.is_valid and len(p.solids()) == 1, (p.is_valid, len(p.solids()))
    export_step(p, str(out / "tablet-shelf.step"))
    export_stl(p, str(out / "tablet-shelf.stl"), tolerance=0.02, angular_tolerance=0.1)
    bed = Rot(90, 0, 0) * p
    bed = Pos(0, 0, -bed.bounding_box().min.Z) * bed
    export_stl(bed, str(out / "tablet-shelf-print.stl"), tolerance=0.02, angular_tolerance=0.1)
    s = p.bounding_box().size
    print(f"tablet-shelf: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3, {INSIDE_W:.0f} mm wide inside")
