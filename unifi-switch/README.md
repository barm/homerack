# unifi-switch

A 1U mount for a UniFi Flex 2.5G 8 switch (USW-Flex-2.5G-8, the 212.9 x 76 mm one), ports to the front.

![Preview](docs/preview.png)

```bash
uv run --python 3.12 --with build123d switch_tray.py                      # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py                            # fit checks
uv run --python 3.12 ../common/slice.py out/unifi-switch-print.stl --slow 0
```

- **Printing:** front face down, no supports, PETG, 3 walls, 15% gyroid. About 71 g and 2 h 35 min on a P1S.
- **Fitting:** the switch drops in from above, with 0.2 mm of room a side. The rear corners of the tray hold it when a plug goes in, and
  the front plate when one comes out.
- **USB-C power:** the notch at the top right of the window takes the cable back through the plate. Put the plug through the window before
  the switch goes in.
- **Other switches:** it only fits this model. The Flex 2.5G 8 PoE is deeper.
- **Not printed yet.** The shape comes from the 3D model on
  [Ubiquiti's store page](https://store.ui.com/us/en/products/usw-flex-2-5g-8), which is 32.5 mm tall; their spec sheet says 33.5. Either fits.

[MIT](../LICENSE-MIT) or [Apache 2.0](../LICENSE-APACHE).
