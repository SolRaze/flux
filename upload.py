"""Uploads files straight to Flux over FTPS, no shim needed. Never starts a print, never opens MQTT.
upload.py [file ...] | no file: list the card's root"""
import ftplib
import os
import ssl
import subprocess
import sys

CODE = os.environ.get("FLUX_CODE") or subprocess.run(
    ["pass", "show", "Flux"], capture_output=True, text=True, check=True).stdout.splitlines()[0]


class FTPS(ftplib.FTP_TLS):
    """Implicit TLS; the data channel reuses the control session."""
    _s = None

    @property
    def sock(self): return self._s

    @sock.setter
    def sock(self, v):
        if v is not None and not isinstance(v, ssl.SSLSocket):
            v = self.context.wrap_socket(v)
        self._s = v

    def ntransfercmd(self, cmd, rest=None):
        c, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        return self.context.wrap_socket(c, session=self.sock.session), size


ctx = ssl.create_default_context()
ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE  # self-signed on the printer
f = FTPS(context=ctx, timeout=60)
f.connect("5.0.0.11", 990)
f.login("bblp", CODE, secure=False)
f.prot_p()
bad = 0
for p in sys.argv[1:]:
    n, want = os.path.basename(p), os.path.getsize(p)
    with open(p, "rb") as h, f.transfercmd("STOR " + n) as d:
        while b := h.read(65536):
            d.sendall(b)
        try: d.unwrap()
        except (OSError, ssl.SSLError): pass
    f.voidresp()
    got = f.size(n)
    bad |= got != want
    print("ok" if got == want else "BAD", n, got, want, flush=True)
if len(sys.argv) == 1:
    f.retrlines("LIST")
sys.exit(bad)
