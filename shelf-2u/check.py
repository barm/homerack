"""Fit checks for the 2U shelf.

    uv run --python 3.12 --with build123d check.py
"""
import open_shelf as t
from build123d import *
from shelf import RACK_OPENING

RACK_DEPTH = 305.0                         # about 12 inches, per the user
s = t.shelf()
b = s.bounding_box()
vol = lambda a, c: sum(q.volume for q in (a & c).solids()) if (a & c) else 0
IPAD = (178.5, 249.7, 5.3)                 # iPad Pro 11, the longest thing planned for it (published size)
back = t.INSIDE_D - t.FOOT_R               # the curve at the foot of the back wall stops thin things here
ipad = t.box(-IPAD[0] / 2, IPAD[0] / 2, back - IPAD[1], back, t.FLOOR + .01, t.FLOOR + IPAD[2])
plug = t.box(-6.2, 6.2, back, t.DEPTH + 40, t.FLOOR + 5, t.FLOOR + 12)
behind = (s & t.box(-200, 200, t.EAR_T + t.EAR_BLEND, 400, -10, 200)).bounding_box()
checks = [
    ("valid, one solid", s.is_valid and len(s.solids()) == 1),
    ("fits between the rails", behind.size.X <= RACK_OPENING - 1),
    ("stays inside its 2U", b.min.Z > -.01 and b.max.Z <= t.UNITS * t.U - .9),
    ("two stack without touching", vol(s, Pos(0, 0, t.UNITS * t.U) * s) < .01),
    (f"fits a P1S plate: {b.size.X:.0f} x {b.size.Y:.0f}", b.size.X <= 254 and b.size.Y <= 250),
    ("clears the P1S's front left corner (18 x 28)", 128 - t.EDGE > 18),
    (f"an iPad Pro 11 lies flat and sticks out {IPAD[1] - back:.0f} mm", vol(s, ipad) < .01),
    ("a USB-C plug passes through the back", vol(s, plug) < .01),
    (f"{RACK_DEPTH - b.max.Y:.0f} mm of rack left behind it", RACK_DEPTH - b.max.Y > 40),
]
for name, ok in checks:
    print("ok  " if ok else "FAIL", name)
raise SystemExit(not all(ok for _, ok in checks))
