import json, sys, urllib.request, urllib.parse
BASE = "https://raw.githubusercontent.com/SoftFever/OrcaSlicer/main/resources/profiles/BBL/"
def get(kind, name):
    url = BASE + kind + "/" + urllib.parse.quote(name + ".json")
    raw = urllib.request.urlopen(url, timeout=30).read()
    return json.loads(raw)  # fails on an HTML block page
def flat(kind, name):
    c = get(kind, name); p = c.get("inherits")
    base = flat(kind, p) if p else {}
    base.update(c); return base
kind, name, out = sys.argv[1:4]
c = flat(kind, name)
if len(sys.argv) > 4:  # overlay a local user preset
    c.update({k: v for k, v in json.load(open(sys.argv[4])).items()})
c["inherits"] = ""; c["from"] = "User"; c["type"] = kind
json.dump(c, open(out, "w"), indent=1); print(kind, c.get("name"), len(c))
