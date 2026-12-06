"""step2parts.py <step> <out dir> [label substring ...]: every leaf solid (or the named ones) to <label>.stl, 0.05 mm tolerance."""
import sys
from pathlib import Path

from build123d import export_stl, import_step

step, out, *want = sys.argv[1:]
Path(out).mkdir(parents=True, exist_ok=True)
c = import_step(step)
leaves = []
def walk(s):
    kids = list(s.children) if hasattr(s, "children") else []
    if kids:
        for k in kids: walk(k)
    else: leaves.append(s)
walk(c)
for i, s in enumerate(leaves):
    n = (s.label or f"part{i}").replace(" ", "_")
    if want and not any(w in n for w in want): continue
    export_stl(s, f"{out}/{n}.stl", tolerance=0.05, angular_tolerance=0.2)
    print(n)
