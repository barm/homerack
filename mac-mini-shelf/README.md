# mac-mini-shelf

One M4 Mac mini per shelf, with or without a UGREEN D700 SSD enclosure beside it. Two shelves stack in 3U.

![Preview](docs/preview.png)

```bash
uv run --python 3.12 --with build123d shelf.py     # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py     # fit checks
uv run --python 3.12 ../common/slice.py out/duo-lower-ssd-print.stl
```

| File | What it is |
|---|---|
| `duo-lower-ssd`, `duo-upper-ssd` | the 1.5U pair; they differ only in their screw holes |
| `duo-lower`, `duo-upper` | the same without the SSD |
| `solo-ssd`, `solo` | the original height, with and without the SSD |
| `replica` | the original redrawn, for comparison |

- **Printing:** use the `out/*-print.stl` files, already turned front face down. No supports, PETG, 3 walls, 15% gyroid.
  Slow down between 107 and 127 mm for the flat span at the back of the Mac opening; `slice.py` does this by default.
- **Mounting:** load each Mac from above before mounting the shelf over it. Use washers, and screws about 1 mm longer than
  for the original.
- **Ears:** the 1.5U shelves have 4 mm ears with a 1 mm radius behind them, 220 mm wide in all.

## Credit and license

Remixed from [Mac Mini M4 10 Inch Rack (New Versions!)](https://www.printables.com/model/1154323-mac-mini-m4-10-inch-rack-new-versions)
by [Sp3lllz](https://www.printables.com/@Sp3lllz_2847772), licensed
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). This folder has the [same license](LICENSE): share and change
it with credit, but not commercially.

**Changed from the original:** redrawn in CAD from its measurements, made 1.5U high so two fit in 3U, with front air
intakes, curved buttresses, thicker ears and an optional SSD cradle.
