"""Parametric 3U mount for three M4 Mac minis standing on edge, side by side, in a 10-inch rack.

X = rack width (0 = panel centre), Y = depth (0 = front face, on the print bed), Z = up, 0 = bottom of the 3U space.
Each Mac's underside faces left, onto an air gap fed by slots in the panel, so its power button is at the top rear.
The Macs drop in from above. Their rounded lower corners sit in the floor's curves; bars at the top stop them tipping.

    uv run --python 3.12 --with build123d trio.py
"""
import sys
from pathlib import Path

from build123d import *

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mac-mini-shelf"))
from shelf import EAR_BLEND, EAR_T, FACE_R, HOLE_X, PANEL_GAP, PANEL_W, RACK_OPENING, SLOT_H, SLOT_W, U, UNIT_HOLES, box  # noqa: E402,F401

# --- the Mac: 127 x 127 x 50, of which the round foot is 6.5 (as in ../mac-mini-shelf, from the original mesh) ---
MAC, MAC_R, BODY_H, FOOT_H, FOOT_R = 127.0, 25.0, 43.5, 6.5, 57.2
PLAY, PLAY_X = 0.2, 0.4                    # clearance a side: around the outline, and across the thickness

BAYS, WIDTH, WALL = 3, 218.0, 3.0          # outside width behind the panel, to clear the rails; walls and dividers
Z0, Z1 = PANEL_GAP / 2, 3 * U - PANEL_GAP / 2
FLOOR = 3.2
PANEL_T, BACK_T = EAR_T, 5.0
Y0, Y1 = PANEL_T, PANEL_T + MAC + 2 * PLAY  # pocket, front to back
DEPTH = Y1 + BACK_T
CY, CZ = (Y0 + Y1) / 2, Z0 + FLOOR + PLAY + MAC / 2          # middle of a Mac
BAY = (WIDTH - (BAYS + 1) * WALL) / BAYS
SLOT = BODY_H + 2 * PLAY_X                 # room for the body
AIR = BAY - SLOT - FOOT_H                  # open space beside the foot
FIN = 4.0                                  # guides against the underside, outside the foot
WINDOW_H, REAR_H = 93.0, 97.0              # openings for the front face and the ports (97 is the original's rear opening)
VENTS, VENT_W, VENT_WEB = 3, 13.0, 5.0
BRACE = 14.0                               # 45 degree corner braces at the top of the air gaps
RIM_W, RIM_H = 5.0, 4.0                    # stiffening rim along the top of each wall, beside the air gap
SIDE_OPEN, SIDE_CUT = 92.0, 28.0           # opening in each wall, and its 45 degree corners
TOP = Z1 - 1.0                             # walls stop just below the panel's edge
HOLES = [n * U + h for n in range(3) for h in (UNIT_HOLES[0], UNIT_HOLES[2])]


def bay_x(i):
    """Left inner edge of bay i, and the plane of its Mac's underside."""
    left = -WIDTH / 2 + WALL + i * (BAY + WALL)
    return left, left + AIR + FOOT_H + PLAY_X


def along_x(sketch, x0, x1):
    """Extrude a (Y, Z) sketch from x0 to x1."""
    return Pos(x0, 0, 0) * extrude(Plane.YZ * sketch, x1 - x0)


def pocket():
    """Side view of a Mac's space, open at the top. Its lower corners follow the Mac's."""
    lower = Pos(CY, CZ) * RectangleRounded(MAC + 2 * PLAY, MAC + 2 * PLAY, MAC_R + PLAY)
    return lower + Pos(CY, CZ + 100) * Rectangle(MAC + 2 * PLAY, 200)


