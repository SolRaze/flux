#!/usr/bin/env python3
"""gcheck.py <X.gcode.3mf>... | no-purge and slow-motion check, exit 1 on any fault.
Limits: no X below -6, no purge or filament change, XY travel 200 mm/s and 2000 mm/s2 once printing."""
import re, sys, zipfile

V, A = 200, 2000
W = re.compile(r'([A-Z])(-?\d*\.?\d+)')

def check(lines):
    bad, pos = [], dict(X=None, Y=None, Z=0.0)
    rel, f, body, feed, acc, erel = False, 0, False, 0, 0, False
    lo, hi, prime, info, layer1 = [1e9]*3, [-1e9]*3, 0.0, {}, [1e9, 1e9, -1e9, -1e9]
    for n, raw in enumerate(lines, 1):
        if raw.startswith('; FEATURE:') or raw.startswith(';TYPE:'):
            k = raw.split(':', 1)[1].strip(); body |= k != 'Custom'
            if k == 'Custom': body = False
        if m := re.match(r'; (total estimated time|model printing time|filament used \[g\]|total filament used \[g\]|total layer number|max_z_height)\s*[:=]\s*(.*)', raw):
            info.setdefault(m[1], m[2].strip())
        s = raw.split(';')[0].strip()
        if not s: continue
        c = s.split()[0]
        if re.match(r'M620 S\d+A|M98[34]\b|T\d+$', s) and c != 'T1000': bad.append((n, 'filament change or purge', s))
        if c in ('G90', 'G91'): rel = c == 'G91'
        if c == 'M83': erel = True
        if c == 'M82': bad.append((n, 'absolute E', s))
        w = {k: float(v) for k, v in W.findall(s[len(c):])}
        if c == 'M204':   # R is retraction only, no XY motion
            a = max(v for k, v in w.items() if k != 'R'); acc = max(acc, a)
            if a > A: bad.append((n, f'accel over {A}', s))
        if c == 'M201' and max(w.get('X', 0), w.get('Y', 0)) > A: bad.append((n, f'M201 over {A}', s))
        if c not in ('G0', 'G1', 'G2', 'G3'): continue
        f = w.get('F', f); old = dict(pos)
        for k in 'XYZ':
            if k in w: pos[k] = (pos[k] or 0) + w[k] if rel else w[k]
        x, y, z, e = pos['X'], pos['Y'], pos['Z'], w.get('E', 0)
        if x is not None and x < -6: bad.append((n, 'X at the purge arm', s))
        if x is not None and x > 187.5 or y is not None and y > 186 or z > 180: bad.append((n, 'past the axes', s))
        moved = 'X' in w or 'Y' in w
        if body and moved:
            feed = max(feed, f/60)
            if f/60 > V + .1: bad.append((n, f'feed over {V}', s))
        if e > 0 and not body: prime += e
        if e > 0 and (x is None or x < 0): bad.append((n, 'extrusion off the plate', s))
        if e > 0 and body and moved:
            pts = [(x, y)]
            if c in ('G2', 'G3'):   # arc bound: the full circle
                cx, cy = old['X'] + w.get('I', 0), old['Y'] + w.get('J', 0)
                r = ((x-cx)**2 + (y-cy)**2) ** .5
                if r < 5: pts += [(cx-r, cy-r), (cx+r, cy+r)]
            for a, b in pts:
                for i, q in enumerate((a, b, z)): lo[i] = min(lo[i], q); hi[i] = max(hi[i], q)
    if not erel or hi[0] < 0: bad.append((0, 'no print moves parsed', ''))
    if min(lo) < 0 or max(hi) > 180: bad.append((0, 'print outside 180x180x180', ''))
    r = lambda t: [round(v, 1) for v in t]
    return bad, dict(min=r(lo), max=r(hi), feed=round(feed), accel=round(acc), prime_mm=round(prime, 1), **info)

if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        g = zipfile.ZipFile(p).read('Metadata/plate_1.gcode').decode().splitlines()
        bad, r = check(g); print(p, 'FAULT' if bad else 'ok', r)
        for b in bad[:12]: print('  ', *b)
        if len(bad) > 12: print('  ', len(bad), 'faults')
        rc |= bool(bad)
    sys.exit(rc)
