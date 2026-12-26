"""Fit checks for the switch mount.

    uv run --python 3.12 --with build123d check.py
"""
import switch_tray as t
from build123d import *
from rack import RACK_OPENING


def vol(a, b):
    r = a & b
    return round(sum(q.volume for q in r.solids()), 2) if r else 0


def switch(top=0.0):
    """The switch in place, in slices that are each as wide as its widest point. top extends it upward, for the path it drops in by."""
    def inset(table, z):
        for (a, u), (b, v) in zip(table, table[1:]):
            if z <= b:
                return u + (v - u) * (z - a) / (b - a)
        return 0

    cuts = [i / 5 for i in range(51)] + [t.SWITCH_H + top]
    body = Part()
    for a, b in zip(cuts, cuts[1:]):
        w, d = t.SWITCH_W - 2 * inset(t.UNDERSIDE, b), t.SWITCH_D - 2 * inset(t.UNDERSIDE_Y, b)
        body += Pos(0, t.Y0 + t.PLAY + t.SWITCH_D / 2, t.FLOOR + .01 + a) * extrude(RectangleRounded(w, d, t.SWITCH_R), b - a)
    return body


def main():
    p, sw = t.mount(), switch()
    b, behind = p.bounding_box(), (p & t.box(-200, 200, t.EAR_T + 1e-5, 200, -100, 100)).bounding_box()
    side = RACK_OPENING / 2 - max(abs(behind.min.X), behind.max.X)
    x0, x1, z0, z1 = t.WINDOW
    ports = [t.box(x - 8.3, x + 8.3, -1, t.Y0 + 1, t.FLOOR + 9, t.FLOOR + 28) for x in t.PORTS]      # a plug and its boot
    cable = Pos(t.NOTCH_AT[0], 0, t.NOTCH_AT[1]) * Rot(90, 0, 0) * extrude(Circle(2.6), 6, both=True)
    feet = [t.box(s * t.FEET[0], s * t.FEET[1], t.Y0 + 20, t.Y0 + 56, t.FLOOR - 1, t.FLOOR - .1) if s > 0 else
            t.box(-t.FEET[1], -t.FEET[0], t.Y0 + 20, t.Y0 + 56, t.FLOOR - 1, t.FLOOR - .1) for s in (-1, 1)]
    checks = [("one valid solid", p.is_valid and len(p.solids()) == 1),
              (f"clears the rack rails ({side:.2f} mm a side)", side > .4),
              ("stays inside 1U", b.min.Z > -.01 and b.max.Z < t.HEIGHT + .01),
              ("the switch fits and drops straight in", vol(p, switch(60)) == 0),
              ("it can't slide back", vol(p, Pos(0, .6, 0) * sw) > 1),
              ("it can't come out of the front", vol(p, Pos(0, -.6, 0) * sw) > 1),
              ("it can't move sideways", vol(p, Pos(.4, 0, 0) * sw) > 1 and vol(p, Pos(-.4, 0, 0) * sw) > 1),
              ("every port is clear, with room for the plug", all(vol(p, q) == 0 for q in ports)),
              ("the light and the reset button show", x0 < t.LED - 1.5 and x1 > t.RESET + 1.5),
              ("a 5 mm cable passes through the notch", vol(p, cable) == 0),
              ("the rubber feet rest on solid floor", all(abs(vol(p, f) - f.volume) < .5 for f in feet))]
    for name, ok in checks:
        print("ok  " if ok else "FAIL", name)
    raise SystemExit(not all(ok for _, ok in checks))


if __name__ == "__main__":
    main()
