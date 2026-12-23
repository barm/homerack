"""Fit checks for the network mounts.

    uv run --python 3.12 --with build123d --with shapely check.py
"""
import heapq
from functools import lru_cache

import network as n
from build123d import *
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
from shelf import RACK_OPENING


def vol(a, b):
    r = a & b
    return round(sum(q.volume for q in r.solids()), 2) if r else 0


def device(x0, top=0.0):
    x, z = x0 + n.WALL + n.CLEAR / 2, n.TRAY_Z + n.TRAY_T + .01
    return n.box(x, x + n.HDHR_W, n.THICK_T + n.CLEAR / 2, n.THICK_T + n.CLEAR / 2 + n.HDHR_D, z, z + n.HDHR_H + top)


def insertion(part, x, oversize=0.0):
    """Can the coupler be put in from behind? Searches side-view positions, tilts and latch bends for a clear path.

    Returns (steps in the path or 0, largest tail-down tilt, largest tail-up tilt), tilts in degrees."""
    faces = (part & (Plane.YZ.offset(x) * Rectangle(400, 400))).faces()

    def outline(f):
        """Corner points in order, whichever way round each edge happens to run; curves become short steps."""
        lines = []
        for e in f.outer_wire().order_edges():
            m = 1 if e.geom_type == GeomType.LINE else 24
            lines.append([((e @ (k / m)).Y, (e @ (k / m)).Z) for k in range(m + 1)])
        gap = lambda p, e: min((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 for q in (e[0], e[-1]))
        lines = [e if gap(e[0], lines[i - 1]) <= gap(e[-1], lines[i - 1]) else e[::-1] for i, e in enumerate(lines)]
        return Polygon([q for e in lines for q in e[:-1]])

    outlines = [outline(f) for f in faces]
    assert all(g.is_valid and abs(g.area - f.area) < .2 for g, f in zip(outlines, faces)), "bad cross-section"
    wall = unary_union(outlines)
    H, D = n.COUPLER_H + oversize, n.COUPLER_D
    # Seen from the side the ribs overlap the guides, so they have to pass above them
    ribs = Polygon([(n.RIB_Y[0], .3), (n.RIB_Y[1], .3), (n.RIB_Y[1], H - .3), (n.RIB_Y[0], H - .3)])
    guide = Polygon([(D - n.GUIDE_L, 0), (D, 0), (D, n.KEY_Z + n.WALL_H), (D - n.GUIDE_L, n.KEY_Z + n.WALL_H)])
    rigid = unary_union([Polygon([(0, 0), (D, 0), (D, H), (0, H)]), Polygon(n.HOOK),
                         Polygon([(n.ARM_BLOCK[0], H), (n.ARM_BLOCK[1], H), (n.ARM_BLOCK[1], H + n.ARM_BLOCK[2]), (n.ARM_BLOCK[0], H + n.ARM_BLOCK[2])])])
    arm = Polygon([(d, H + h) for d, h in n.ARM])
    arms = [affinity.rotate(arm, a, origin=(15.5, H + 2.8)) for a in (0, 2, 4, 6, 8, 10, 12, 13, 14)]     # bends until it meets the body
    near = prep(wall)
    DX, DZ, DA = .1, .025, .25
    seat = n.KEY_STOP - n.RIB_Y[0]

    @lru_cache(None)
    def free(i, k, a):
        def put(g):
            g = affinity.rotate(g, -a * DA, origin=(8, 0))                     # positive a = tail down
            return affinity.translate(g, seat + i * DX, n.KEY_Z + k * DZ)
        hit = lambda g: near.intersects(g) and wall.intersection(g).area > 2e-3
        return not put(ribs).intersects(guide) and not hit(put(rigid)) and any(not hit(put(b)) for b in arms)

    goal, start = (0, 0, 0), None
    if not free(*goal):
        return 0, 0, 0
    # Work outward from the seated position; far fewer places to look than from outside
    todo, came = [(0, goal)], {goal: None}
    while todo:
        _, s = heapq.heappop(todo)
        if s[0] * DX > 25:
            start = s
            break
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            q = (s[0] + d[0], s[1] + d[1], s[2] + d[2])
            if q not in came and q[0] >= 0 and -160 <= q[1] <= 480 and abs(q[2]) <= 100 and free(*q):
                came[q] = s
                heapq.heappush(todo, (-q[0], q))
    path = []
    while start:
        path.append(start)
        start = came[start]
    return len(path), max((s[2] * DA for s in path), default=0), -min((s[2] * DA for s in path), default=0)


def main():
    failed = []

    def check(name, ok):
        print("ok  " if ok else "FAIL", name)
        if not ok:
            failed.append(name)

    built = {k: f() for k, f in n.MOUNTS.items()}
    trays = {"hdhomerun": -n.TRAY_W / 2}
    rows = {"patch-panel": n.ROW}
    for k, p in built.items():
        check(f"{k}: one valid solid", p.is_valid and len(p.solids()) == 1)
        if k == "coupler-test":
            continue
        b = (p & n.box(-200, 200, n.EAR_T + 1e-5, 200, -100, 100)).bounding_box()
        side = RACK_OPENING / 2 - max(abs(b.min.X), b.max.X)
        check(f"{k}: clears the rack rails ({side:.2f} mm a side)", side > 0.4)
        check(f"{k}: stays inside 1U", p.bounding_box().min.Z > -.01 and p.bounding_box().max.Z < n.HEIGHT + .01)
    for k, x0 in trays.items():
        check(f"{k}: HDHomeRun fits and drops straight in", vol(built[k], device(x0, 60)) == 0)
    for k, places in rows.items():
        p = built[k]
        seated = [n.coupler(x, z) for x, z in places]
        check(f"{k}: couplers fit when seated", all(vol(p, c) < .01 for c in seated))
        check(f"{k}: couplers don't touch each other", all(vol(a, b) == 0 for a, b in zip(seated, seated[1:])))
        x, z = places[3]
        mid = z + n.COUPLER_H / 2
        top, low = n.box(-200, 200, -9, 90, mid, 90), n.box(-200, 200, -9, 90, -90, mid)
        pushed = n.coupler(x, z, .8)              # the hook has about 0.2 mm of play, the latch 0.6
        check(f"{k}: locked, pushing a plug in: latch and hook both catch", vol(p, pushed & top) > .5 and vol(p, pushed & low) > .5)
        check(f"{k}: locked, pulling a plug out: ribs stop it", vol(p, n.coupler(x, z, -.4)) > .5)
        steps, down, up = insertion(p, x)
        check(f"{k}: coupler can be inserted from behind, tail tilted up {up:g} degrees at most", steps > 0)
        check(f"{k}: still goes in if the print comes out 0.1 mm tight", insertion(p, x, .1)[0] > 0)
        side = lambda dx: vol(p & n.box(-200, 200, n.COUPLER_D - 1, 90, -9, 90), n.coupler(x + dx, z))
        check(f"{k}: tail centred by the guides, 0.1 mm a side", side(0) == 0 and side(.15) > 0 and side(-.15) > 0)
        off = [round(x - q, 1) for (x, _), q in zip(places, n.PORTS)]
        print(f"     {k}: coupler minus switch port, mm: {off}")
    raise SystemExit(f"{len(failed)} check(s) failed" if failed else 0)


if __name__ == "__main__":
    main()
