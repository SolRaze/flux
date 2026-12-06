"""3mf -> one OBJ per build item in plate coordinates. usage: explode.py X.gcode.3mf outdir"""
import json
import os
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
PP = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path"
z = zipfile.ZipFile(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
def M(s):
    v = [float(x) for x in s.split()] if s else [1,0,0,0,1,0,0,0,1,0,0,0]
    return v
def mul(a, b):  # apply b then a; 3mf row-vector 3x4
    A = [[a[0],a[1],a[2]],[a[3],a[4],a[5]],[a[6],a[7],a[8]],[a[9],a[10],a[11]]]
    B = [[b[0],b[1],b[2]],[b[3],b[4],b[5]],[b[6],b[7],b[8]],[b[9],b[10],b[11]]]
    R = [[sum(B[i][k]*A[k][j] for k in range(3)) + (A[3][j] if i == 3 else 0) for j in range(3)] for i in range(4)]
    return [x for r in R for x in r]
docs = {}
def doc(p):
    p = p.lstrip("/")
    if p not in docs: docs[p] = ET.fromstring(z.read(p))
    return docs[p]
def objs(p): return {o.get("id"): o for o in doc(p).iter(NS + "object")}
def tris(p, oid, T, acc):
    o = objs(p)[oid]
    m = o.find(NS + "mesh")
    if m is not None:
        vs = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in m.iter(NS + "vertex")]
        base = len(acc[0])
        for x, y, zz in vs:
            acc[0].append((x*T[0]+y*T[3]+zz*T[6]+T[9], x*T[1]+y*T[4]+zz*T[7]+T[10], x*T[2]+y*T[5]+zz*T[8]+T[11]))
        acc[1].extend([(base+int(t.get("v1")), base+int(t.get("v2")), base+int(t.get("v3"))) for t in m.iter(NS + "triangle")])
    for c in o.iter(NS + "component"):
        tris(c.get(PP) or p, c.get("objectid"), mul(T, M(c.get("transform"))), acc)
root = "3D/3dmodel.model"
cfg = ET.fromstring(z.read("Metadata/model_settings.config"))
oname = {o.get("id"): next(m.get("value") for m in o.findall("metadata") if m.get("key") == "name") for o in cfg.findall("object")}
meta = []
for n, it in enumerate(doc(root).find(NS + "build").iter(NS + "item")):
    acc = ([], [])
    tris(root, it.get("objectid"), M(it.get("transform")), acc)
    xs = [v[0] for v in acc[0]]; ys = [v[1] for v in acc[0]]
    meta.append({"name": oname.get(it.get("objectid"), "?"), "bbox": [min(xs), min(ys), max(xs), max(ys)]})
    with open(f"{out}/{n:03d}.obj", "w") as f:
        f.writelines(f"v {x} {y} {zz}\n" for x, y, zz in acc[0])
        f.writelines(f"f {a+1} {b+1} {c+1}\n" for a, b, c in acc[1])
Path(f"{out}/items.json").write_text(json.dumps(meta)); print(n + 1, "items")
