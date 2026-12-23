"""Render docs/preview.png: both shelves in 4U with stand-ins for the iPad and Kindle.

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import tablet as t
import pyvista as pv
from build123d import export_stl

pv.OFF_SCREEN = True
HERE = Path(__file__).resolve().parent


def mesh(shape, dz=0):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl", tolerance=.02, angular_tolerance=.1)
        return pv.read(f"{d}/m.stl").translate((0, 0, dz))


def main():
    up, z, grey = t.UNITS * t.U, t.FLOOR_TOP, "#333333"
    low, high = mesh(t.shelf("ipad-shelf")), mesh(t.shelf("kindle-shelf"), up)
    y, k = t.stop("ipad-shelf"), t.stop("kindle-shelf")
    ipad = mesh(t.box(-89.2, 89.2, y - 249.7, y, z, z + 5.3)); kindle = mesh(t.box(-63.7, 63.7, k - 177, k, z, z + 7.8), up)
    items = [(low, "#9db0ca"), (high, "#cbb59c"), (ipad, grey), (kindle, grey)]
    views = [("Kindle above, iPad below", items, (330, -640, 330)), ("Rear", items, (380, 740, 330)),
             ("iPad shelf, rear", [items[0], items[2]], (300, 640, 420)), ("From below", items[:1], (-330, 620, -330))]
    p = pv.Plotter(shape=(2, 2), window_size=(1800, 1300), border=False)
    for i, (title, show, pos) in enumerate(views):
        p.subplot(i // 2, i % 2); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in show:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 130, 88 if len(show) > 2 else 44), (0, 0, 1)]; p.reset_camera(); p.camera.zoom(1.3)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
