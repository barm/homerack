# homerack

Printed parts for a 10-inch home rack.

## [mac-mini-shelf](mac-mini-shelf)

Two M4 Mac minis, each with a UGREEN D700 SSD enclosure, in 3U.

![Preview](mac-mini-shelf/docs/preview.png)

Remixed from [Printables 1154323](https://www.printables.com/model/1154323-mac-mini-m4-10-inch-rack-new-versions).
Check that model's license before sharing any of this; the original file is not in this repo.

```bash
cd mac-mini-shelf
uv run --python 3.12 --with build123d shelf.py     # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py     # fit checks
```

Print the `out/*-print.stl` files: they are already turned front face down. No supports, PETG, 4 to 5
walls, and slow down between 107 and 127 mm for the flat span at the back of the Mac opening.

| File | What it is |
|---|---|
| `duo-lower-ssd`, `duo-upper-ssd` | the 1.5U pair; they differ only in their screw holes |
| `duo-lower`, `duo-upper` | the same without the SSD |
| `solo-ssd`, `solo` | the original height, with and without the SSD |
| `replica` | the original redrawn, for comparison |

The 1.5U ears are 5 mm thick with a 1 mm radius behind them, 220 mm wide in all, to fit a rack
measured at 221 mm between the rails. Use washers, and screws about 2 mm longer than for the original.

Load each Mac from above before mounting the shelf over it.
