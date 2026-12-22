"""Build a Bambu Studio project for a shelf and slice it, to get real filament and time figures.

    uv run --python 3.12 slice.py out/duo-lower-ssd-print.stl [options]

Needs `bambu-studio` (nix-public#bambu-studio), or its path in BAMBU. The project prints
slowly through the flat span at the back of the Mac's opening, and --solid can make the front panel solid.
"""
import argparse, json, os, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path

BAMBU = os.environ.get("BAMBU") or shutil.which("bambu-studio")
SPEEDS = ("outer_wall_speed", "inner_wall_speed", "sparse_infill_speed", "internal_solid_infill_speed",
          "top_surface_speed", "gap_infill_speed", "bridge_speed", "overhang_1_4_speed", "overhang_2_4_speed",
          "overhang_3_4_speed", "overhang_4_4_speed")


def preset(kind, name):
    """A Bambu system preset with everything it inherits filled in, which the command line needs."""
    root = Path(BAMBU).resolve().parents[1] / "Applications/BambuStudio.app/Contents/Resources/profiles/BBL"
    d = json.loads((root / kind / f"{name}.json").read_text())
    base = preset(kind, d["inherits"]) if d.get("inherits") else {}
    for inc in d.get("include", []):
        base |= {k: v for k, v in preset(kind, inc).items() if k not in ("name", "inherits", "from", "type", "instantiation")}
    return base | d


def add_bands(src, dst, bands):
    """Copy a project, adding height range modifiers (from, to, settings) to its one object."""
    xml = "".join(f'<range min_z="{a}" max_z="{b}"><option opt_key="layer_height">0.2</option>'
                  + "".join(f'<option opt_key="{k}">{v}</option>' for k, v in o.items()) + "</range>" for a, b, o in bands)
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zi.namelist():
            zo.writestr(n, zi.read(n))
        zo.writestr("Metadata/layer_config_ranges.xml", f'<?xml version="1.0" encoding="utf-8"?>\n<objects><object id="1">{xml}</object></objects>')


def mark_changed(src, dst, keys):
    """List our changes to the preset in the project; Bambu Studio resets any setting that isn't listed when it opens it."""
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as b:
        for i in a.infolist():
            data = a.read(i)
            if i.filename == "Metadata/project_settings.config":
                c = json.loads(data)
                known = c["different_settings_to_system"]
                known[0] = ";".join(sorted(set(filter(None, known[0].split(";"))) | {k for k in keys if k in c and k not in ("from", "inherits")}))
                data = json.dumps(c, indent=4).encode()
            b.writestr(i, data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stl"); ap.add_argument("--out", default="out")
    ap.add_argument("--printer", default="Bambu Lab P1S 0.4 nozzle")
    ap.add_argument("--process", default="0.20mm Standard @BBL X1C")
    ap.add_argument("--filament", default="Generic PETG")
    ap.add_argument("--walls", type=int, default=3); ap.add_argument("--infill", type=int, default=15)
    ap.add_argument("--solid", type=float, default=0, help="height printed solid from the bed, mm")
    ap.add_argument("--slow", type=float, default=50, help="top speed in the slow band, mm/s; 0 for no slow band")
    a = ap.parse_args()
    out = Path(a.out).resolve(); out.mkdir(exist_ok=True); name = Path(a.stl).stem.removesuffix("-print")
    base = preset("process", a.process)
    process = base | dict(wall_loops=str(a.walls), sparse_infill_density=f"{a.infill}%",
        sparse_infill_pattern="gyroid", enable_support="0", brim_type="no_brim", curr_bed_type="Textured PEI Plate")
    ranges = [(0, a.solid, dict(sparse_infill_density="100%", sparse_infill_pattern="zig-zag"))] if a.solid else []
    if a.slow:
        cap = {k: ",".join(f"{min(float(x), a.slow):g}" if "%" not in x and float(x) > 0 else x
                          for x in (process[k] if isinstance(process[k], list) else [process[k]])) for k in SPEEDS if k in process}
        ranges.append((107, 127, cap))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); files = {}
        for kind, n, p in (("machine", a.printer, preset("machine", a.printer)), ("process", a.process, process), ("filament", a.filament, preset("filament", a.filament))):
            p.pop("inherits", None); p["from"] = "system"; files[kind] = d / f"{kind}.json"; files[kind].write_text(json.dumps(p))
        run = lambda *args: subprocess.run(
            [BAMBU, "--datadir", str(d / "data"), "--load-settings", f"{files['machine']};{files['process']}",
             "--load-filaments", str(files["filament"]), "--orient", "0", "--ensure-on-bed", "--outputdir", str(d), *args],
            capture_output=True, text=True)
        run("--arrange", "1", "--export-3mf", "made.3mf", str(Path(a.stl).resolve()))
        add_bands(d / "made.3mf", d / "bands.3mf", ranges)
        r = run("--arrange", "0", "--slice", "0", "--export-3mf", "sliced.3mf", str(d / "bands.3mf"))
        if r.returncode or not (d / "sliced.3mf").exists():
            raise SystemExit(f"slicing failed ({r.returncode})\n{(d / 'result.json').read_text()[:600] if (d / 'result.json').exists() else r.stderr[-1500:]}")
        z = zipfile.ZipFile(d / "sliced.3mf")
        gcode = z.read(next(n for n in z.namelist() if n.endswith(".gcode"))).decode()
        info = z.read("Metadata/slice_info.config").decode()
        mark_changed(d / "sliced.3mf", out / f"{name}.3mf", [k for k in process if process[k] != base.get(k)])
    get = lambda pat, s: (re.search(pat, s) or [None, "?"])[1]
    print(json.dumps(dict(name=name, walls=a.walls, infill=a.infill, solid=a.solid, slow=a.slow,
                          grams=get(r'key="weight" value="([^"]+)"', info), seconds=get(r'key="prediction" value="([^"]+)"', info),
                          warnings=re.findall(r'<warning msg="([^"]+)"', info), layers=get(r"total layer number: (\d+)", gcode))))


if __name__ == "__main__":
    main()
