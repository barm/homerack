"""1U mounts for an HDHomeRun Flex Duo and 9 UniFi Cat6A keystone couplers, styled like the Mac shelves.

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
CLEAR, WALL, LIP = 0.4, 4.0, 3.0             # clearance is the total, so 0.2 mm a side
TRAY_T = 5.0                               # floor thickness
TRAY_W = HDHR_W + CLEAR + 2 * WALL
TRAY_Z = (HEIGHT - HDHR_H) / 2 - TRAY_T    # underside; centres the device in the panel
TRAY_END = THICK_T + HDHR_D + CLEAR

# UniFi Cat6A keystone coupler, upright, latch on top. Measured: face 14.5 x 16.1, 16.8 wide at the white side
# ribs; 31.2 deep per Ubiquiti. The rest is scaled from Ubiquiti's side view (good to about 0.3 mm). Depths are from its face.
COUPLER_W, COUPLER_H, COUPLER_RIB_W, COUPLER_D = 14.5, 16.1, 16.8, 31.2
RIB_Y = (9.8, 12.8)                        # side ribs: stop it coming forward
HOOK = [(8.1, 0), (8.1, -1.3), (7.6, -1.3), (6.2, 0)]                                  # (depth, height from the underside)
ARM = [(15.5, 2.0), (8.5, 2.0), (4.9, 2.7), (4.9, 3.5), (7.2, 5.0), (7.7, 5.0), (7.6, 3.7), (15.5, 3.7)]  # height from the top
ARM_BLOCK = (15.5, 21.1, 3.7)              # where the latch joins the body: from, to, height

# The socket: a ledge gripped between the ribs behind it and the hook and latch in front of it
KEY_W, GAP = 14.7, 0.1                     # opening width; room above and below the body: 0.2 in all, both ways
KEY_STOP, LEDGE = 9.7, 1.5                 # depth of the ledge's back face, and its thickness
KEY_LIP = 3.0                              # panel left in front of the cavity for hook and latch
LATCH_OPEN = 4.2                           # ledge height above the body: lower and the coupler can't be put in (check.py)
NOSE_LAND, NOSE_SLOPE = 0.6, 3.4           # the opening fits closely for this depth, then its top opens up, out of sight
HOOK_DROP = 0.7                            # floor lowered under the ledge so the hook gets past without a gap at the front
KEY_BODY = COUPLER_RIB_W + 0.4             # clear width behind the ledge
KEY_PITCH = 18.6                           # leaves 1.4 mm walls between couplers
GUIDE_L = 2.7                              # the walls close in to KEY_W over this length at the back, to centre the tail
SHELF_T, WALL_H = 3.0, 8.0                 # support under each coupler, and the walls between them
KEY_Z = (HEIGHT - COUPLER_H) / 2           # underside of the couplers

# Switch ports (UniFi Flex 2.5G 8), centres, from a photo squared up on its four rack screws: good to about 1 mm
PORT_1, PORT_PITCH, POE_IN = -78.3, 14.24, 41.5
PORTS = [PORT_1 + i * PORT_PITCH for i in range(8)] + [POE_IN]
# One row: ports 1 to 8, then the switch's PoE input. The couplers are wider than the port pitch, so they can't
# all line up: the first eight are centred over ports 1 to 8, which shares the difference between both ends.
ROW = [(PORT_1 + 3.5 * PORT_PITCH + (i - 3.5) * KEY_PITCH, KEY_Z) for i in range(9)]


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
    """Snap-in sockets, with a shelf and side walls that carry each coupler along its full depth."""
    x0, x1 = places[0][0] - KEY_BODY / 2 - 2, places[-1][0] + KEY_BODY / 2 + 2
    lo, hi = KEY_Z - GAP, KEY_Z + COUPLER_H
    under = lo - SHELF_T
    s = box(x0, x1, THICK_T - 1, COUPLER_D, under, KEY_Z + WALL_H)
    s = fillet([e for e in s.edges().filter_by(Axis.Y) if (e @ .5).Z < under + .1], 2)
    p += s
    for x, inward in ((x0, 1), ((x0 + x1) / 2 - 3, 1), (x1, -1)):
        p += buttress(x, inward, 6, 2, 0, under, COUPLER_D - 1)
    for x, _ in places:
        w = (x - KEY_W / 2, x + KEY_W / 2)
        p -= box(x - KEY_BODY / 2, x + KEY_BODY / 2, KEY_STOP, 60, lo, hi + 6)      # behind the ledge
        p -= box(*w, KEY_STOP - LEDGE - .01, KEY_STOP, lo - HOOK_DROP, hi + LATCH_OPEN)   # through the ledge
        p -= box(*w, KEY_LIP, KEY_STOP - LEDGE, lo - 1.8, hi + 5.6)                 # room for hook and latch
        nose = Polyline((-1, lo), (-1, hi + GAP), (NOSE_LAND, hi + GAP), (KEY_LIP + .01, hi + GAP + NOSE_SLOPE), (KEY_LIP + .01, lo), close=True)
        p -= Pos(w[0], 0, 0) * extrude(Plane.YZ * make_face(nose), KEY_W, dir=(1, 0, 0))        # front opening
        for sx in (-1, 1):                                                          # guides: 45 degree ramps, to print without support
            a, b, y0 = KEY_BODY / 2 + .5, KEY_W / 2, COUPLER_D - GUIDE_L
            plan = Polyline((x + sx * a, y0 - .5), (x + sx * b, y0 + a - .5 - b), (x + sx * b, COUPLER_D), (x + sx * a, COUPLER_D), close=True)
            p += Pos(0, 0, lo - .5) * extrude(make_face(plan), KEY_Z + WALL_H - lo + .5)
    return p


def coupler(x, z, back=0.0):
    """The coupler itself, seated against the ledge and moved `back` mm to the rear, latch arm pressed as seated."""
    y = KEY_STOP - RIB_Y[0] + back
    c = box(x - COUPLER_W / 2, x + COUPLER_W / 2, y, y + COUPLER_D, z, z + COUPLER_H)
    c += box(x - COUPLER_RIB_W / 2, x + COUPLER_RIB_W / 2, y + RIB_Y[0], y + RIB_Y[1], z + .3, z + COUPLER_H - .3)
    press = max(0, ARM[-1][1] - LATCH_OPEN + .05)
    top = z + COUPLER_H
    c += box(x - 5.2, x + 5.2, y + ARM_BLOCK[0], y + ARM_BLOCK[1], top, top + ARM_BLOCK[2])
    for pts in ([(y + d, z + h) for d, h in HOOK], [(y + d, top + h - press) for d, h in ARM]):
        c += Pos(x - 5.2, 0, 0) * extrude(Plane.YZ * make_face(Polyline(*pts, close=True)), 10.4, dir=(1, 0, 0))
    return c


def coupon():
    """One complete socket cut out of the real panel, to test the snap fit before printing it all."""
    x, z = ROW[3]
    half = KEY_PITCH - KEY_BODY / 2 - .01                                           # one socket and the whole wall on each side
    r = MOUNTS["patch-panel"]() & box(x - half, x + half, -1, 60, 5, 40)
    return r.solids()[0] if len(r.solids()) == 1 else r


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
