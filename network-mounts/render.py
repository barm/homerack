"""Render docs/preview.png: the separate and combined mounts, above a stand-in for the switch.

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

from check import device                   # first: network adds ../mac-mini-shelf, which has its own check.py

import network as n
import pyvista as pv
from build123d import export_stl

pv.OFF_SCREEN = True
HERE = Path(__file__).resolve().parent


def mesh(shape, dz=0):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl", tolerance=.02, angular_tolerance=.1)
        return pv.read(f"{d}/m.stl").translate((0, 0, dz))


def main():
    P = {k: n.MOUNTS[k]() for k in ("hdhomerun", "patch-panel", "combined")}
    TAN, BLUE = "#cbb59c", "#9db0ca"
    jacks = lambda places, dz: [(mesh(n.box(x - 8, x + 8, 0, 31.2, z - 7.2, z + 7.2), dz), "#d9d9d9") for x, z in places] + \
        [(mesh(n.box(x - 4.2, x + 4.2, -.3, 1, z - 5.8, z + 5.8), dz), "#222222") for x, z in places]
    switch = [(mesh(n.box(-106.4, 106.4, 6, 82, -39, -5.5)), "#eeeeee")] + \
        [(mesh(n.box(x - 6, x + 6, 5.7, 7, -28, -17)), "#222222") for x in n.PORTS]
    sep = [(mesh(P["patch-panel"]), BLUE), (mesh(P["hdhomerun"], n.U), TAN), (mesh(device(-n.TRAY_W / 2), n.U), "#333333")] + jacks(n.STAGGERED, 0) + switch
    com = [(mesh(P["combined"]), BLUE), (mesh(device(n.EDGE - n.TRAY_W)), "#333333")] + jacks(n.BLOCK, 0) + switch
    front, back = (0, -700, 20), (260, 480, 230)
    views = [("Separate, 2U, above the switch", sep, front), ("HDHomeRun tray, rear", [(mesh(P["hdhomerun"]), TAN)], back), ("Patch panel, rear", [(mesh(P["patch-panel"]), BLUE)], back),
             ("Combined, 1U, above the switch", com, front), ("Combined, rear", [(mesh(P["combined"]), BLUE)], back), ("Combined, from below", [(mesh(P["combined"]), BLUE)], (-260, 420, -260))]
    p = pv.Plotter(shape=(2, 3), window_size=(2400, 1150), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 3, i % 3); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 40, 15), (0, 0, 1)]; p.reset_camera(); p.camera.zoom(1.35)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
