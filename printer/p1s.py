#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["paho-mqtt>=2.1"]
# ///
"""Read the status and camera of a Bambu P1S over the local network, and switch its light.

It can't start or change a print: in cloud mode the printer refuses those commands from anything but Bambu's own apps.
"""
import argparse, hashlib, json, os, socket, ssl, struct, subprocess, sys, threading, time
from pathlib import Path

import paho.mqtt.client as mqtt

CONFIG = Path(os.environ.get("P1S_CONFIG", "~/.config/p1s/config.json")).expanduser()
USER = "bblp"
KEYCHAIN = ("bambu", "bambu-p1s-access-code")  # account, service
MAX_FRAME = 10_000_000
SETTLE = 5  # seconds of video to skip: the first frame can be left over from the last time the camera was used


def access_code():
    account, service = KEYCHAIN
    try:
        r = subprocess.run(["security", "find-generic-password", "-a", account, "-s", service, "-w"],
                           capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        sys.exit("The keychain didn't answer; it may be waiting for approval on this Mac's screen.")
    if r.returncode or not r.stdout.strip():
        sys.exit(f"No access code in the keychain. Save it with:\n  security add-generic-password -a {account} -s {service} -w")
    return r.stdout.strip()


def fetch_cert(host, port):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    with socket.create_connection((host, port), 5) as s, ctx.wrap_socket(s) as t:
        return ssl.DER_cert_to_PEM_cert(t.getpeercert(True))


def pinned(pem):
    """Accept only the certificate saved by setup, so the access code never goes to another device."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    ctx.load_verify_locations(cadata=pem)
    return ctx


def common_name(pem):
    r = subprocess.run(["openssl", "x509", "-noout", "-subject", "-nameopt", "multiline"], input=pem, capture_output=True, text=True, check=True)
    return next(l.split("=", 1)[1].strip() for l in r.stdout.splitlines() if "commonName" in l)


def setup(a):
    conf = dict(host=a.host, mqtt_port=a.mqtt_port, camera_port=a.camera_port)
    conf["mqtt_cert"] = fetch_cert(a.host, a.mqtt_port)
    conf["serial"] = common_name(conf["mqtt_cert"])
    try:
        conf["camera_cert"] = fetch_cert(a.host, a.camera_port)
    except OSError as e:
        print(f"Camera port {a.camera_port} didn't answer ({e}); status only.", file=sys.stderr)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(conf, indent=2))
    print(f"Saved {CONFIG}: printer {conf['serial']} at {a.host}")
    print("Certificate SHA-256:", hashlib.sha256(ssl.PEM_cert_to_DER_cert(conf["mqtt_cert"])).hexdigest())


def load():
    if not CONFIG.exists():
        sys.exit("Run setup first: p1s.py setup PRINTER_IP")
    return json.loads(CONFIG.read_text())


def ask(conf, timeout, request, answer):
    """Send one request; return the first result that answer(message) gives for the printer's replies."""
    done, out = threading.Event(), {}

    def on_connect(c, _, flags, reason, props):
        if reason.is_failure:
            out["error"] = f"The printer refused the login: {reason}"
            return done.set()
        c.subscribe(f"device/{conf['serial']}/report")

    def on_subscribe(c, *_):
        c.publish(f"device/{conf['serial']}/request", json.dumps(request))

    def on_message(c, _, msg):
        found = answer(json.loads(msg.payload))
        if found is not None and "found" not in out:
            out["found"] = found
            done.set()

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.on_connect, c.on_subscribe, c.on_message = on_connect, on_subscribe, on_message
    c.username_pw_set(USER, access_code())
    c.tls_set_context(pinned(conf["mqtt_cert"]))
    c.connect(conf["host"], conf["mqtt_port"], 30)
    c.loop_start()
    ok = done.wait(timeout)
    c.disconnect(); c.loop_stop()
    if "error" in out:
        sys.exit(out["error"])
    if not ok:
        sys.exit("Connected, but the printer didn't answer in time.")
    return out["found"]


def read_status(conf, timeout):
    got = {}

    def full(m):
        p = m.get("print", {})
        got.update(p)
        return got if "gcode_state" in p and "bed_temper" in p else None  # the others are small updates

    return ask(conf, timeout, {"pushing": {"sequence_id": "0", "command": "pushall"}}, full)


def set_light(conf, mode, timeout):
    reply = ask(conf, timeout, {"system": dict(sequence_id="0", command="ledctrl", led_node="chamber_light", led_mode=mode,
                                               led_on_time=500, led_off_time=500, loop_times=0, interval_time=0)},
                lambda m: m["system"] if m.get("system", {}).get("command") == "ledctrl" and "result" in m["system"] else None)
    if reply["result"].lower() != "success":
        sys.exit(f"The printer refused to switch the light: {reply.get('reason') or reply['result']}")


def light_is_on(p):
    return any(l.get("node") == "chamber_light" and l.get("mode") == "on" for l in p.get("lights_report", []))


def light(a):
    set_light(load(), a.mode, a.timeout)
    print(f"Light {a.mode}")


def slot(p):
    now = str(p.get("ams", {}).get("tray_now", "255"))
    if now == "254": return "external spool"
    if not now.isdigit() or int(now) > 15: return None
    n = int(now)
    for unit in p["ams"].get("ams", []):
        for t in unit.get("tray", []):
            if int(unit["id"]) * 4 + int(t["id"]) == n:
                return f"{'ABCD'[n // 4]}{n % 4 + 1} {t.get('tray_type', '')} #{t.get('tray_color', '')[:6]}"
    return f"{'ABCD'[n // 4]}{n % 4 + 1}"


def status(a):
    p = read_status(load(), a.timeout)
    if a.json:
        return print(json.dumps(p, indent=2))
    rows = [("State", p["gcode_state"].lower()), ("Job", p.get("subtask_name")),
            ("Progress", f"{p.get('mc_percent', 0)}%, layer {p.get('layer_num', 0)} of {p.get('total_layer_num', 0)}"),
            ("Time left", f"{p.get('mc_remaining_time', 0)} min"),
            ("Nozzle", f"{p.get('nozzle_temper', 0):.0f} / {p.get('nozzle_target_temper', 0):.0f} °C"),
            ("Bed", f"{p['bed_temper']:.0f} / {p.get('bed_target_temper', 0):.0f} °C"),
            ("Filament", slot(p)),
            ("Light", "on" if light_is_on(p) else "off"),
            ("Error", f"{p['print_error']:08X}" if p.get("print_error") else None),
            ("Alerts", len(p["hms"]) if p.get("hms") else None)]
    for k, v in rows:
        if v not in (None, ""):
            print(f"{k:<10} {v}")


def read_exact(s, n):
    b = bytearray()
    while len(b) < n:
        chunk = s.recv(n - len(b))
        if not chunk:
            sys.exit("The printer closed the camera connection. Check the access code and its LAN live view setting.")
        b += chunk
    return bytes(b)


def camera(a):
    conf = load()
    if "camera_cert" not in conf:
        sys.exit("The camera port didn't answer during setup. Turn on LAN live view on the printer, then run setup again.")
    lit = a.light and not light_is_on(read_status(conf, a.timeout))
    try:
        if lit:
            set_light(conf, "on", a.timeout)
        jpg = picture(conf, a.timeout)
    finally:
        if lit:
            set_light(conf, "off", a.timeout)
    out = Path(a.out or time.strftime("p1s-%Y%m%d-%H%M%S.jpg"))
    out.write_bytes(jpg)
    print(out.resolve())


def picture(conf, timeout):
    login = struct.pack("<IIII32s32s", 0x40, 0x3000, 0, 0, USER.encode(), access_code().encode())
    with socket.create_connection((conf["host"], conf["camera_port"]), timeout) as raw, pinned(conf["camera_cert"]).wrap_socket(raw) as s:
        s.sendall(login)
        start, frames = time.monotonic(), 0
        while frames < 2 or time.monotonic() - start < SETTLE:
            size = struct.unpack("<I", read_exact(s, 16)[:4])[0]
            if not 0 < size < MAX_FRAME:
                sys.exit(f"Unexpected camera reply (size {size}).")
            jpg = read_exact(s, size)
            frames += 1
    if jpg[:2] != b"\xff\xd8" or jpg[-2:] != b"\xff\xd9":
        sys.exit("The camera reply isn't a complete JPEG.")
    return jpg


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(required=True)
    s = sub.add_parser("setup", help="save the printer's address and certificate")
    s.add_argument("host"); s.add_argument("--mqtt-port", type=int, default=8883); s.add_argument("--camera-port", type=int, default=6000)
    s.set_defaults(run=setup)
    s = sub.add_parser("status", help="show progress, temperatures and errors")
    s.add_argument("--json", action="store_true", help="everything the printer reports"); s.add_argument("--timeout", type=float, default=15)
    s.set_defaults(run=status)
    s = sub.add_parser("camera", help="save one picture from the camera")
    s.add_argument("out", nargs="?"); s.add_argument("--timeout", type=float, default=15)
    s.add_argument("--light", action="store_true", help="switch the light on for the picture if it's off")
    s.set_defaults(run=camera)
    s = sub.add_parser("light", help="switch the chamber light")
    s.add_argument("mode", choices=["on", "off"]); s.add_argument("--timeout", type=float, default=15)
    s.set_defaults(run=light)
    a = ap.parse_args()
    try:
        a.run(a)
    except (OSError, ssl.SSLError) as e:
        sys.exit(f"Can't reach the printer: {e}")


if __name__ == "__main__":
    main()
