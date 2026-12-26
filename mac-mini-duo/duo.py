"""Two M4 Mac minis in 3U of a 10-inch rack: a pair of parametric 1.5U shelves, each with an optional SSD cradle.

Remixed from "Mac Mini M4 10 Inch Rack (New Versions!)" by Sp3lllz, licensed CC BY-NC 4.0:
https://www.printables.com/model/1154323-mac-mini-m4-10-inch-rack-new-versions
Redrawn from its measurements and changed; README.md lists the changes. This folder has the same license.

Units mm. X = rack width (0 = panel center), Y = depth (0 = front face, which goes on the print bed), Z = up in the rack.

    uv run --python 3.12 --with build123d duo.py
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from build123d import *

sys.path.insert(1, str(Path(__file__).resolve().parent.parent / "common"))
from rack import (EAR_BLEND, EAR_T, EAR_THICK_W, FACE_R, HOLE_X, PANEL_GAP, PANEL_W, RACK_OPENING, SLOT_H, SLOT_W, THICK_T, U,  # noqa: E402,F401
                  UNIT_HOLES, box, buttress, stadium_y)

# --- Mac mini cradle (measured from the original mesh) ---
Z0, FLOOR, WALL_TOP = -2.0, 6.5, 50.0      # underside, Mac rests here, wall top
BODY_W, BODY_D, BODY_R = 140.0, 133.0, 15.0
POCKET_W, POCKET_R = 127.4, 25.2           # Mac is 127 x 127
REAR_OPEN_W = 97.0

# --- 1.5U panels: Mac top flush with the panel, all the spare height in the base ---
# The split between the two lands on the middle hole of the second unit, which leaves each panel
# four holes, and the upper pattern mirrors the lower one.
HALF = 1.5 * U
PANEL_Z0, PANEL_Z1 = WALL_TOP - (HALF - PANEL_GAP), WALL_TOP
BASE = PANEL_Z0 - PANEL_GAP / 2            # rack-unit boundary in part coordinates
RACK_HOLES = [u * U + h for u in range(3) for h in UNIT_HOLES]
LOWER = [BASE + h for h in RACK_HOLES if h < HALF - 3]
UPPER = [BASE + h - HALF for h in RACK_HOLES if h > HALF + 3]
# z = 0 is the bottom of the Mac's foot, which sits down in the round opening; the body rests
# on FLOOR and its top is at z = 50, level with the walls and the panel as in the original.
# Macs drop in from above, so load each one before mounting the shelf over it.
INTAKES, INTAKE_PITCH = 3, 40.8           # openings below the Mac; their tops line up with its floor
INTAKE_W, INTAKE_H = 32.8, 10.0
RIB_END, RIB_W = 50.0, 6.5                 # buttresses fade out here, just short of the flared opening; width

# --- SSD enclosure: UGREEN D700, lying flat on the left (the Mac's Thunderbolt side) ---
# Published product size (122 x 66 x 27), not measured with calipers.
SSD_W, SSD_L, SSD_H = 66.0, 122.0, 27.0    # width across the rack, length, thickness
SSD_CLEAR = 0.6                            # total clearance on width and length
SSD_WALL, SSD_LIP, SSD_FRONT = 3.0, 3.0, THICK_T
SIDE_LIMIT = 109.0                         # nothing behind the panel goes wider than this
TIE_SLOTS = ((20, 59), (69, 108))          # slots in the floor strip joining the cradles
MAC_VENT_H, MAC_VENT_Z = 24.0, 28.0        # opening in the Mac wall facing the SSD
SSD_GAP = 5.4                              # smallest air gap between the two cradles


def floor_opening(cx):
    """Round opening, squared at the power-button corner, flared toward the underside."""
    r, cy, y1 = 57.3, 63.5, 120.8
    square = Pos(cx - r / 2, (cy + y1) / 2) * Rectangle(r, y1 - cy)
    corner = square.vertices().sort_by(lambda v: v.X - v.Y)[0]
    plan = Pos(cx, cy) * Circle(r) + fillet(corner, 10)
    tool = Pos(0, 0, Z0 - 10) * extrude(plan, FLOOR - Z0 + 11)
    tool += Pos(0, 0, Z0 - 10) * extrude(offset(plan, 25), 10)
    inner = [e for e in tool.edges() if abs((e @ .5).Z - Z0) < 1e-3
             and cy - r - .01 < (e @ .5).Y < y1 + .01 and abs((e @ .5).X - cx) < r + .01]
    return fillet(inner, 8.49)


def cradle(x0, x1, depth, corner_r, rim_r, blends, top=WALL_TOP):
    """Rounded tray that flares into the panel. blends = (left, right) radii, 0 for none.

    The flare is part of the outline, so the rounded rim follows it into the panel."""
    plan = Pos((x0 + x1) / 2, depth / 2) * Rectangle(x1 - x0, depth)
    plan = fillet(plan.vertices().group_by(Axis.Y)[-1], corner_r)
    for side, x, r in ((-1, x0, blends[0]), (1, x1, blends[1])):
        if r:
            sq = Pos(x + side * r / 2, (THICK_T + r) / 2) * Rectangle(r, THICK_T + r)
            plan += sq - Pos(x + side * r, THICK_T + r) * Circle(r)
    solid = Pos(0, 0, Z0) * extrude(plan, top - Z0)
    rim = [e for e in solid.edges() if abs((e @ 0).Z - (e @ 1).Z) < 1e-6 and (e @ .5).Y > .01
           and not (abs((e @ 0).X - (e @ 1).X) < 1e-6 and max((e @ 0).Y, (e @ 1).Y) <= THICK_T + .01)]
    return fillet(rim, rim_r)


def lipped_rear(body, cx):
    """The original's rear: full-height lips around the ports. The Mac drops in from above."""
    opening = box(cx - REAR_OPEN_W / 2, cx + REAR_OPEN_W / 2, 100, 140, FLOOR, WALL_TOP + 20)
    body -= fillet(opening.edges().filter_by(Axis.Y).group_by(Axis.Z)[0], 3.5)
    rear = body.faces().filter_by(Axis.Y).sort_by(Axis.Y)[-1]
    body = fillet([e for e in rear.edges() if abs((e @ .5).X - cx) < REAR_OPEN_W / 2 + .01
                   and (e @ .5).Z > FLOOR - .01], 3.4)
    return body


