"""A plain 2U shelf, boxed in at the sides and back, as deep as a P1S can print.

    uv run --python 3.12 --with build123d open_shelf.py

Axes as in ../mac-mini-shelf/shelf.py: X = rack width, Y = depth (0 = front face), Z = up.
Unlike the other mounts this prints the way it's used, floor on the bed, so the back wall and the round corners need no
support. That's why the front has no bar across the top: it would be a 212 mm bridge.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac-mini-shelf"))
from build123d import *
from shelf import (EAR_BLEND, EAR_T, EAR_THICK_W, FACE_R, HOLE_X, PANEL_GAP, PANEL_W, SLOT_H, SLOT_W, THICK_T, U,
                   UNIT_HOLES, box)

UNITS = 2
HEIGHT = UNITS * U - PANEL_GAP
EDGE = EAR_THICK_W / 2
DEPTH, WALL, FLOOR = 248.0, 2.2, 8.0       # DEPTH is overall. WALL is five lines wide, so it prints solid; the floor is
                                           # thick for stiffness and mostly infill
BACK_H = 48.0                              # height of the back wall, floor included; the side walls slope down to it
CORNER_R = 18.0                            # rounds the two back corners, outside; the inside follows
FOOT_R = 5.0                               # rounds the inside corner between floor and walls
INSIDE_W, INSIDE_D = 2 * (EDGE - WALL), DEPTH - WALL
BEVEL, BEVEL_R = 2.5, 4.0                  # 45 degrees round the bottom, so it needs no support, curving into the walls
CABLE_W, CABLE_H = 50.0, 24.0              # opening in the back wall
VENTS = (42.0, 60.0, 78.0)                 # smaller ones either side of it


def plan(w, y0, y1, r):
    """Plan view w wide from y0 to y1, with its two back corners rounded."""
    sk = Pos(0, (y0 + y1) / 2) * Rectangle(w, y1 - y0)
    return fillet(sk.vertices().group_by(Axis.Y)[-1], r)


def shelf():
    ears = box(-PANEL_W / 2, PANEL_W / 2, 0, EAR_T, 0, HEIGHT)
    p = extrude(plan(2 * EDGE, 0, DEPTH, CORNER_R), HEIGHT) + ears
    p = fillet([e for e in p.edges().filter_by(Axis.Z) if abs((e @ .5).Y - EAR_T) < .01 and abs(abs((e @ .5).X) - EDGE) < .01], EAR_BLEND)
    p = fillet([e for e in p.edges().filter_by(Axis.Y) if abs(abs((e @ .5).X) - PANEL_W / 2) < .01], FACE_R)
    outline = lambda z: [
        e for e in p.edges() if abs(e.bounding_box().min.Z - z) < .01 and abs(e.bounding_box().max.Z - z) < .01
        and (e @ .5).Y > EAR_T + .01 and abs((e @ .5).X) <= EDGE + EAR_BLEND]
    p = chamfer(outline(0), BEVEL)
    p = fillet(outline(BEVEL), BEVEL_R)
    inside = Pos(0, 0, FLOOR) * extrude(plan(INSIDE_W, -20, INSIDE_D, CORNER_R - WALL), HEIGHT)
    p -= fillet([e for e in inside.edges().group_by(Axis.Z)[0] if (e @ .5).Y > -19], FOOT_R)
    slope = Polyline((THICK_T + 8, HEIGHT + 1), (THICK_T + 8, HEIGHT), (DEPTH - CORNER_R, BACK_H), (DEPTH + 1, BACK_H), (DEPTH + 1, HEIGHT + 1), close=True)
    p -= Pos(-EDGE - 1, 0, 0) * extrude(Plane.YZ * make_face(slope), 2 * EDGE + 2, dir=(1, 0, 0))
    through = lambda x, z, sketch: Pos(x, DEPTH, z) * Rot(90, 0, 0) * extrude(sketch, 2 * WALL, both=True)
    mid = FLOOR + 3 + CABLE_H / 2          # low enough for a plug in something lying on the floor
    p -= through(0, mid, RectangleRounded(CABLE_W, CABLE_H, 11))
    for x in VENTS:
        for sx in (-1, 1):
            p -= through(sx * x, mid, SlotOverall(CABLE_H, 10, rotation=90))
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
    export_step(p, str(out / "shelf-2u.step"))
    export_stl(p, str(out / "shelf-2u.stl"), tolerance=0.02, angular_tolerance=0.1)
    # ears at the back of the plate: the body is narrow enough to miss the cutter's corner at the front left
    export_stl(Rot(0, 0, 180) * p, str(out / "shelf-2u-print.stl"), tolerance=0.02, angular_tolerance=0.1)
    s = p.bounding_box().size
    print(f"shelf-2u: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3; inside {INSIDE_W:.0f} wide, {INSIDE_D:.0f} deep")
