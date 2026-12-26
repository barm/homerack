"""Render docs/preview.png.

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import pyvista as pv
import tray as t
from build123d import export_stl
from check import device

pv.OFF_SCREEN = True
HERE = Path(__file__).resolve().parent


def mesh(shape, dz=0):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl", tolerance=.02, angular_tolerance=.1)
        return pv.read(f"{d}/m.stl").translate((0, 0, dz))


def main():
    mount, box = (mesh(t.mount()), "#9db0ca"), (mesh(device()), "#555555")
    views = [("Front, with the HDHomeRun", [mount, box], (-250, -420, 220)), ("Rear, with the HDHomeRun", [mount, box], (-280, 430, 230)),
             ("Rear", [mount], (-280, 430, 230)), ("From below", [mount], (-250, 420, -300))]
    p = pv.Plotter(shape=(2, 2), window_size=(1800, 1000), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 2, i % 2); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 55, 20), (0, 0, 1)]; p.reset_camera(); p.camera.zoom(1.45)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
