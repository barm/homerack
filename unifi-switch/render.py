"""Render docs/preview.png: the mount, with and without a stand-in for the switch.

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import pyvista as pv
import switch_tray as t
from build123d import *
from check import switch

pv.OFF_SCREEN = True
HERE = Path(__file__).resolve().parent
BLUE, WHITE, DARK = "#9db0ca", "#eeeeee", "#222222"


def mesh(shape):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl", tolerance=.02, angular_tolerance=.1)
        return pv.read(f"{d}/m.stl")


def main():
    y, z = t.Y0 + t.PLAY, t.FLOOR
    hole = lambda x, w, z0, z1: mesh(t.box(x - w / 2, x + w / 2, y - .1, y + 1, z + z0, z + z1))
    sw = [(mesh(switch()), WHITE)] + [(hole(x, 11.8, 12, 23.5), DARK) for x in t.PORTS] + \
        [(hole(61.3, 14, 11, 21), "#888888"), (hole(t.USB_C, 9, 15.3, 18.8), DARK), (hole(t.RESET, 1.6, 16.4, 18), DARK), (hole(t.LED, 1.8, 17, 18.8), "#2a7fff")]
    mount = [(mesh(t.mount()), BLUE)]
    views = [("Front", mount + sw, (0, -600, 22)), ("The switch drops in from above", mount + [(m.translate((0, 0, 45)), c) for m, c in sw], (-260, -420, 260)),
             ("Rear", mount + sw, (260, 420, 300)), ("USB-C cable notch, top right", mount + sw, (190, -190, 130)), ("Mount", mount, (-260, 420, 260)), ("From below", mount, (-250, 380, -300))]
    p = pv.Plotter(shape=(2, 3), window_size=(2100, 1100), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 3, i % 3); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        close = "notch" in title
        p.camera_position = [pos, (98, 5, 26) if close else (0, 40, 20), (0, 0, 1)]
        if close:
            p.camera.view_angle = 16
        else:
            p.reset_camera(); p.camera.zoom(1.2)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
