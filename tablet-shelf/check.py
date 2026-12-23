"""Fit checks for the tablet shelves.

    uv run --python 3.12 --with build123d check.py
"""
import tablet as t
from build123d import *
from shelf import RACK_OPENING

RACK_DEPTH = 305.0                         # about 12 inches, per the user
DEVICES = {"ipad-shelf": (178.5, 249.7, 5.3), "kindle-shelf": (127.5, 177.0, 7.8)}   # published sizes: iPad Pro 11, Paperwhite
CASE = 6.0                                 # allowed on every side for a case

vol = lambda a, b: sum(q.volume for q in (a & b).solids()) if (a & b) else 0
bad = 0
for name, (w, d, h) in DEVICES.items():
    s, y1, z = t.shelf(name), t.stop(name), t.FLOOR_TOP + .01
    depth = s.bounding_box().max.Y
    for case in (0, CASE):
        W, D, H = w + 2 * case, d + 2 * case, h + 2 * case
        put = lambda back: t.box(-W / 2, W / 2, back - D, back, z, z + H)
        out = D - y1
        checks = [(f"{'in a case' if case else 'bare'}: slides in flat, all the way" + (f"; sticks out {out:.0f} mm" if out > 0 else ""), vol(s, put(y1 - .01)) < .01),
                  ("  the back edge stops it", vol(s, put(y1 + 1)) > 50), ("  its weight is well inside the shelf", 60 < y1 - D / 2 < depth - 60)]
        plug = t.box(-6.2, 6.2, y1 - case, y1 - case + 60, z + case + h / 2 - 3.5, z + case + h / 2 + 3.5)
        checks.append(("  a USB-C plug passes the back edge", vol(s, plug) < .01))
        for text, ok in checks:
            print("ok  " if ok else "FAIL", name, text); bad += not ok
    behind = (s & t.box(-200, 200, t.EAR_T + t.EAR_BLEND, 400, -10, 200)).bounding_box()
    for text, ok in [("valid, one solid", s.is_valid and len(s.solids()) == 1), ("fits between the rails", behind.size.X <= RACK_OPENING - 1),
                     (f"{RACK_DEPTH - depth:.0f} mm of rack behind it for the cable", RACK_DEPTH - depth > 40), ("fits the P1S", depth <= 250 and t.PANEL_W <= 256),
                     ("stays inside its 2U", s.bounding_box().min.Z > -.01 and s.bounding_box().max.Z <= t.UNITS * t.U - .9)]:
        print("ok  " if ok else "FAIL", name, text); bad += not ok
raise SystemExit(bad > 0)
