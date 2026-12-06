"""Copy objects of a Bambu/Orca 3mf to new plate positions.
usage: addcopy.py in.3mf out.3mf <objectid>:<x>,<y> ..."""
import re
import sys
import uuid
import zipfile

src, dst, adds = sys.argv[1], sys.argv[2], sys.argv[3:]
z = zipfile.ZipFile(src)
model = z.read("3D/3dmodel.model").decode()
cfg = z.read("Metadata/model_settings.config").decode()
nid = max(int(i) for i in re.findall(r'<object id="(\d+)"', model)) + 1
for a in adds:
    oid, xy = a.split(":"); x, y = xy.split(",")
    obj = re.search(rf'  <object id="{oid}".*?</object>\n', model, re.DOTALL).group(0)
    model = model.replace(" </resources>", re.sub(r'p:UUID="[^"]+"', lambda m: f'p:UUID="{uuid.uuid4()}"', obj.replace(f'<object id="{oid}"', f'<object id="{nid}"', 1), count=1) + " </resources>", 1)
    item = re.search(rf'  <item objectid="{oid}" [^>]*/>\n', model).group(0)
    t = re.search(r'transform="([^"]+)"', item).group(1).split()
    t[9], t[10] = x, y
    new = re.sub(r'p:UUID="[^"]+"', f'p:UUID="{uuid.uuid4()}"', item.replace(f'objectid="{oid}"', f'objectid="{nid}"'))
    new = re.sub(r'transform="[^"]+"', f'transform="{" ".join(t)}"', new)
    model = model.replace(" </build>", new + " </build>", 1)
    blk = re.search(rf'  <object id="{oid}">.*?</object>\n', cfg, re.DOTALL).group(0)
    cfg = cfg.replace(blk, blk + blk.replace(f'<object id="{oid}">', f'<object id="{nid}">', 1), 1)
    cfg = cfg.replace("  </plate>", f'    <model_instance>\n      <metadata key="object_id" value="{nid}"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{9000 + nid}"/>\n    </model_instance>\n  </plate>', 1)
    nid += 1
out = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
for i in z.infolist():
    if i.filename == "3D/3dmodel.model": out.writestr(i, model)
    elif i.filename == "Metadata/model_settings.config": out.writestr(i, cfg)
    elif not i.filename.startswith("Metadata/plate_1.gcode"): out.writestr(i, z.read(i))
out.close(); print(dst, nid - 1)
