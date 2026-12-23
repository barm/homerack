"""Render docs/preview.png: two shelves in 4U with stand-ins for an 11-inch iPad and a Kindle.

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
    s, z, y = t.shelf(), t.FLOOR_TOP, t.THICK_T + 1
    lower, upper = mesh(s), mesh(s, t.UNITS * t.U)
    ipad = mesh(t.box(-89.5, 89.5, y, y + 250, z, z + 7))
    kindle = mesh(t.box(-55, 55, y, y + 160, z, z + 8), t.UNITS * t.U)
    items = [(lower, "#9db0ca"), (upper, "#cbb59c"), (ipad, "#333333"), (kindle, "#333333")]
    views = [("Two shelves in 4U, front", items, (330, -640, 330)), ("Rear", items, (380, 640, 380)),
             ("Straight on", items, (0, -700, 88)), ("One shelf, from below", items[:1], (-300, 420, -330))]
    p = pv.Plotter(shape=(2, 2), window_size=(1800, 1300), border=False)
    for i, (title, show, pos) in enumerate(views):
        p.subplot(i // 2, i % 2); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in show:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 90, 88 if len(show) > 1 else 44), (0, 0, 1)]; p.reset_camera(); p.camera.zoom(1.3)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
