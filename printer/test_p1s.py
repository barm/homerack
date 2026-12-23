"""Run p1s.py against a fake printer on localhost: uv run --python 3.12 test_p1s.py"""
import json, os, socket, ssl, struct, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE, CODE, SERIAL = Path(__file__).parent, "testcode", "01P00TEST"
JPG = b"\xff\xd8" + bytes(50_000) + b"\xff\xd9"
OLD = b"\xff\xd8old" + bytes(9_000) + b"\xff\xd9"
REPORT = {"print": {"gcode_state": "RUNNING", "subtask_name": "coupler-test", "mc_percent": 12, "layer_num": 9, "total_layer_num": 156,
    "mc_remaining_time": 30, "nozzle_temper": 254.8, "nozzle_target_temper": 255, "bed_temper": 70, "bed_target_temper": 70,
    "ams": {"tray_now": "3", "ams": [{"id": "0", "tray": [{"id": "3", "tray_type": "PETG", "tray_color": "DDF478FF"}]}]}}}
seen, led = [], []


def cert(d, name):
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", d / f"{name}.key", "-out", d / f"{name}.crt",
                    "-days", "2", "-subj", f"/CN={SERIAL}"], check=True, capture_output=True)
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(d / f"{name}.crt", d / f"{name}.key"); return c


def serve(handler, state):
    s = socket.create_server(("127.0.0.1", 0))
    def loop():
        while True:
            c, _ = s.accept()
            try:
                with state["ctx"].wrap_socket(c, server_side=True) as t: handler(t)
            except (OSError, EOFError): pass
    threading.Thread(target=loop, daemon=True).start()
    return s.getsockname()[1]


def exact(s, n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: raise EOFError
        b += c
    return b


def packet(s):
    h, n, shift = exact(s, 1)[0], 0, 0
    while True:
        b = exact(s, 1)[0]; n |= (b & 127) << shift; shift += 7
        if b < 128: return h >> 4, exact(s, n)


def send(s, kind, body):
    n, ln = len(body), b""
    while True:
        n, b = n >> 7, n & 127
        ln += bytes([b | (128 if n else 0)])
        if not n: break
    s.sendall(bytes([kind]) + ln + body)


def mqtt(s):
    while True:
        kind, body = packet(s)
        if kind == 1:
            ok = body.endswith(CODE.encode()); send(s, 0x20, bytes([0, 0 if ok else 5]))
        elif kind == 8: send(s, 0x90, body[:2] + b"\0")
        elif kind == 3:
            n = struct.unpack(">H", body[:2])[0]; seen.append((body[2:2 + n].decode(), json.loads(body[2 + n:])))
            t = f"device/{SERIAL}/report".encode()
            req = seen[-1][1]
            if "system" in req:
                led.append(req["system"]["led_mode"]); reply = {"system": req["system"] | {"result": "success"}}
                send(s, 0x30, struct.pack(">H", len(t)) + t + json.dumps(reply).encode()); continue
            for m in ({"print": {"wifi_signal": "-50dBm"}}, REPORT): send(s, 0x30, struct.pack(">H", len(t)) + t + json.dumps(m).encode())
        elif kind == 14: return


def camera(s):
    b = exact(s, 80)
    if b[16:48].rstrip(b"\0") == b"bblp" and b[48:].rstrip(b"\0") == CODE.encode():
        start = time.monotonic()
        while True:  # an old frame first and for a while, then current ones, as the P1S does
            f = OLD if time.monotonic() - start < 2 else JPG
            s.sendall(struct.pack("<IIII", len(f), 0, 1, 0) + f); time.sleep(0.5)


with tempfile.TemporaryDirectory() as d:
    d = Path(d); state = {"ctx": cert(d, "a")}; other = cert(d, "b")
    # a stand-in for macOS's `security`, so the real keychain is never touched
    fake = d / "security"; fake.write_text('#!/bin/sh\necho "$TEST_CODE"\n'); fake.chmod(0o755)
    mp, cp = serve(mqtt, state), serve(camera, state)

    def p1s(*args, code=CODE):
        r = subprocess.run(["uv", "run", "-q", "--script", str(HERE / "p1s.py"), *args], capture_output=True, text=True, timeout=60, cwd=d,
                           env=os.environ | {"P1S_CONFIG": str(d / "config.json"), "TEST_CODE": code, "PATH": f"{d}:{os.environ['PATH']}"})
        return r.returncode, r.stdout, r.stderr

    def check(name, ok, detail=""):
        print("ok  " if ok else "FAIL", name, "" if ok else detail)
        if not ok: sys.exit(1)

    r = p1s("setup", "127.0.0.1", "--mqtt-port", str(mp), "--camera-port", str(cp)); check("setup", r[0] == 0 and SERIAL in r[1], r)
    r = p1s("status"); check("status", r[0] == 0 and "layer 9 of 156" in r[1] and "A4 PETG #DDF478" in r[1] and "255 / 255" in r[1], r); print(r[1])
    check("only asks for status", seen == [(f"device/{SERIAL}/request", {"pushing": {"sequence_id": "0", "command": "pushall"}})], seen)
    r = p1s("status", "--json"); check("json", json.loads(r[1])["wifi_signal"] == "-50dBm", r)
    r = p1s("camera", "x.jpg"); check("camera skips old frames", r[0] == 0 and (d / "x.jpg").read_bytes() == JPG, r)
    r = p1s("light", "on"); check("light", r[0] == 0 and led == ["on"], r); led.clear()
    r = p1s("camera", "l.jpg", "--light"); check("camera with light", r[0] == 0 and (d / "l.jpg").read_bytes() == JPG and led == ["on", "off"], (r, led))
    r = p1s("status", code="wrong"); check("wrong code, status", r[0] and "refused" in r[2], r)
    r = p1s("camera", "y.jpg", code="wrong"); check("wrong code, camera", r[0] and "closed" in r[2] and not (d / "y.jpg").exists(), r)
    state["ctx"] = other; n = len(seen)
    r = p1s("status"); check("another device's certificate, status", r[0] and "certificate" in r[2].lower() and len(seen) == n, r)
    r = p1s("camera", "z.jpg"); check("another device's certificate, camera", r[0] and "certificate" in r[2].lower(), r)
