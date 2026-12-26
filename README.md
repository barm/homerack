# homerack

3D printed mounts for a 10-inch home rack, drawn in Python with [build123d](https://github.com/gumyr/build123d).

| Mount | Height | Printed? | License |
|---|---|---|---|
| [mac-mini-duo](mac-mini-duo): two M4 Mac minis, one above the other, with or without SSD enclosures | 3U | Yes, without the SSD | [CC BY-NC 4.0](mac-mini-duo/LICENSE) |
| [mac-mini-trio](mac-mini-trio): three M4 Mac minis, side by side on edge | 3U | Not yet | MIT or Apache 2.0 |
| [hdhomerun](hdhomerun): an HDHomeRun Flex Duo | 1U | An earlier, looser version | [CC BY-NC 4.0](hdhomerun/LICENSE) |
| [patch-panel](patch-panel): 9 UniFi Cat6A keystone couplers | 1U | Yes | MIT or Apache 2.0 |
| [unifi-switch](unifi-switch): a UniFi Flex 2.5G 8 switch | 1U | Not yet | MIT or Apache 2.0 |
| [shelf-2u](shelf-2u): a plain shelf | 2U | Yes | MIT or Apache 2.0 |

<p>
<a href="mac-mini-duo"><img src="mac-mini-duo/docs/preview.png" width="98%" alt="Two Mac minis in 3U, with and without SSD enclosures"></a>
<a href="mac-mini-trio"><img src="mac-mini-trio/docs/preview.png" width="49%" alt="Three Mac minis on edge in 3U"></a>
<a href="hdhomerun"><img src="hdhomerun/docs/preview.png" width="49%" alt="HDHomeRun mount"></a>
<a href="patch-panel"><img src="patch-panel/docs/preview.png" width="49%" alt="Patch panel with couplers"></a>
<a href="unifi-switch"><img src="unifi-switch/docs/preview.png" width="49%" alt="Mount for a UniFi Flex 2.5G 8 switch"></a>
<a href="shelf-2u"><img src="shelf-2u/docs/preview.png" width="49%" alt="2U shelf"></a>
</p>

Ready-made print files (STL, STEP and sliced Bambu Studio 3MF) are on the
[releases page](https://github.com/barm/homerack/releases).

All of them fit a rack measured at 221 mm between the rails. Everything but the 2U shelf prints front face down with no
supports. [common](common) has the shared rack sizes, the slicing script and the stress solver.

```bash
cd patch-panel
uv run --python 3.12 --with build123d patch_panel.py                  # STEP and STL files in out/
uv run --python 3.12 ../common/slice.py out/patch-panel-print.stl     # sliced project; each README has its settings
```

## License

- **[mac-mini-duo](mac-mini-duo) and [hdhomerun](hdhomerun):** [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/),
  so no commercial use. They are remixed from
  [Mac Mini M4 10 Inch Rack (New Versions!)](https://www.printables.com/model/1154323-mac-mini-m4-10-inch-rack-new-versions)
  by [Sp3lllz](https://www.printables.com/@Sp3lllz_2847772), which has the same license. Their READMEs say what was changed.
- **Everything else:** [MIT](LICENSE-MIT) or [Apache 2.0](LICENSE-APACHE), whichever you prefer.
