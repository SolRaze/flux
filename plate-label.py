import collections
import json
import subprocess
import sys
from pathlib import Path

job, img, out = sys.argv[1:4]
need = json.loads(sys.argv[4])  # name -> (maker count or None, note)
objs = json.loads(Path(job).read_text())
names = list(dict.fromkeys(o["name"] for o in objs))
code = {n: chr(65 + i) for i, n in enumerate(names)}
cnt = collections.Counter(o["name"] for o in objs)
px = lambda x: x / 180 * 1400
cmd = ["magick", img, "-rotate", "180", "-font", "/System/Library/Fonts/Supplemental/Arial.ttf", "-pointsize", "26", "-fill", "white", "-undercolor", "black"]
for o in objs:
    x0, y0, x1, y1 = o["bbox"]
    cx, cy = px((x0 + x1) / 2), px(180 - (y0 + y1) / 2)
    t = code[o["name"]] + ("?" if need.get(o["name"], [0, ""])[0] is None else "")
    cmd += ["-draw", f"text {cx-10:.0f},{cy+9:.0f} '{t}'"]
cmd += ["+undercolor"]
cmd += ["-gravity", "south", "-background", "black", "-splice", f"0x{40 + 34 * len(names)}", "-gravity", "southwest", "-pointsize", "24"]
for i, n in enumerate(reversed(names)):
    m, note = need.get(n, [None, ""])
    line = f"{code[n]}  {n.replace('.stl','')}  x{cnt[n]}" + (f"  maker list {m}" if m is not None else "") + (f"  ? {note}" if note else "")
    cmd += ["-annotate", f"+30+{20 + 34 * i}", line.replace("'", "")]
subprocess.run(cmd + ["-colors", "96", "-strip", "PNG8:" + out], check=True)
print(out)
