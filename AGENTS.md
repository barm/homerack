# Working in homerack

- Each folder is one mount: a model script (`duo.py`, `trio.py`, `tray.py`, `patch_panel.py`, `switch_tray.py`,
  `open_shelf.py`), `check.py`, `fea.py`, `render.py` and a README with a picture. `out/` and `fea/` are generated and not
  committed.
- After changing a model, run its `check.py`, then `render.py` to refresh `docs/preview.png`. In `mac-mini-duo` and
  `mac-mini-trio`, run the model script first: `render.py` reads `out/`.
- A change in `common/` affects every mount, so run all six `check.py`.
- X is rack width (seen from the front, left is negative), Y is depth, Z is up. In `mac-mini-duo`, z = 0 is the underside of
  the Mac's foot, which hangs in the round opening, and the Mac's top is z = 50. In the others it's the bottom of the rack space.
- Parts print front face down with no supports, so Y is the build direction. Anything facing -Y is an
  overhang: keep it at 45 degrees or a small arch. `shelf-2u` is the exception: it prints on its floor.
- `fea.py` needs CalculiX (`CCX` overrides its path). Its loads and strengths are assumptions, listed in the files.
- **Licenses:** `mac-mini-duo` is a remix under CC BY-NC 4.0; the rest is MIT or Apache 2.0. Never import from that folder, or
  copy shapes out of it, in the others or in `common/`. Keep the credit to Sp3lllz in its README, in its model script and in
  the notes of any release with its files. Don't commit the original mesh.
- Don't name private repos, hosts or paths in files, commits, issues or pull requests here.
- Use US spelling everywhere, code names included: center, not centre.
