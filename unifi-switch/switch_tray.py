"""A 1U mount for a UniFi Flex 2.5G 8 switch (USW-Flex-2.5G-8, 212.9 x 76 mm), ports to the front.

    uv run --python 3.12 --with build123d switch_tray.py

The switch drops in from above. The walls wrap round its rear corners, so it can't slide back when a plug goes in, and the
window is smaller than its front, so it can't come forward when one is pulled out.

Axes as in ../common/rack.py: X = rack width, Y = depth (0 = front face, on the bed), Z = up; z = 0 is the panel's bottom edge.
"""
import sys
from pathlib import Path

from build123d import *

sys.path.insert(1, str(Path(__file__).resolve().parent.parent / "common"))
from rack import EAR_BLEND, EAR_T, EAR_THICK_W, HOLE_X, PANEL_GAP, U, UNIT_HOLES, box, panel_1u  # noqa: E402,F401

HEIGHT, EDGE = U - PANEL_GAP, EAR_THICK_W / 2

# The switch. Its sizes and shape are from the 3D model on Ubiquiti's store page; the spec sheet says 33.5 tall, not 32.5
SWITCH_W, SWITCH_D, SWITCH_H, SWITCH_R = 212.9, 76.1, 32.5, 14.0      # R rounds its corners, seen from above
UNDERSIDE = [(0, 23.0), (.9, 13.2), (1.5, 10.7), (2.5, 8.0), (3.5, 5.9), (4.5, 4.2), (6, 2.2), (8, .3), (10, 0)]   # (height, how far in the sides are)
UNDERSIDE_Y = [(0, 21.4), (.9, 10.0), (1.5, 7.0), (2.5, 3.7), (3.5, 1.5), (4.5, .5), (6, 0), (10, 0)]              # the same at the front and back
PORTS = [-80.9 + i * 14.28 for i in range(8)] + [40.25]               # centers; the last one is the PoE input
USB_C, LED, RESET = 78.3, -93.9, 88.6
FEET = (80.3, 85.6)                        # rubber strips, distance from the middle

PLAY = 0.2                                 # clearance a side
FLOOR = 4.0
Y0 = EAR_T                                 # the switch's front rests against the back of the plate
Y1 = Y0 + SWITCH_D + 2 * PLAY
END = Y1 + 3.5                             # back of the tray
HALF_W = SWITCH_W / 2 + PLAY               # leaves walls of 2.35, which print solid
CORNER = SWITCH_R + PLAY
LIP_X, LIP_R = 97.5, 6.0                   # the rear corners reach in to here; rounds their top edge
WALL_Z, WALL_Y = 23.0, 50.0                # the walls slope from the panel's top to this height, at this depth
RIM_H, RIM_Y = 6.0, 75.6                   # rim across the back: its height, and where its 45 degree slope leaves the floor
EDGE_R = 2.0                               # rounds the bottom edge
ROOT_R, FRONT_R = 5.0, 3.0                 # rounds the inside corners along the floor, and behind the plate
WINDOW = (-96.5, 96.5, 5.2, 29.0)          # opening in the plate; heights are above the floor. Clears all labels and lights
NOTCH, NOTCH_AT = 6.0, (102.4, 35.0)       # lets the USB-C cable back through the plate, over the switch's rounded corner
SLOTS, SLOT_W, SLOT_WEB = 4, 30.0, 10.0    # openings in the floor
SIDE_SLOT = (28.0, 52.0, 6.0)              # opening in each side wall: from, to, height. Bigger ones weaken the wall


def yz(sketch, x0, x1):
    """Extrude a (Y, Z) sketch from x0 to x1."""
    return Pos(x0, 0, 0) * extrude(Plane.YZ * sketch, x1 - x0)


def pocket():
    """The switch's space, from above. Behind the middle of each corner it runs on at 45 degrees, to print without support."""
    c = CORNER * 2 ** -.5
    x, y = HALF_W - CORNER + c, Y1 - CORNER + c
    arc = lambda s: ThreePointArc((s * HALF_W, Y1 - CORNER), (s * (HALF_W - CORNER * (1 - .92388)), Y1 - CORNER * (1 - .38268)), (s * x, y))
    ends = [Line((s * x, y), (s * (x + y - END - 5), END + 5)) for s in (-1, 1)]
    front = Polyline((-HALF_W, Y1 - CORNER), (-HALF_W, Y0), (HALF_W, Y0), (HALF_W, Y1 - CORNER))
    return make_face([front, arc(-1), arc(1), *ends, Line(ends[0] @ 1, ends[1] @ 1)])


