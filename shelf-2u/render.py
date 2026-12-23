"""Render docs/preview.png.

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import open_shelf as t
import pyvista as pv
from build123d import export_stl

pv.OFF_SCREEN = True
HERE = Path(__file__).resolve().parent


def mesh(shape, dz=0):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl", tolerance=.02, angular_tolerance=.1)
        return pv.read(f"{d}/m.stl").translate((0, 0, dz))


def main():
    s = t.shelf(); one, two = (mesh(s), "#9db0ca"), (mesh(s, t.UNITS * t.U), "#cbb59c")
    views = [("Two in 4U, front", [one, two], (330, -640, 330)), ("Rear", [one, two], (380, 740, 330)),
             ("From above", [one], (-260, -420, 520)), ("From below", [one], (-330, 620, -330))]
    p = pv.Plotter(shape=(2, 2), window_size=(1800, 1300), border=False)
    for i, (title, show, pos) in enumerate(views):
        p.subplot(i // 2, i % 2); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in show:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 124, 88 if len(show) > 1 else 40), (0, 0, 1)]; p.reset_camera(); p.camera.zoom(1.3)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
