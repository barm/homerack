# mac-mini-trio

Three M4 Mac minis standing on edge, side by side, in 3U. Not printed yet.

![Preview](docs/preview.png)

```bash
uv run --python 3.12 --with build123d trio.py                             # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py                            # fit checks
uv run --python 3.12 ../common/slice.py out/trio-print.stl --walls 5 --solid 4 --band 131 133
```

- **Before printing:** measure a Mac's body without its foot. It is drawn as 43.5 mm thick, which hasn't been checked with
  calipers, and fits up to 44.2.
- **Printing:** front face down, no supports, PETG. The five walls and the solid panel matter: `fea.py` assumes they are solid.
- **Airflow:** each Mac's underside faces left (seen from the front), onto an air gap fed by the slots in the panel.
- **Power buttons:** at the top rear, reached from behind just under the top bar.
- **Mounting:** load the Macs from above before mounting anything over them. Use a screw at the top and the bottom of each
  side: the lower ones alone are not enough.

[MIT](../LICENSE-MIT) or [Apache 2.0](../LICENSE-APACHE).
