"""Restart a failed job at a layer, on the part still stuck to the plate.
Usage: python3 resume.py <X.gcode.3mf> <layer> <out.gcode.3mf> [dz] [nozzle] [bed]
Layer is the slicer's `M73 L<n>` number; it prints at Z = n x layer height.
dz (mm) is added to every Z: the measured top minus the sliced top, when the stopped job lost its Z reference.
No homing, no bed leveling, no purge: Flux must still hold the position of the stopped job.
Before sending, dry-run the Z with paper on the part's top (see README)."""
import hashlib
import re
import sys
import zipfile

src, layer, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
dz = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
nozzle = sys.argv[5] if len(sys.argv) > 5 else "230"
bed = sys.argv[6] if len(sys.argv) > 6 else "65"
zin = zipfile.ZipFile(src)
g = zin.read("Metadata/plate_1.gcode").decode().splitlines()
exe = g.index("; EXECUTABLE_BLOCK_START")
at = g.index(f"M73 L{layer}")
# the first Z the layer prints at
z = dz + float(next(re.search(r"Z([\d.]+)", l).group(1) for l in g[at:] if re.match(r"G[0-3] .*Z[\d.]", l)))
shift = lambda l: re.sub(r"Z(-?[\d.]+)", lambda m: f"Z{float(m.group(1)) + dz:.3f}", l) if dz and re.match(r"G[0-3] ", l) else l
fan = next((l for l in reversed(g[exe:at]) if l.startswith("M106 S")), "M106 S0")
start = f"""; EXECUTABLE_BLOCK_START
; resume at layer {layer}, first move Z {z}, dz {dz}
M1002 set_filament_type:PETG
M140 S{bed}
M104 S{nozzle}
G90
M83
G1 Z{z + 8:.2f} F600
G1 X20 Y20 F6000
M190 S{bed}
M109 S{nozzle}
M412 S1
G392 S0
M620.3 W1
G29.1 Z-0.02
G29.2 S1
M975 S1
G1 E15 F150
G1 E-0.8 F1800
G1 X40 Y20 F6000
M400
{fan}
M204 S2000""".splitlines()
body = "\n".join(g[:exe] + start + [shift(l) for l in g[at:]]) + "\n"
zout = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED)
for i in zin.infolist():
    if i.filename == "Metadata/plate_1.gcode": zout.writestr(i, body)
    elif i.filename == "Metadata/plate_1.gcode.md5": zout.writestr(i, hashlib.md5(body.encode()).hexdigest().upper())
    else: zout.writestr(i, zin.read(i))
zout.close()
print(out, "layer", layer, "first Z", z, fan)
