"""One JPEG frame from Flux's camera on port 6000. Usage: python3 grab.py out.jpg
Access code from FLUX_CODE, else line 1 of pass entry Flux, as mqtt.py."""
import os
import socket
import ssl
import struct
import subprocess
import sys
from pathlib import Path

CODE = os.environ.get("FLUX_CODE") or subprocess.run(
    ["pass", "show", "Flux"], capture_output=True, text=True, check=True).stdout.splitlines()[0]

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
s = ctx.wrap_socket(socket.create_connection(("5.0.0.11", 6000), timeout=15))
s.sendall(struct.pack("<IIII", 0x40, 0x3000, 0, 0) + b"bblp".ljust(32, b"\0") + CODE.encode().ljust(32, b"\0"))

def read(n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: sys.exit("camera closed the connection")
        b += c
    return b

size = struct.unpack("<I", read(16)[:4])[0]
img = read(size)
if img[:2] != b"\xff\xd8": sys.exit("not a JPEG frame")
Path(sys.argv[1]).write_bytes(img); print(len(img))
