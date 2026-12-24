# Working in homerack

- `mac-mini-shelf/shelf.py` is the source of truth. `out/` and `fea/` are generated and not committed.
- After changing `shelf.py`, run `check.py`, then `render.py` to refresh `docs/preview.png`.
- X is rack width (seen from the front, left is negative), Y is depth, Z is up. z = 0 is the underside of
  the Mac's foot, which hangs in the round opening; the Mac's top is z = 50.
- Parts print front face down with no supports, so Y is the build direction. Anything facing -Y is an
  overhang: keep it at 45 degrees or a small arch.
- `fea.py` needs CalculiX (`CCX` overrides its path). Its loads and strengths are assumptions, listed in the file.
- The design is a remix. Don't commit the original mesh or make this repo public without checking its license.
- `mac-mini-trio/trio.py` has its own coordinates: z = 0 is the bottom of the 3U space, and the Macs stand on edge.
