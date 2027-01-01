# grams left on the roll loaded on Flux, from knave's print log and archived gcode | writes `Left g` and `As of` in ~/Projects/filament.md
# spool.py          subtract every job that ended since `As of`
# spool.py <grams>  set a weighed amount, empty spool already taken off
# spool.py --since "YYYY-MM-DD HH:MM"  list jobs only, writes nothing
# finished job = all extrusion in its gcode | failed job = extrusion up to the end of the layer it reached
# filament pulled or purged by hand is not in any log, weigh now and then
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import zipfile

LOG = "/srv/flux/log"
INV = os.path.expanduser("~/Projects/filament.md")


def grams(lines, layer=None):
    """Net relative extrusion in grams, whole file or up to the end of `layer`."""
    mm, dens, dia = 0.0, None, 1.75
    for l in lines:
        if l.startswith("; filament_density") and dens is None: dens = float(re.search(r"[\d.]+", l)[0])
        elif l.startswith("; filament_diameter"): dia = float(re.search(r"[\d.]+", l)[0])
        elif l.startswith("M82"): raise ValueError("absolute extrusion, not supported")
        elif layer is not None and (m := re.match(r"M73 L(\d+)", l)) and int(m[1]) > layer: break
        elif l[:2] in ("G0", "G1", "G2", "G3") and (m := re.search(r" E(-?[\d.]+)", l.split(";")[0])): mm += float(m[1])
    if dens is None: raise ValueError("no filament_density")
    return mm * math.pi * (dia / 2) ** 2 * dens / 1000


def jobs(lines, since):
    """Jobs that ended after `since`, log gaps over 3 min after it, and whether a job is running."""
    out, gaps, last, state, layer, pct = [], [], None, None, 0, 0
    for l in lines:
        t, s = l[:19], l[20:].rstrip("\n")
        if not re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$", t): continue
        now = time.mktime(time.strptime(t, "%Y-%m-%d %H:%M:%S"))
        if last and now - last[0] > 180 and t[:16] >= since: gaps.append([last[1], t])
        last = (now, t)
        if m := re.match(r'gcode_state (\S+) -> "(\w+)"', s):
            if m[2] in ("RUNNING", "PREPARE") and m[1].strip('"') not in ("RUNNING", "PREPARE", "PAUSE"): layer = pct = 0
            state = m[2]
        elif m := re.match(r"layer (\d+)/", s): layer = int(m[1])
        elif m := re.match(r"stats .*pct=(\d+) .*layer=(\d+)/", s): pct, layer = int(m[1]), int(m[2])
        elif (m := re.match(r"job end (.+) (FINISH|FAILED|IDLE) err=", s)) and t[:16] > since:
            out.append({"end": t, "name": m[1].removesuffix(".gcode.3mf"), "state": m[2], "layer": layer, "pct": pct})
    return out, gaps, state in ("RUNNING", "PREPARE", "PAUSE")


def remote(since):
    with open(f"{LOG}/flux.log", errors="replace") as fh: js, gaps, busy = jobs(fh, since)
    for j in js:
        fs = sorted(glob.glob(f"{LOG}/archive/{glob.escape(j['name'])}/*/*.gcode.3mf"), key=os.path.getmtime)
        j["g"] = None
        if not fs: continue
        with zipfile.ZipFile(fs[-1]) as z:
            read = lambda z=z: z.read(next(n for n in z.namelist() if n.endswith(".gcode"))).decode(errors="replace").splitlines()
            if j["state"] == "FINISH": j["g"] = grams(read())
            # a resume.py job can keep layer 0 all the way, percent is the fallback
            elif j["layer"]: j["g"] = grams(read(), j["layer"])
            else: j["g"] = grams(read()) * j["pct"] / 100
    print(json.dumps({"jobs": js, "gaps": gaps, "busy": busy, "now": time.strftime("%Y-%m-%d %H:%M")}))


def ask(since):
    with open(os.path.abspath(__file__)) as fh: src = fh.read()
    r = subprocess.run(["ssh", "knave", f"python3 -I - --remote '{since}'"], input=src, capture_output=True, text=True, check=False)
    if r.returncode: sys.exit(f"knave: {r.stderr.strip()[-400:]}")
    return json.loads(r.stdout)


def main(a):
    with open(INV) as fh: L = fh.read().split("\n")
    spool = next((l.split("|")[2].strip() for l in L if l.startswith("| Flux |")), None)
    i = next((n for n, l in enumerate(L) if spool and l.startswith(f"| {spool} |")), None)
    if i is None: sys.exit(f"no row for the roll loaded on Flux: {spool}")
    c = L[i].split("|"); left, since = c[4].strip(), c[5].strip()
    look = a[:1] == ["--since"]
    weighed = float(a[0]) if a and not look else None
    if look: since = a[1]
    if weighed is None and not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d", since): sys.exit(f"`As of` needs a date and time, got {since!r}")
    d = ask(since if weighed is None else "9999")
    if weighed is not None:
        if d["busy"]: sys.exit("a job is running, weigh after it ends")
        new, stamp = weighed, d["now"]
    else:
        for j in d["jobs"]:
            print(f"{j['end'][:16]}  {'  ?  ' if j['g'] is None else format(j['g'], '7.1f')} g  {j['name']} {j['state']}" + ("" if j["state"] == "FINISH" else f" layer {j['layer']}"))
        for x, y in d["gaps"]: print(f"log gap {x} to {y}, a job ending in it is not counted")
        used = sum(j["g"] or 0 for j in d["jobs"]); print(f"used {used:.1f} g since {since}")
        if look: return
        if any(j["g"] is None for j in d["jobs"]): sys.exit("a job has no archived file, nothing written")
        if not d["jobs"]: print(f"{spool}: {left} g left"); return
        new, stamp = float(left) - used, d["jobs"][-1]["end"][:16]
    c[4], c[5] = f" {new:.1f} ", f" {stamp} "; L[i] = "|".join(c)
    with open(INV, "w") as fh: fh.write("\n".join(L))
    print(f"{spool}: {new:.1f} g left")


def test():
    log = ['2027-01-01 10:00:00 gcode_state "IDLE" -> "RUNNING"', "2027-01-01 10:01:00 stats pct=40 remain=1min layer=2/3 x", "2027-01-01 10:02:00 job end a FAILED err=1",
           '2027-01-01 10:02:01 gcode_state "RUNNING" -> "FAILED"', '2027-01-01 10:02:02 gcode_state "FAILED" -> "PREPARE"', "2027-01-01 10:09:00 job end b c.gcode.3mf FAILED err=1"]
    js, gaps, busy = jobs(log, "2027-01-01 09:00")
    assert [(j["name"], j["layer"]) for j in js] == [("a", 2), ("b c", 0)] and len(gaps) == 1 and busy
    assert not jobs(log, "2027-01-01 10:09")[0]
    g = ["; filament_density: 1.27", "G1 X1 E5", "M73 L1", "G1 E-1", "G1 X2 E11 ; E99", "M73 L2", "G1 E5"]
    assert round(grams(g) / grams(g, 1), 3) == round(20 / 15, 3)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--remote"]: remote(sys.argv[2])
    elif sys.argv[1:2] == ["--test"]: test(); print("ok")
    else: main(sys.argv[1:])
