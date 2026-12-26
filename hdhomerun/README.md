# hdhomerun

A 1U mount for an HDHomeRun Flex Duo. It drops in from above, with its ports facing the back.

![Preview](docs/preview.png)

```bash
uv run --python 3.12 --with build123d tray.py                             # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py                            # fit checks
uv run --python 3.12 ../common/slice.py out/hdhomerun-print.stl --slow 0
```

- **Printing:** front face down, no supports, PETG, 3 walls, 15% gyroid.
- **Fit:** 0.2 mm of room a side. The first print had 0.4 mm and was loose; the tighter one hasn't been printed yet.
- **Weak spot:** don't lean on the back edge. In the stress model a 50 N press there is slightly over the limit. The device's own
  weight is fine, with a margin of about 20.

## Credit and license

The tray is the [Mac mini shelf](../mac-mini-shelf)'s cradle, which is remixed from
[Mac Mini M4 10 Inch Rack (New Versions!)](https://www.printables.com/model/1154323-mac-mini-m4-10-inch-rack-new-versions)
by [Sp3lllz](https://www.printables.com/@Sp3lllz_2847772), licensed
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). This folder has the [same license](LICENSE).

**Changed from the original:** resized for the HDHomeRun, on a new 1U panel, with a front window, side slots and curved buttresses.
