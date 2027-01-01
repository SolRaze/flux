# klippy-style log for Flux | reads the shim's /server/flux/raw, never MQTT, so the shim keeps the printer's only MQTT session
# job end: pulls the job's .gcode.3mf, cache .bbl and settings over FTPS into <out>/archive/<name>/<sha12>/
# env: FLUX_SHIM (default http://flux-shim:7125) | BAMBU_HOST | BAMBU_ACCESS_CODE | usage: python3 -I fluxlog.py <out>
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import zipfile

OUT = sys.argv[1]
SHIM = os.environ.get("FLUX_SHIM", "http://flux-shim:7125")
HOST, CODE = os.environ["BAMBU_HOST"], os.environ["BAMBU_ACCESS_CODE"]
log = open(os.path.join(OUT, "flux.log"), "a")  # noqa: SIM115 - held open for the process lifetime
def w(s): line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}"; print(line, flush=True); log.write(line + "\n"); log.flush()

# -- SD pull: archive/<name>/<sha12>/ with the 3mf, the cache .bbl, job.json
def ftp(path, out=None):
    cmd = ["curl", "-sK", "-", "--ssl-reqd", "-k", "--max-time", "300", f"ftps://{HOST}:990/{path}"] + (["-o", out] if out else [])
    return subprocess.run(cmd, input=f'user = "bblp:{CODE}"\n', capture_output=True, text=True, check=True).stdout
def pull():
    A = os.path.join(OUT, "archive"); os.makedirs(A, exist_ok=True)
    jobs = sorted((int(l.split()[4]), l.split(None, 8)[8]) for l in ftp("").splitlines() if l.endswith(".gcode.3mf"))
    # name and size: a re-slice under the same name is a new archive entry
    done = {(f, os.path.getsize(os.path.join(d, f))) for d, _, fs in os.walk(A) for f in fs if f.endswith(".gcode.3mf")}
    todo = [j for j in jobs if (j[1], j[0]) not in done]
    w(f"sd jobs={len(jobs)} archived={len(done)} new={len(todo)} (smallest first)")
    for size, f in todo:
        n = f[:-10]; tmp = os.path.join(A, ".part"); ftp(f, tmp)
        with open(tmp, "rb") as fh: h = hashlib.sha256(fh.read()).hexdigest()[:12]
        d = os.path.join(A, n, h); os.makedirs(d, exist_ok=True); os.replace(tmp, os.path.join(d, f))
        try: bbl = ftp(f"cache/1_{n}.gcode.bbl")
        except subprocess.CalledProcessError as e:
            if e.returncode != 78: raise  # 78 = no such file, some jobs have no cache entry
            bbl = ""
        if bbl:
            with open(os.path.join(d, "send.bbl.json"), "w") as fh: fh.write(bbl)
        with zipfile.ZipFile(os.path.join(d, f)) as z:
            c = json.loads(z.read("Metadata/project_settings.config"))
            si = z.read("Metadata/slice_info.config").decode() if "Metadata/slice_info.config" in z.namelist() else ""
        g = lambda k, si=si: (re.search(rf'key="{k}" value="([^"]*)"', si) or [None, None])[1]
        j = {"file": f, "sha12": h, "bytes": size, "printer": c.get("printer_settings_id"), "process": c.get("print_settings_id"),
             "filament": c.get("filament_settings_id"), "accel": c.get("default_acceleration"), "outer_speed": c.get("outer_wall_speed"),
             "machine_max_speed_x": c.get("machine_max_speed_x"), "layer_height": c.get("layer_height"),
             "prediction_s": g("prediction"), "weight_g": g("weight")}
        with open(os.path.join(d, "job.json"), "w") as fh: json.dump(j, fh, indent=1)
        w(f"archived {n}/{h} printer={j['printer']!r} process={j['process']!r} est={j['prediction_s']}s {j['weight_g']}g")

# stg_cur codes, from the Bambu push_status stage table
STG = {-1: "idle", 255: "idle", 0: "printing", 1: "auto bed leveling", 2: "heatbed preheating", 3: "sweeping xy mech mode",
       4: "changing filament", 5: "M400 pause", 6: "filament runout pause", 7: "heating hotend", 8: "calibrating extrusion",
       9: "scanning bed surface", 10: "inspecting first layer", 11: "identifying build plate", 12: "calibrating micro lidar",
       13: "homing toolhead", 14: "cleaning nozzle tip", 15: "checking extruder temperature", 16: "paused by user",
       17: "front cover falling pause", 18: "calibrating micro lidar", 19: "calibrating extrusion flow",
       20: "nozzle temperature malfunction pause", 21: "heatbed temperature malfunction pause", 22: "unloading filament",
       23: "skip step pause", 24: "loading filament", 25: "calibrating motor noise", 26: "AMS lost pause",
       27: "heatbreak fan low speed pause", 28: "chamber temperature error pause", 29: "cooling chamber",
       30: "paused by gcode", 31: "motor noise showoff", 32: "nozzle filament covered pause", 33: "cutter error pause",
       34: "first layer error pause", 35: "nozzle clog pause"}
KEYS = ("gcode_state", "subtask_name", "layer_num", "stg_cur", "print_error", "hms", "mc_print_stage")

def run():
    seen, mods, last_t, lay_t, up = {}, None, 0, None, None
    while True:
        time.sleep(2)
        try: r = json.load(urllib.request.urlopen(f"{SHIM}/server/flux/raw", timeout=10))["result"]
        except (OSError, ValueError, KeyError) as e:
            if up is not False: w(f"shim unreachable {e!r}")
            up = False; continue
        if up is not True: w("shim connected"); up = True
        st = r.get("print") or {}
        if not st: continue
        if r.get("modules") and r["modules"] != mods:
            mods = r["modules"]; w("versions " + " ".join(f"{m.get('name')}={m.get('sw_ver')}" for m in mods))
        for k in KEYS:
            if k not in st or st[k] == seen.get(k, "<unset>"): continue
            old = seen.get(k, "<unset>"); seen[k] = st[k]
            if k == "stg_cur": w(f"stage {STG.get(st[k], st[k])}")
            elif k == "layer_num":
                dt = f" prev took {int(time.time() - lay_t)}s" if lay_t and old != "<unset>" else ""
                lay_t = time.time(); w(f"layer {st[k]}/{st.get('total_layer_num')}{dt}")
            else: w(f"{k} {json.dumps(None if old == '<unset>' else old)} -> {json.dumps(st[k])}")
            if k == "gcode_state" and old in ("RUNNING", "PAUSE") and st[k] in ("FINISH", "FAILED", "IDLE"):
                w(f"job end {st.get('subtask_name')} {st[k]} err={st.get('print_error')}")
                try: pull()
                except (OSError, ValueError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as e: w(f"pull failed {e!r}")
        if time.time() - last_t >= 60:
            last_t = time.time()
            w("stats nozzle={}/{} bed={}/{} pct={} remain={}min layer={}/{} fan={}/{} spd={} wifi={}".format(
                st.get("nozzle_temper"), st.get("nozzle_target_temper"), st.get("bed_temper"), st.get("bed_target_temper"),
                st.get("mc_percent"), st.get("mc_remaining_time"), st.get("layer_num"), st.get("total_layer_num"),
                st.get("cooling_fan_speed"), st.get("heatbreak_fan_speed"), st.get("spd_lvl"), st.get("wifi_signal")))

if __name__ == "__main__": run()
