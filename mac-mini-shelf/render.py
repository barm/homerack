"""Render docs/preview.png from the STLs in out/ (run shelf.py first).

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import pyvista as pv
import shelf as s
from build123d import export_stl
from check import PITCH, mac, ssd

HERE = Path(__file__).resolve().parent
pv.OFF_SCREEN = True
BLUE, TAN = "#9db0ca", "#cbb59c"


def load(name, dz=0):
    return pv.read(HERE / "out" / f"{name}.stl").translate((0, 0, dz))


def mesh_of(shape):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl")
        return pv.read(f"{d}/m.stl")


def main():
    lower, upper = load("duo-lower-ssd"), load("duo-upper-ssd", PITCH)
    devices = [(mesh_of(mac(s.mac_centre(True))), "#e4e4e4"), (mesh_of(ssd(s.FLOOR + s.SSD_H)), "#555555")]
    stack = [(lower, BLUE), (upper, TAN)] + [(m.translate((0, 0, dz)), c) for dz in (0, PITCH) for m, c in devices]
    views = [("Lower shelf, front", [(lower, BLUE)], (-250, -420, 260)),
             ("Lower shelf, rear", [(lower, BLUE)], (-300, 420, 300)),
             ("Lower shelf, from below", [(lower, BLUE)], (-250, 420, -330)),
             ("3U front", stack, (0, -600, 66)),
             ("3U stack", stack, (-250, -420, 260)),
             ("3U stack, rear", stack, (-300, 450, 220))]
    p = pv.Plotter(shape=(2, 3), window_size=(2100, 1200), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 3, i % 3)
        p.set_background("white")
        p.add_text(title, font_size=10, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 55, 32), (0, 0, 1)]
        p.reset_camera()
        p.camera.zoom(1.25)
    (HERE / "docs").mkdir(exist_ok=True)
    p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
