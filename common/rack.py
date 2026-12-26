"""Sizes and helpers that every mount shares: a 10-inch rack, and the panel and screw ears that fit it.

Units mm. X = rack width (0 = panel centre), Y = depth (0 = front face), Z = up in the rack.
"""
from build123d import *
from nanocct.BRepAdaptor import BRepAdaptor_Curve
from nanocct.BRepFilletAPI import BRepFilletAPI_MakeFillet

U = 44.45
UNIT_HOLES = (6.35, 22.225, 38.1)          # screw holes in one unit
RACK_OPENING = 221.0                       # between the rails, as measured; the standard says 222.25
HOLE_X, SLOT_W, SLOT_H = 118.5, 10.88, 6.0
PANEL_W, THICK_T = 253.0, 10.0             # panel width, and its thickness between the rails
PANEL_GAP = 1.0                            # between stacked panels, so the upper one can't rub what's below
EAR_T, EAR_BLEND = 4.0, 1.0                # ear thickness, and the radius of the inside corner behind it
EAR_THICK_W = 218.0                        # thick section, narrowed so the radius still clears the rails
FACE_R = 3.0                               # rounds the four outer corners of the front face


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def stadium_y(w, y0, y1, height):
    """Plan-view (XY) slot running along Y, extruded up Z from 0."""
    return Pos(0, (y0 + y1) / 2, 0) * extrude(SlotOverall(y1 - y0, w, rotation=90), height)


def panel_1u(thick=THICK_T):
    """A 1U front panel with screw ears; z = 0 is its bottom edge. thick is its depth between the rails: EAR_T for a flat plate."""
    edge, height = EAR_THICK_W / 2, U - PANEL_GAP
    p = box(-edge, edge, 0, thick, 0, height) + box(-PANEL_W / 2, PANEL_W / 2, 0, EAR_T, 0, height)
    if thick > EAR_T:
        p = fillet([e for e in p.edges().filter_by(Axis.Z) if abs((e @ .5).Y - EAR_T) < .01 and abs(abs((e @ .5).X) - edge) < .01], EAR_BLEND)
    p = fillet([e for e in p.edges().filter_by(Axis.Y) if abs(abs((e @ .5).X) - PANEL_W / 2) < .01], FACE_R)
    for h in UNIT_HOLES:
        for sx in (-1, 1):
            p -= Pos(sx * HOLE_X, 0, h - PANEL_GAP / 2) * Rot(90, 0, 0) * extrude(SlotOverall(SLOT_W, SLOT_H), 20, both=True)
    return p


def growing_fillet(solid, edge, r0, r1):
    """Fillet whose radius grows from r0 at the panel end of the edge to r1 at the far end."""
    mk = BRepFilletAPI_MakeFillet(solid.wrapped)
    curve = BRepAdaptor_Curve(edge.wrapped)
    if curve.Value(curve.FirstParameter()).Y() > curve.Value(curve.LastParameter()).Y():
        r0, r1 = r1, r0
    mk.Add(r0, r1, edge.wrapped)
    return Compound(mk.Shape()).solid() if mk.Shape().ShapeType().name == "TopAbs_COMPOUND" else Solid(mk.Shape())


def buttress(outer, inward, width, rim, panel_z0, floor_z, end):
    """Curved support from the panel's bottom edge to a cradle's underside at floor_z, along one wall.

    It starts on the panel's own edges. The underside is an arc that arrives level with the cradle floor,
    and the outer edge's rounding grows to the cradle's rim radius, so nothing steps at either end."""
    y0, drop = THICK_T, floor_z - panel_z0
    run = end - y0
    r = (run ** 2 + drop ** 2) / (2 * drop)
    mid = (end - run / 2, floor_z - r + (r ** 2 - (run / 2) ** 2) ** 0.5)
    top = floor_z + rim + 2
    side = Plane.YZ * make_face(ThreePointArc((y0, panel_z0), mid, (end, floor_z))
                                + Polyline((end, floor_z), (end, top), (y0, top), (y0, panel_z0)))
    solid = extrude(side, width, dir=(inward, 0, 0)).solid()

    def under(x):
        return next(e for e in solid.edges() if abs((e @ 0).X - x) < .01 and abs((e @ 1).X - x) < .01
                    and abs((e @ 0).Y - (e @ 1).Y) > run - .1 and (e @ .5).Z < floor_z)

    solid = growing_fillet(solid, under(0), .2, rim)
    return Pos(outer, 0, 0) * growing_fillet(solid, under(inward * width), .2, min(1.2, width - rim - .2))