def ssd_x():
    """Outer left, inner right edge of the SSD cradle."""
    return -SIDE_LIMIT, -SIDE_LIMIT + SSD_W + SSD_CLEAR + 2 * SSD_WALL


def mac_center(ssd):
    """The Mac stays centered unless the SSD needs the room, then moves right just enough."""
    cx = max(0.0, ssd_x()[1] + SSD_GAP + BODY_W / 2) if ssd else 0.0
    assert cx + BODY_W / 2 <= SIDE_LIMIT + .01, "SSD too wide to sit flat beside the Mac"
    return cx


def build(holes, ssd=False, ear_t=EAR_T):
    """One shelf, with its screw slots at the heights in holes."""
    cx, edge = mac_center(ssd), EAR_THICK_W / 2
    room = edge - (cx + BODY_W / 2)
    right = 15 if room >= 15 else (room if room >= 2 else 0)
    body = cradle(cx - BODY_W / 2, cx + BODY_W / 2, BODY_D, BODY_R, 5, (0 if ssd else 15, right))
    body = lipped_rear(body, cx)

    panel = box(-edge, edge, 0, THICK_T, PANEL_Z0, PANEL_Z1)
    panel += box(-PANEL_W / 2, PANEL_W / 2, 0, ear_t, PANEL_Z0, PANEL_Z1)
    panel = fillet([e for e in panel.edges().filter_by(Axis.Z) if abs((e @ .5).Y - ear_t) < .01
                    and abs(abs((e @ .5).X) - edge) < .01], EAR_BLEND)
    panel = fillet([e for e in panel.edges().filter_by(Axis.Y) if abs(abs((e @ .5).X) - PANEL_W / 2) < .01], FACE_R)
    part = body + panel
    part -= Pos(cx, 63.5, FLOOR) * extrude(RectangleRounded(POCKET_W, POCKET_W, POCKET_R), PANEL_Z1 - FLOOR + 5)
    if ssd:
        # tie the two cradle floors together; overlaps both rounded rims so no groove is left
        x0, x1 = ssd_x()[1], cx - BODY_W / 2
        tie = box(x0 - 2.5, x1 + 5, 0, BODY_D - BODY_R, Z0, FLOOR)
        part += fillet(tie.edges().filter_by(Axis.X).group_by(Axis.Y)[-1], 2.5)
    part -= floor_opening(cx) - box(-200, 200, -100, THICK_T, PANEL_Z0 - 20, Z0)      # the strip at the front stays solid
    part += box(cx - BODY_W / 2, cx + BODY_W / 2, 0, 6, PANEL_Z0, FLOOR)
    part = add_ribs(part, cx, ssd)
    # intakes through the strip, straight into the space under the Mac
    for i in range(INTAKES):
        x = cx + (i - (INTAKES - 1) / 2) * INTAKE_PITCH
        part -= Pos(x, -1, Z0 - INTAKE_H / 2) * Rot(-90, 0, 0) * extrude(SlotOverall(INTAKE_W, INTAKE_H), THICK_T + 3)
    if ssd:
        part = add_channel_vents(add_ssd(part), cx)
    for z in holes:
        for sx in (-1, 1):
            part -= Pos(sx * HOLE_X, 0, z) * Rot(90, 0, 0) * extrude(SlotOverall(SLOT_W, SLOT_H), 20, both=True)
    return part


