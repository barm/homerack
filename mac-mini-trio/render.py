"""Render docs/preview.png from out/trio.stl (run trio.py first).

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import pyvista as pv
import trio as t
from build123d import export_stl

HERE = Path(__file__).resolve().parent
pv.OFF_SCREEN = True


def main():
    with tempfile.TemporaryDirectory() as d:
        macs = []
        for i in range(t.BAYS):
            export_stl(t.mac(i), f"{d}/{i}.stl"); macs.append((pv.read(f"{d}/{i}.stl"), "#e4e4e4"))
    mount = (pv.read(HERE / "out" / "trio.stl"), "#9db0ca")
    lifted = [(m.translate((0, 0, 75 * (i == 1))), c) for i, (m, c) in enumerate(macs)]
    views = [("Front", [mount], (-250, -420, 260)), ("Rear", [mount], (-260, 450, 260)),
             ("Three Macs, drop in from above", [mount, *lifted], (-250, -420, 260)), ("Three Macs, rear", [mount, *macs], (-260, 450, 200))]
    p = pv.Plotter(shape=(2, 2), window_size=(1800, 1300), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 2, i % 2)
        p.set_background("white"); p.add_text(title, font_size=10, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        p.camera_position = [pos, (0, 65, 66), (0, 0, 1)]
        p.reset_camera(); p.camera.zoom(1.3)
    (HERE / "docs").mkdir(exist_ok=True)
    p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
