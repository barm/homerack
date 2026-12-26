# common

What the mounts share.

| File | What it is |
|---|---|
| `rack.py` | rack and panel sizes, the 1U front panel, the curved buttress |
| `slice.py` | builds a sliced Bambu Studio project from an STL, and reports the grams and time |
| `stress.py` | mesher, CalculiX solver and material strengths for each mount's `fea.py` |

`slice.py` is set up for a P1S and generic PETG. It needs `bambu-studio`, packaged for macOS in
[barm/nix-public](https://github.com/barm/nix-public), or its path in `BAMBU`. Run it from the mount's own folder; that
folder's README has the settings to use.

`--at X Y` moves the part right and back from the middle of the plate, in mm. Use a different spot each time so the plate
wears evenly: 1U panels fit at `--at 0 -75`, `0 -25`, `0 25` and `0 75`.

[MIT](../LICENSE-MIT) or [Apache 2.0](../LICENSE-APACHE).