def add_ribs(part, cx, ssd):
    """Buttresses under the cradle walls, deepest at the panel where the load peaks."""
    flare = Pos(cx, 63.5, PANEL_Z0 - 1) * extrude(Circle(57.3 + 8.49), Z0 - PANEL_Z0 + 9)
    for sx in (-1, 1):
        part += buttress(cx + sx * BODY_W / 2, -sx, RIB_W, 5, PANEL_Z0, Z0, RIB_END) - flare
    if ssd:
        x0, x1 = ssd_x()
        part += buttress(x0, 1, RIB_W, 2.5, PANEL_Z0, Z0, RIB_END)
        part += buttress(x1, -1, RIB_W, 2.5, PANEL_Z0, Z0, RIB_END)
    return part


def add_channel_vents(part, cx):
    """Openings around the channel between the cradles."""
    x0, x1 = ssd_x()[1], cx - BODY_W / 2
    # floor slots so air rises through the channel; solid ties stay at the front, middle and back
    for y0, y1 in TIE_SLOTS:
        part -= Pos((x0 + x1) / 2, 0, Z0 - 5) * stadium_y(x1 - x0, y0, y1, FLOOR - Z0 + 6)
    wall = BODY_W / 2 - POCKET_W / 2
    return part - Pos(x1 - 1, 0, MAC_VENT_Z) * Rot(0, 90, 0) * stadium_y(MAC_VENT_H, 30, 112, wall + 2)


def add_ssd(part):
    ox0, ox1 = ssd_x()
    px0, px1, xm = ox0 + SSD_WALL, ox1 - SSD_WALL, (ox0 + ox1) / 2
    y_end = SSD_FRONT + SSD_L + SSD_CLEAR
    depth, top = y_end + SSD_LIP + 3.7, FLOOR + SSD_H * 0.8
    part += cradle(ox0, ox1, depth, 5, 2.5, (0, 0), top)
    # pocket, open at the top; its rear end tapers at 45 degrees so the lips print unsupported
    plan = Polyline((px0, SSD_FRONT), (px1, SSD_FRONT), (px1, y_end), (px1 - SSD_LIP, y_end + SSD_LIP),
                    (px1 - SSD_LIP, depth + 5), (px0 + SSD_LIP, depth + 5), (px0 + SSD_LIP, y_end + SSD_LIP),
                    (px0, y_end), close=True)
    part -= Pos(0, 0, FLOOR) * extrude(make_face(plan), 60)
    # front window, floor opening and side slots for cooling
    part -= Pos(xm, 0, FLOOR + SSD_H / 2) * Rot(90, 0, 0) * extrude(
        SlotOverall(SSD_W - 2 * SSD_LIP, SSD_H - 2 * SSD_LIP), 15, both=True)
    part -= Pos(xm, 0, Z0 - 5) * stadium_y(SSD_W * 0.7, THICK_T + 8, y_end - 8, FLOOR - Z0 + 6)
    slot_h = top - FLOOR - 9
    part -= Pos(ox0 - 2, 0, FLOOR + 3 + slot_h / 2) * Rot(0, 90, 0) * stadium_y(slot_h, THICK_T + 10, y_end - 10, SSD_WALL + 3)
    part -= Pos(px1 - 1, 0, FLOOR + 3 + slot_h / 2) * Rot(0, 90, 0) * stadium_y(slot_h, THICK_T + 10, y_end - 10, SSD_WALL + 2)
    return part


VARIANTS = {
    "duo-lower": dict(holes=LOWER),
    "duo-upper": dict(holes=UPPER),
    "duo-lower-ssd": dict(holes=LOWER, ssd=True),
    "duo-upper-ssd": dict(holes=UPPER, ssd=True),
}


def export(name):
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    p = build(**VARIANTS[name])
    assert p.is_valid and len(p.solids()) == 1, name
    export_step(p, str(out / f"{name}.step"))
    export_stl(p, str(out / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.06)
    bed = Rot(90, 0, 0) * p                # front face down, ready to slice
    bed = Pos(0, 0, -bed.bounding_box().min.Z) * bed
    export_stl(bed, str(out / f"{name}-print.stl"), tolerance=0.01, angular_tolerance=0.06)
    size, foot = p.bounding_box().size, [f for f in bed.faces() if abs(f.center().Z) < 1e-3]
    return f"{name}: {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm, {p.volume / 1000:.0f} cm3, bed contact {sum(f.area for f in foot):.0f} mm2"


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(export, VARIANTS):
            print(line)