def shelf():
    outer = Pos(0, DEPTH / 2) * Rectangle(WIDTH, DEPTH)
    outer = fillet(outer.vertices().group_by(Axis.Y)[-1], 4)
    part = Pos(0, 0, Z0) * extrude(outer, TOP - Z0)
    part += box(-WIDTH / 2, WIDTH / 2, 0, PANEL_T, Z0, Z1)
    ears = box(-WIDTH / 2, WIDTH / 2, 0, 8, Z0, Z1) + box(-PANEL_W / 2, PANEL_W / 2, 0, EAR_T, Z0, Z1)
    ears = fillet([e for e in ears.edges().filter_by(Axis.Z) if abs((e @ .5).Y - EAR_T) < .01], EAR_BLEND)
    ears &= Pos(0, 0, (Z0 + Z1) / 2) * Rot(90, 0, 0) * extrude(RectangleRounded(PANEL_W, Z1 - Z0, FACE_R), 20, both=True)
    part += ears - box(-WIDTH / 2, WIDTH / 2, PANEL_T, 20, -5, 200)

    foot = Pos(CY, CZ) * Circle(FOOT_R + .8) + Pos(CY, CZ + 100) * Rectangle(2 * (FOOT_R + .8), 200)
    high = Pos(CY + 60, CZ + 64) * Rectangle(120, 200)          # behind the middle the guide stays low, clear of the power button
    side = Pos(CY, CZ) * Rectangle(SIDE_OPEN, SIDE_OPEN)
    side = fillet(chamfer(side.vertices(), SIDE_CUT).vertices(), 8)
    for i in range(BAYS):
        left, under = bay_x(i)
        right = left + BAY
        part -= along_x(pocket(), left, right)
        guide = make_face(Polyline((Y0, Z0), (DEPTH, Z0), (DEPTH, TOP), (Y0, TOP), close=True)) - foot - high
        part += along_x(guide, under - PLAY_X - FIN, under - PLAY_X)
        # front window, and the opening for ports, cables, exhaust and a finger on the power button
        part -= Pos((under + right) / 2, 0, CZ) * Rot(90, 0, 0) * extrude(RectangleRounded(right - under - 2, WINDOW_H, 8), PANEL_T + 1, both=True)
        rear = Pos((left + right) / 2, DEPTH, CZ) * Rot(90, 0, 0) * extrude(RectangleRounded(BAY, REAR_H, 3), 40, both=True)
        part -= (rear & box(left, right, Y1 - 12, DEPTH + 1, 0, 200)) - along_x(guide, under - PLAY_X - FIN, under - PLAY_X)
        for y, sy in ((Y0, 1), (Y1, -1)):
            tri = make_face(Polyline((left - .5, y - sy * .5), (left + BRACE, y - sy * .5), (left + BRACE, y), (left, y + sy * BRACE), (left - .5, y + sy * BRACE), close=True))
            part += Pos(0, 0, CZ + REAR_H / 2) * extrude(tri, TOP - CZ - REAR_H / 2)
        part += box(left - .5, left + RIM_W, Y0 - .5, Y1 + .5, TOP - RIM_H, TOP)
        h = (WINDOW_H - (VENTS - 1) * VENT_WEB) / VENTS
        x = left + (AIR + FOOT_H - FIN) / 2
        for k in range(VENTS):
            part -= Pos(x, 0, CZ + (k - (VENTS - 1) / 2) * (h + VENT_WEB)) * Rot(90, 0, 0) * extrude(
                SlotOverall(h, VENT_W, rotation=90), PANEL_T + 1, both=True)
    for i in range(BAYS + 1):
        x = -WIDTH / 2 + i * (BAY + WALL)
        part -= along_x(side, x - .01, x + WALL + .01)
    for z in HOLES:
        for sx in (-1, 1):
            part -= Pos(sx * HOLE_X, 0, z) * Rot(90, 0, 0) * extrude(SlotOverall(SLOT_W, SLOT_H), 20, both=True)
    return part


def mac(i, top=0.0, grow=0.0):
    """Mac i in place. top extends it upward, for the path it drops in by; grow makes the body thicker."""
    _, under = bay_x(i)
    def tall(plan, w):
        return plan + Pos(CY, CZ + top / 2) * Rectangle(w, top) if top else plan
    body = tall(Pos(CY, CZ) * RectangleRounded(MAC, MAC, MAC_R), MAC)
    foot = tall(Pos(CY, CZ) * Circle(FOOT_R), 2 * FOOT_R)
    return along_x(body, under - grow, under + BODY_H + grow) + along_x(foot, under - FOOT_H, under + 1)


def main():
    out = HERE / "out"; out.mkdir(exist_ok=True)
    p = shelf()
    print("solids", len(p.solids()), "valid", p.is_valid)
    export_step(p, str(out / "trio.step")); export_stl(p, str(out / "trio.stl"), tolerance=.01, angular_tolerance=.06)
    bed = Rot(90, 0, 0) * p
    export_stl(Pos(0, 0, -bed.bounding_box().min.Z) * bed, str(out / "trio-print.stl"), tolerance=.01, angular_tolerance=.06)
    s = p.bounding_box().size
    print(f"trio: {s.X:.1f} x {s.Y:.1f} x {s.Z:.1f} mm, {p.volume / 1000:.0f} cm3, bay {BAY:.1f}, air gap {AIR:.1f} + {FOOT_H} at the foot")


if __name__ == "__main__":
    main()
