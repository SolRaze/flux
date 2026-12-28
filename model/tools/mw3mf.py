"""Bambu 3mf to one mesh per build item, named from Metadata/model_settings.config.

    ~/Projects/Assets/draw/.venv/bin/python -I mw3mf.py <in.3mf> <out dir> [scale]

Inline meshes and component files both handled. Plate pose kept, scale applied about the origin.
As a script: writes <out dir>/<name>.stl and prints name, extents (mm after scale), triangle count.
As a module: items(path, scale) yields (name, trimesh) for assemble.py.
"""
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh

tag = lambda e: e.tag.split("}")[1]


def matrix(s):
    m = np.eye(4)
    if s: m[:3] = np.array([float(x) for x in s.split()]).reshape(4, 3).T
    return m


def items(src, scale=1.0):
    z = zipfile.ZipFile(src)
    docs = {}

    def doc(path):
        if path not in docs: docs[path] = ET.fromstring(z.read(path.lstrip("/")))
        return docs[path]

    def meshes(path, oid, T):
        o = next(o for o in doc(path).iter() if tag(o) == "object" and o.get("id") == oid)
        for m in (c for c in o if tag(c) == "mesh"):
            v = np.array([[float(x.get(k)) for k in "xyz"] for x in m.iter() if tag(x) == "vertex"])
            t = np.array([[int(x.get(k)) for k in ("v1", "v2", "v3")] for x in m.iter() if tag(x) == "triangle"])
            tm = trimesh.Trimesh(v, t, process=False); tm.apply_transform(T); yield tm
        for comp in (c for c in o.iter() if tag(c) == "component"):
            p = next((v for k, v in comp.attrib.items() if k.endswith("path")), path)
            yield from meshes(p, comp.get("objectid"), T @ matrix(comp.get("transform")))

    names = {}
    try:
        for o in ET.fromstring(z.read("Metadata/model_settings.config")).iter("object"):
            n = next((m.get("value") for m in o if m.tag == "metadata" and m.get("key") == "name"), None)
            if n: names[o.get("id")] = n
    except KeyError:
        pass
    S = np.diag([scale, scale, scale, 1.0])
    used = {}
    for it in (i for i in doc("3D/3dmodel.model").iter() if tag(i) == "item"):
        oid = it.get("objectid")
        parts = list(meshes("3D/3dmodel.model", oid, S @ matrix(it.get("transform"))))
        if not parts: continue
        n = re.sub(r"[^A-Za-z0-9]+", "-", names.get(oid, f"object-{oid}")).strip("-").lower()
        used[n] = used.get(n, 0) + 1
        yield (n if used[n] == 1 else f"{n}-{used[n]}"), trimesh.util.concatenate(parts)


if __name__ == "__main__":
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    for n, m in items(sys.argv[1], float(sys.argv[3]) if len(sys.argv) > 3 else 1.0):
        m.export(out / f"{n}.stl")
        print(n, np.round(m.extents, 1).tolist(), len(m.faces))
