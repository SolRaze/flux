# Minimal MQTT 3.1.1 over TLS to Flux: subscribe to reports, ask for a full status push.
import json
import os
import socket
import ssl
import struct
import subprocess
import time

# FLUX_CODE and FLUX_SN, else pass entry Flux: line 1 access code, field `sn:` serial
P = [] if os.environ.get("FLUX_CODE") and os.environ.get("FLUX_SN") else subprocess.run(
    ["pass", "show", "Flux"], capture_output=True, text=True, check=True).stdout.splitlines()
CODE = os.environ.get("FLUX_CODE") or P[0]
SN = os.environ.get("FLUX_SN") or next(l[3:].strip() for l in P if l.startswith("sn:"))
HOST = "5.0.0.11"
def enc(s): b = s.encode(); return struct.pack("!H", len(b)) + b
def pkt(t, body):
    n, rl = len(body), b""
    while True:
        d, n = n % 128, n // 128
        rl += bytes([d | (0x80 if n else 0)])
        if not n: break
    return bytes([t]) + rl + body
def read(s):
    h = s.recv(1)
    if not h: raise EOFError
    n, sh = 0, 0
    while True:
        b = s.recv(1)[0]; n |= (b & 127) << sh; sh += 7
        if not b & 128: break
    data = b""
    while len(data) < n: data += s.recv(n - len(data))
    return h[0], data
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
s = ctx.wrap_socket(socket.create_connection((HOST, 8883), 10))
s.send(pkt(0x10, enc("MQTT") + b"\x04\xc2" + struct.pack("!H", 60) + enc("sol-check") + enc("bblp") + enc(CODE)))
t, d = read(s); print("connack", d.hex()); assert d[1] == 0
s.send(pkt(0x82, struct.pack("!H", 1) + enc(f"device/{SN}/report") + b"\x00"))
GCODE, RAW = os.environ.get("FLUX_GCODE"), os.environ.get("FLUX_RAW")
req = json.loads(RAW) if RAW else {"print": {"command": "gcode_line", "param": GCODE + "\n", "sequence_id": "2"}} if GCODE else {"pushing": {"sequence_id": "1", "command": "pushall"}}
s.send(pkt(0x30, enc(f"device/{SN}/request") + json.dumps(req).encode()))
s.settimeout(10); end = time.time() + 12
while time.time() < end:
    try: t, d = read(s)
    except (TimeoutError, EOFError): break
    if t >> 4 != 3: continue
    tl = struct.unpack("!H", d[:2])[0]; msg = json.loads(d[2 + tl:])
    p = msg.get("print", {})
    if GCODE and p.get("command") == "gcode_line": print(p); break
    if RAW and p.get("command") != "push_status": print(msg); break
    if p.get("command") == "push_status" and "nozzle_temper" in p:
        if os.environ.get("FLUX_DUMP"): print(json.dumps(p)); break
        keys = ["gcode_state", "mc_print_stage", "nozzle_temper", "bed_temper", "nozzle_diameter", "nozzle_type", "wifi_signal", "sdcard", "print_type", "lan_task_id", "fail_reason", "print_error"]
        print({k: p.get(k) for k in keys}); print("hms", p.get("hms")); print("upgrade", {k: v for k, v in p.get("upgrade_state", {}).items() if k in ("status", "new_version_state", "ota_new_version_number", "cur_state_code")}); break
