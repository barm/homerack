# shelf-2u

A plain 2U shelf, 213 x 245 mm inside, boxed in at the sides and back. The front is open and level with the floor, so
longer things can stick out: an iPad Pro 11 does by about 9 mm.

![Preview](docs/preview.png)

```bash
uv run --python 3.12 --with build123d open_shelf.py                       # STEP and STL files in out/
uv run --python 3.12 --with build123d check.py                            # fit checks
uv run --python 3.12 ../common/slice.py out/shelf-2u-print.stl --slow 0 --walls 6 --infill 10
```

- **Printing:** it sits on its floor, not face down like the others, so the back wall needs no support. It fills a P1S's plate:
  clean it to the edges.
- **Walls:** `--walls 6` makes the walls and ears solid. Don't lower it: hollow ears are much weaker.
- **Mounting:** use four screws a side.

[MIT](../LICENSE-MIT) or [Apache 2.0](../LICENSE-APACHE).