def mount():
    plan = Pos(0, END / 2) * Rectangle(2 * EDGE, END)
    p = extrude(fillet(plan.vertices().group_by(Axis.Y)[-1], CORNER + EDGE - HALF_W + 1), HEIGHT)
    p = panel_1u(EAR_T) + fillet([e for e in p.edges().group_by(Axis.Z)[0] if (e @ .5).Y > 0], EDGE_R)
    for sx in (-1, 1):                     # round the inside corner behind each ear
        r, x, y = EAR_BLEND, sx * EDGE, EAR_T
        p += extrude(Pos(x - sx, y + r / 2) * Rectangle(2 + 2 * r, r) - Pos(x + sx * r, y + r) * Circle(r), HEIGHT)
    # the walls' top edge: a curve down from the panel that arrives level, as the other mounts' buttresses do
    run, drop = WALL_Y - Y0, HEIGHT - WALL_Z
    rad = (run ** 2 + drop ** 2) / (2 * drop)
    mid = (WALL_Y - run / 2, WALL_Z + rad - (rad ** 2 - (run / 2) ** 2) ** .5)
    above = make_face(ThreePointArc((Y0, HEIGHT), mid, (WALL_Y, WALL_Z)) + Polyline((WALL_Y, WALL_Z), (END + 5, WALL_Z), (END + 5, HEIGHT + 5), (Y0, HEIGHT + 5), (Y0, HEIGHT)))
    p -= yz(above, -EDGE - 5, EDGE + 5)
    space = Pos(0, 0, FLOOR) * extrude(pocket(), HEIGHT)
    space = fillet([e for e in space.edges().filter_by(Axis.Z) if abs((e @ .5).Y - Y0) < .01], FRONT_R)
    space = fillet([e for e in space.edges().group_by(Axis.Z)[0] if (e @ .5).Y < Y0 + .01 or abs((e @ .5).X) > HALF_W - CORNER], ROOT_R)
    rim = make_face(Polyline((RIM_Y, FLOOR), (RIM_Y + RIM_H, FLOOR + RIM_H), (END + 9, FLOOR + RIM_H), (END + 9, FLOOR - 1), (RIM_Y, FLOOR - 1), close=True))
    p -= space - yz(rim, -EDGE, EDGE)
    # open the back above the rim, leaving the corners
    z, r = FLOOR + RIM_H, LIP_R
    back = Pos(0, z + 50) * RectangleRounded(2 * LIP_X, 100, 4)
    for sx in (-1, 1):
        back += Pos(sx * (LIP_X + r / 2), WALL_Z - r / 2) * Rectangle(r, r) - Pos(sx * (LIP_X + r), WALL_Z - r) * Circle(r)
    p -= Pos(0, END + 5, 0) * Rot(90, 0, 0) * extrude(back, END + 5 - (Y1 - 6))
    # openings: the window with its cable notch, the floor and the side walls
    x0, x1, z0, z1 = WINDOW
    through = lambda x, z, sketch: Pos(x, 0, z) * Rot(90, 0, 0) * extrude(sketch, EAR_T + FRONT_R, both=True)      # also through the rounding behind the notch
    window = Pos((x0 + x1) / 2, FLOOR + (z0 + z1) / 2) * RectangleRounded(x1 - x0, z1 - z0, 6)
    window += Pos(NOTCH_AT[0] - 6, NOTCH_AT[1] - 6) * SlotCenterToCenter(12 * 2 ** .5, NOTCH, rotation=45)
    p -= through(0, 0, fillet([v for v in window.vertices() if x1 - 4 < v.X < x1 + .01 and v.Y > FLOOR + z1 - 8], 3))
    for i in range(SLOTS):
        x = (i - (SLOTS - 1) / 2) * (SLOT_W + SLOT_WEB)
        p -= Pos(x, (Y0 + 8 + RIM_Y - 4) / 2, -1) * extrude(SlotOverall(RIM_Y - 12 - Y0, SLOT_W, rotation=90), FLOOR + 2)
    a, b, h = SIDE_SLOT
    return p - yz(Pos((a + b) / 2, FLOOR + ROOT_R + 1 + h / 2) * SlotOverall(b - a, h), -EDGE - 1, EDGE + 1)


if __name__ == "__main__":
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    p = mount()
    assert p.is_valid and len(p.solids()) == 1, (p.is_valid, len(p.solids()))
    export_step(p, str(out / "unifi-switch.step"))
    export_stl(p, str(out / "unifi-switch.stl"), tolerance=0.01, angular_tolerance=0.06)
    bed = Rot(90, 0, 0) * p
    export_stl(Pos(0, 0, -bed.bounding_box().min.Z) * bed, str(out / "unifi-switch-print.stl"), tolerance=0.01, angular_tolerance=0.06)
    s = p.bounding_box().size
    print(f"unifi-switch: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3")
