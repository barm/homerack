"""Fit checks for the shelves: collisions, drop-in paths, stacking, rack holes and vents.

    uv run --python 3.12 --with build123d check.py
"""
import shelf as s
from build123d import *

PITCH = 1.5 * s.U
EIA = [u * s.U + h for u in range(3) for h in s.UNIT_HOLES]


def vol(a, b):
    r = a & b
    return round(sum(q.volume for q in r.solids()), 2) if r else 0


def mac(cx, height=43.49, foot_r=57.2, foot_h=s.FLOOR):
    """Body on the shelf floor, foot down in the round opening (z = 0 is the foot's underside)."""
    body = Pos(cx, 63.5, s.FLOOR + 0.01) * extrude(RectangleRounded(127, 127, 25.2), height)
    return body + Pos(cx, 63.5, 0.01) * extrude(Circle(foot_r), foot_h)


def ssd(top):
    x0, y0 = s.ssd_x()[0] + s.SSD_WALL + s.SSD_CLEAR / 2, s.SSD_FRONT + s.SSD_CLEAR / 2
    return s.box(x0, x0 + s.SSD_W, y0, y0 + s.SSD_L, s.FLOOR + 0.01, top)


def main():
    failed = []

    def check(name, ok):
        print("ok  " if ok else "FAIL", name)
        if not ok:
            failed.append(name)

    built = {n: s.build(**v) for n, v in s.VARIANTS.items()}
    for n, p in built.items():
        has_ssd = "ssd" in n
        cx = s.mac_centre(has_ssd)
        check(f"{n}: one valid solid", p.is_valid and len(p.solids()) == 1)
        check(f"{n}: Mac fits and drops straight in", vol(p, mac(cx, 100, 57.2, 100)) == 0)
        if has_ssd:
            check(f"{n}: SSD fits and drops straight in", vol(p, ssd(120)) == 0)
            xm = (s.ssd_x()[1] + cx - s.BODY_W / 2) / 2
            g = s.SSD_GAP / 2 - 0.1
            ties = [(s.THICK_T + 1, 19.9), (59.1, 68.9), (108.1, 115)]
            check(f"{n}: cradles are tied together", all(
                vol(p, s.box(xm - g, xm + g, a, b, s.Z0 + 0.1, s.FLOOR - 0.1)) > 0.98 * 2 * g * (b - a) * 8.3 for a, b in ties))
            check(f"{n}: floor slots are open", all(
                vol(p, s.box(xm - g, xm + g, a + 3, b - 3, -40, 60)) == 0 for a, b in s.TIE_SLOTS))
        if n.startswith("duo"):
            behind = p & s.box(-200, 200, s.EAR_T + 1e-5, 200, -100, 100)
            side = s.RACK_OPENING / 2 - max(abs(behind.bounding_box().min.X), behind.bounding_box().max.X)
            check(f"{n}: clears the rack rails ({side:.2f} mm a side)", side > 0.4)
            z = s.Z0 - s.INTAKE_H / 2
            xs = [cx + (i - (s.INTAKES - 1) / 2) * s.INTAKE_PITCH for i in range(s.INTAKES)]
            check(f"{n}: front intakes are open", all(vol(p, s.box(x - 5, x + 5, -1, 60, z - 4, z + 4)) == 0 for x in xs))

    for tail in ("", "-ssd"):
        cx = s.mac_centre(bool(tail))
        lower, upper = built[f"duo-lower{tail}"], Pos(0, 0, PITCH) * built[f"duo-upper{tail}"]
        check(f"duo{tail}: stacked shelves don't touch", vol(lower, upper) == 0)
        gap = upper.distance_to(mac(cx))
        check(f"duo{tail}: upper shelf clears the lower Mac ({gap:.2f} mm)", gap > 0.9)
    holes = [z - s.BASE for z in s.LOWER] + [z - s.BASE + PITCH for z in s.UPPER]
    check("screw slots sit on the rack hole pattern", all(min(abs(h - e) for e in EIA) < 0.01 for h in holes))
    raise SystemExit(f"{len(failed)} check(s) failed" if failed else 0)


if __name__ == "__main__":
    main()
