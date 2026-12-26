"""Render docs/preview.png from the STLs in out/ (run duo.py first).

    uv run --python 3.12 --with build123d --with pyvista render.py
"""
import tempfile
from pathlib import Path

import duo as s
import pyvista as pv
from build123d import export_stl
from check import PITCH, mac, ssd

HERE = Path(__file__).resolve().parent
pv.OFF_SCREEN = True
BLUE, TAN, MAC, SSD = "#9db0ca", "#cbb59c", "#e4e4e4", "#555555"


def load(name, dz=0):
    return pv.read(HERE / "out" / f"{name}.stl").translate((0, 0, dz))


def mesh_of(shape):
    with tempfile.TemporaryDirectory() as d:
        export_stl(shape, f"{d}/m.stl")
        return pv.read(f"{d}/m.stl")


def pair(ssds):
    """Both shelves with their Macs, and SSDs if asked."""
    tail = "-ssd" if ssds else ""
    devices = [(mesh_of(mac(s.mac_centre(ssds))), MAC)] + ([(mesh_of(ssd(s.FLOOR + s.SSD_H)), SSD)] if ssds else [])
    return [(load(f"duo-lower{tail}"), BLUE), (load(f"duo-upper{tail}", PITCH), TAN)] + \
        [(m.translate((0, 0, dz)), c) for dz in (0, PITCH) for m, c in devices]


def rails():
    """The rack's rails behind the ears, in alternating shades so each rack unit shows."""
    return [(mesh_of(s.box(*sorted((sx * s.RACK_OPENING / 2, sx * 137)), s.EAR_T, s.EAR_T + 2, s.BASE + u * s.U, s.BASE + (u + 1) * s.U)),
             "#8a8a8a" if u % 2 else "#c4c4c4") for sx in (-1, 1) for u in range(3)]


def main():
    plain, with_ssd, one = pair(False), pair(True), [(load("duo-lower"), BLUE)]
    front, angle, rear, below = (0, -600, s.BASE + 1.5 * s.U), (-250, -420, 260), (-300, 450, 220), (-250, 420, -330)
    views = [("Two Mac minis in 3U", plain + rails(), front), ("Front", plain, angle), ("Rear", plain, rear),
             ("With SSD enclosures, also 3U", with_ssd + rails(), front), ("Front", with_ssd, angle), ("Rear", with_ssd, rear),
             ("One shelf (duo-lower)", one, angle), ("Rear", one, rear), ("From below", one, below)]
    p = pv.Plotter(shape=(3, 3), window_size=(2100, 1650), border=False)
    for i, (title, items, pos) in enumerate(views):
        p.subplot(i // 3, i % 3)
        p.set_background("white")
        p.add_text(title, font_size=11, color="black")
        for m, c in items:
            p.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=30)
        if pos == front:
            p.enable_parallel_projection()
            p.add_point_labels([(150, 0, s.BASE + (u + .5) * s.U) for u in range(3)], ["1U", "2U", "3U"], font_size=26, text_color="black",
                               shape=None, show_points=False, always_visible=True, justification_horizontal="center", justification_vertical="center")
            p.camera_position = [pos, (0, 0, pos[2]), (0, 0, 1)]
            p.camera.parallel_scale = 137
        else:
            p.camera_position = [pos, (0, 55, 32), (0, 0, 1)]
            p.reset_camera()
            p.camera.zoom(1.05)
    (HERE / "docs").mkdir(exist_ok=True)
    p.screenshot(HERE / "docs" / "preview.png")


if __name__ == "__main__":
    main()
