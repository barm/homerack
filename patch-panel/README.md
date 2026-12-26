# patch-panel

A 1U patch panel for 9 UniFi Cat6A keystone couplers. They sit in a single row, centered over ports 1 to 8 of a UniFi Flex
2.5G 8 switch below, with one more for its PoE input.

![Preview](docs/preview.png)

```bash
uv run --python 3.12 --with build123d patch_panel.py                      # STEP and STL files in out/
uv run --python 3.12 --with build123d --with shapely check.py             # fit, lock and insertion checks
uv run --python 3.12 ../common/slice.py out/patch-panel-print.stl --slow 0
```

- **Printing:** front face down, no supports, PETG, 3 walls, 15% gyroid.
- **Try the fit first:** `coupler-test` is one socket, for trying a coupler before printing the panel. The fit is confirmed in PETG
  on a P1S.
- **Couplers** go in from behind and lock. The hook and latch take the push of a plug, the side ribs the pull.

[MIT](../LICENSE-MIT) or [Apache 2.0](../LICENSE-APACHE).
