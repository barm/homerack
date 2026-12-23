"""Render docs/preview.png: both mounts, above a stand-in for the switch.

    uv run --python 3.12 --with build123d --with pyvista --with shapely render.py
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
    P = {k: n.MOUNTS[k]() for k in ("hdhomerun", "patch-panel")}
    TAN, BLUE = "#cbb59c", "#9db0ca"
    jacks = [(mesh(n.coupler(x, z)), "#d9d9d9") for x, z in n.ROW] + \
        [(mesh(n.box(x - 5.8, x + 5.8, -.3, 1, z + 3.5, z + 12)), "#222222") for x, z in n.ROW]
    x4, z4 = n.ROW[3]
    half = n.box(x4 - 60, x4, -20, 90, -20, 60)
    cut = [(mesh(P["patch-panel"] & half), BLUE), (mesh(n.coupler(x4, z4) & half), "#e8a33d")]
    switch = [(mesh(n.box(-106.4, 106.4, 6, 82, -39, -5.5)), "#eeeeee")] + \
        [(mesh(n.box(x - 6, x + 6, 5.7, 7, -28, -17)), "#222222") for x in n.PORTS]
    tray = [(mesh(P["hdhomerun"], n.U), TAN), (mesh(device(-n.TRAY_W / 2), n.U), "#333333")]
    front, back = (0, -700, 20), (260, 480, 230)
    views = [("Both, above the switch", tray + [(mesh(P["patch-panel"]), BLUE)] + jacks + switch, front),
             ("Patch panel with couplers, rear", [(mesh(P["patch-panel"]), BLUE)] + jacks, back), ("Patch panel, rear from below", [(mesh(P["patch-panel"]), BLUE)], (-230, 400, -260)),
             ("Cut through one coupler: hook and latch grip the ledge", cut, (600, 16, 22))]
    p = pv.Plotter(shape=(2, 2), window_size=(2000, 1250), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 2, i % 2); p.set_background("white"); p.add_text(title, font_size=11, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 16 if pos[0] == 600 else 40, 15), (0, 0, 1)]; p.reset_camera(); p.camera.zoom(1.35)
    (HERE / "docs").mkdir(exist_ok=True); p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
