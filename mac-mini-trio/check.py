"""Fit checks for the three-Mac mount: collisions, drop-in paths, play, access, airflow, rack holes and overhangs.

    uv run --python 3.12 --with build123d check.py
"""
import math

import trio as t
from build123d import *

EIA = [n * t.U + h for n in range(3) for h in t.UNIT_HOLES]


def vol(a, b):
    r = a & b
    return round(sum(q.volume for q in r.solids()), 2) if r else 0


def tip(part, m, i, back):
    """Degrees a Mac can tip backward (or forward) about its lower corner before the mount stops it."""
    y = t.CY + (45 if back else -45)
    for d in [x / 4 for x in range(1, 41)]:
        if vol(part, m.rotate(Axis((0, y, t.CZ - t.MAC / 2), (1, 0, 0)), -d if back else d)) > 5:
            return d
    return 99


def main():
    failed = []

    def check(name, ok):
        print("ok  " if ok else "FAIL", name)
        if not ok:
            failed.append(name)

    p = t.shelf()
    check("one valid solid", p.is_valid and len(p.solids()) == 1)
    macs = [t.mac(i) for i in range(t.BAYS)]
    for i, m in enumerate(macs):
        left, under = t.bay_x(i)
        check(f"Mac {i + 1}: drops straight in from above", vol(p, t.mac(i, top=140)) == 0)
        check(f"Mac {i + 1}: still fits if its body is 0.7 mm thicker than drawn", vol(p, t.mac(i, grow=.35)) == 0)
        back, fwd = tip(p, m, i, True), tip(p, m, i, False)
        check(f"Mac {i + 1}: held front and back (tips {back:.2f} deg back, {fwd:.2f} forward)", max(back, fwd) <= 3)
        check(f"Mac {i + 1}: ports clear, 97 mm tall and the full width of the bay", vol(p, t.box(under, under + t.BODY_H, t.Y1, 200, t.CZ - 45, t.CZ + 45)) == 0)
        # power button: underside, 13.5 mm in from the top and rear edges; a 14 mm finger comes in level, below the bar
        by, bz = t.Y0 + t.PLAY + t.MAC - 13.5, t.CZ + t.MAC / 2 - 13.5
        finger = t.box(under - 14.5, under - .5, by - 4, 200, bz - 14, bz - .5 if bz < t.CZ + t.REAR_H / 2 else t.CZ + t.REAR_H / 2 - .5)
        check(f"Mac {i + 1}: a finger reaches the power button from behind", vol(p, finger) == 0 and vol(macs[i], finger) == 0)
        x = left + (t.AIR + t.FOOT_H - t.FIN) / 2
        h = (t.WINDOW_H - (t.VENTS - 1) * t.VENT_WEB) / t.VENTS
        check(f"Mac {i + 1}: front vents run straight through to the back", all(
            vol(p, t.box(x - 4, x + 4, -1, 200, z - h / 2 + 4, z + h / 2 - 4)) == 0
            for k in range(t.VENTS) for z in [t.CZ + (k - 1) * (h + t.VENT_WEB)]))
    vent = t.VENTS * ((h - t.VENT_W) * t.VENT_W + math.pi * t.VENT_W ** 2 / 4)
    old = 3 * ((32.8 - 10) * 10 + math.pi * 25)
    check(f"front vents per Mac: {vent:.0f} mm2, the flat 1.5U shelves have {old:.0f}", vent >= old)
    behind = p & t.box(-200, 200, t.EAR_T + 1e-5, 200, -10, 200)
    side = t.RACK_OPENING / 2 - max(abs(behind.bounding_box().min.X), behind.bounding_box().max.X)
    check(f"clears the rack rails ({side:.2f} mm a side)", side > .4)
    b = p.bounding_box()
    check(f"stays inside 3U ({b.min.Z:.2f} to {b.max.Z:.2f} of {3 * t.U:.2f} mm)", b.min.Z >= .49 and b.max.Z <= 3 * t.U - .49)
    top = max(m.bounding_box().max.Z for m in macs)
    check(f"Macs stay inside 3U ({3 * t.U - top:.2f} mm to spare)", 3 * t.U - top > 1)
    check("screw slots sit on the rack hole pattern", all(min(abs(z - e) for e in EIA) < .01 for z in t.HOLES))
    check("fits the P1S plate and height", b.size.X < 256 and b.size.Z < 256 and b.size.Y < 250)
    raise SystemExit(f"{len(failed)} check(s) failed" if failed else 0)


if __name__ == "__main__":
    main()
