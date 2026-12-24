# homerack

Printed parts for a 10-inch home rack.

Ready-made print files (STL, STEP and sliced Bambu Studio 3MF) are on the
[releases page](https://github.com/barm/homerack/releases).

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

Print the `out/*-print.stl` files: they are already turned front face down. No supports, PETG, 3
walls, 15% gyroid. Slow down between 107 and 127 mm for the flat span at the back of the Mac opening.

`slice.py` builds a Bambu Studio project with those settings, for a P1S and generic PETG, and reports the grams and time. It needs
`bambu-studio`, packaged for macOS in barm/nix-public:

```bash
uv run --python 3.12 slice.py out/duo-lower-ssd-print.stl
```

`--at X Y` moves the part right and back from the middle of the plate, in mm. Use a different spot each time so the plate
wears evenly: 1U panels fit at `--at 0 -75`, `0 -25`, `0 25` and `0 75`.

| File | What it is |
|---|---|
| `duo-lower-ssd`, `duo-upper-ssd` | the 1.5U pair; they differ only in their screw holes |
| `duo-lower`, `duo-upper` | the same without the SSD |
| `solo-ssd`, `solo` | the original height, with and without the SSD |
| `replica` | the original redrawn, for comparison |

The 1.5U ears are 4 mm thick with a 1 mm radius behind them, 220 mm wide in all, to fit a rack
measured at 221 mm between the rails. Use washers, and screws about 1 mm longer than for the original.

Load each Mac from above before mounting the shelf over it.

## [mac-mini-trio](mac-mini-trio)

Three M4 Mac minis standing on edge, side by side, in 3U. Not printed yet.

![Preview](mac-mini-trio/docs/preview.png)

```bash
cd mac-mini-trio
uv run --python 3.12 --with build123d trio.py                             # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py                            # fit checks
uv run --python 3.12 ../mac-mini-shelf/slice.py out/trio-print.stl --walls 5 --solid 4 --band 131 133
```

Each Mac's underside faces left (seen from the front), onto an air gap fed by the slots in the panel. Its power button is at
the top rear, reached from behind just under the top bar. Load the Macs from above before mounting anything over them. Use a
screw at the top and the bottom of each side: the lower ones alone are not enough.

The five walls and the solid panel matter: `fea.py` assumes they are solid. Before printing, measure a Mac's body without its
foot. It is drawn as 43.5 mm thick, from the original mesh, and fits up to 44.2.

## [network-mounts](network-mounts)

1U mounts for an HDHomeRun Flex Duo and 9 UniFi Cat6A keystone couplers, as two separate panels. The couplers sit
in a single row, centred over ports 1 to 8 of the switch below, with one more for its PoE input.

![Preview](network-mounts/docs/preview.png)

```bash
cd network-mounts
uv run --python 3.12 --with build123d network.py                          # STEP and STL files in out/
uv run --python 3.12 --with build123d --with shapely check.py             # fit, lock and insertion checks
uv run --python 3.12 ../mac-mini-shelf/slice.py out/patch-panel-print.stl --slow 0
```

`coupler-test` is one socket, for trying a coupler before printing the panel. The fit is confirmed in PETG on a P1S.

## [shelf-2u](shelf-2u)

A plain 2U shelf, 213 x 245 mm inside, boxed in at the sides and back. The front is open and level with the floor, so
longer things can stick out: an iPad Pro 11 does by about 9 mm.

![Preview](shelf-2u/docs/preview.png)

```bash
cd shelf-2u
uv run --python 3.12 --with build123d open_shelf.py                       # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py                            # fit checks
uv run --python 3.12 ../mac-mini-shelf/slice.py out/shelf-2u-print.stl --slow 0 --walls 6 --infill 10
```

It prints sitting on its floor, not face down like the others, so the back wall needs no support. It fills a P1S's plate:
clean it to the edges. Use four screws a side. `--walls 6` makes the walls and ears solid. Don't lower it: hollow
ears are much weaker.

## [printer](printer)

`p1s.py` runs a Bambu P1S over the local network: status, camera, light, and printing.
Printing, pausing and stopping need LAN Only Mode and Developer Mode on the printer; in cloud mode it refuses them (error 0502-4007). The access code (on the printer's screen) stays in the login keychain; `setup` saves the address and certificate.

```bash
security add-generic-password -a bambu -s bambu-p1s-access-code -w    # asks for the code
printer/p1s.py setup PRINTER_IP
printer/p1s.py status            # --json for everything
printer/p1s.py camera bed.jpg --light    # one picture, with the light on; may need LAN live view turned on
printer/p1s.py light on
printer/p1s.py print part.3mf --slot A4    # checks the sliced file and the filament; add --plate-checked to upload and start
printer/p1s.py pause                       # or resume, stop
uv run --python 3.12 printer/test_p1s.py    # tests, against a fake printer
```

Look at the plate before every print: it must be on, with nothing on it. The camera can't see it while the bed is down after a print.

Tried on a P1S on a separate IoT network that the Mac can reach: status, camera, light, uploading, and a harmless print
command. Starting, pausing and stopping a real print are only tested against the fake printer so far.
