"""Parts as solids: pockets cut where parts seat in each other, and the check that no two parts share volume."""
import manifold3d as m3
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

TOUCH = 0.05     # mm3 of shared volume that still counts as touching: float32 noise on faces that meet
SKIN = 0.005     # mm, shared film this thin is the same noise over a wide face


def capped(t):
    """Open boundary loops closed with a fan to their centre."""
    e = t.edges; _, first, n = np.unique(t.edges_sorted, axis=0, return_index=True, return_counts=True)
    b = e[first[n == 1]]
    if not len(b): return t
    k = len(t.vertices)
    _, lab = connected_components(coo_matrix((np.ones(len(b)), (b[:, 0], b[:, 1])), (k, k)), directed=False)
    V, F = [t.vertices], [t.faces]
    for i, g in enumerate(np.unique(lab[b[:, 0]])):
        s = b[lab[b[:, 0]] == g]
        V.append(t.vertices[np.unique(s)].mean(0)[None]); F.append(np.c_[s[:, ::-1], np.full(len(s), k + i)])
    return trimesh.Trimesh(np.vstack(V), np.vstack(F), process=False)


def solid(t):
    """Mesh as one manifold, its shells united, or None when a shell of it is no solid (the toolhead STEP)."""
    out = []
    for c in ([t] if t.is_watertight else t.split(only_watertight=False, repair=False)):
        if len(c.faces) < 4 or abs(c.volume) < 1e-3: continue          # flat leftovers of the download
        for u in (c, capped(c)):
            m = m3.Manifold(m3.Mesh(np.asarray(u.vertices, np.float32), np.asarray(u.faces, np.uint32)))
            if m.status() == m3.Error.NoError: break
        else: return None
        if m.volume() < 0: return None
        out.append(m)
    return m3.Manifold.batch_boolean(out, m3.OpType.Add)


def mesh(m):
    g = m.to_mesh(); return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts))


def near(a, b):
    p, q = a.bounding_box(), b.bounding_box(); return all(p[i] < q[i + 3] and q[i] < p[i + 3] for i in range(3))


def seat(solids, order):
    """Every part loses the volume of the parts before it in order. Returns (cut solids, {(part, cutter): mm3})."""
    out, cuts = {}, {}
    for n in order:
        m = solids[n]
        for k, o in out.items():
            if not near(m, o): continue
            v = (m ^ o).volume()
            if v > TOUCH: cuts[n, k] = v; m = m - o
        # slivers a cut leaves behind are no part
        bits = m.decompose(); big = max(x.volume() for x in bits)
        out[n] = m3.Manifold.batch_boolean([x for x in bits if x.volume() > min(1.0, big / 2)], m3.OpType.Add) if len(bits) > 1 else m
    return out, cuts


def probe(t, s, r=0.05, step=0.3, n=400_000):
    """Spots of an open mesh that sit deeper than r in a solid: octahedra on its surface, counted when wholly inside.
    Patches under about 1 mm2 can slip through the sampling."""
    p = np.vstack([t.vertices, trimesh.sample.sample_surface(t, n, seed=0)[0]])
    b = np.array(s.bounding_box()).reshape(2, 3); p = p[((p > b[0]) & (p < b[1])).all(1)]
    if not len(p): return 0
    p = p[np.unique(np.floor(p / step), axis=0, return_index=True)[1]]
    o = trimesh.convex.convex_hull(np.r_[np.eye(3), -np.eye(3)] * r)
    v = (p[:, None] + o.vertices[None]).reshape(-1, 3); f = (o.faces[None] + 6 * np.arange(len(p))[:, None, None]).reshape(-1, 3)
    hit = m3.Manifold(m3.Mesh64(v, f.astype(np.uint64))) ^ s
    # full thickness on every axis: halves of neighbours on a flush face merge into one bit as big as a whole octahedron
    full = lambda x: min(np.ptp(np.array(x.bounding_box()).reshape(2, 3), axis=0)) > 1.98 * r
    return sum(x.volume() > 0.99 * o.volume and full(x) for x in hit.decompose())


def clashes(meshes):
    """Pairs of meshes that share volume, read off the meshes as written: [(mm3, a, b)], and [(spots, open mesh, b)]."""
    def exact(t):           # float32 folds thin walls into a false overlap, float64 takes only clean closed meshes
        m = m3.Manifold(m3.Mesh64(np.asarray(t.vertices, np.float64), np.asarray(t.faces, np.uint64)))
        return m if m.status() == m3.Error.NoError and m.volume() > 0 else solid(t)
    s = {n: exact(t) for n, t in meshes.items()}; n = [k for k in s if s[k] is not None]
    r = [((s[a] ^ s[b]), a, b) for i, a in enumerate(n) for b in n[i + 1:] if near(s[a], s[b])]
    r = [(m.volume(), a, b) for m, a, b in r if m.volume() > max(TOUCH, SKIN * m.surface_area() / 2)]
    spots = [(probe(meshes[k], s[b]), k, b) for k in s if s[k] is None for b in n]
    return sorted(r, reverse=True), [x for x in spots if x[0]]


def outside(t, box):
    """Open mesh without what lies inside an axis box (2, 3): faces are cut at the box, the cut left open."""
    def half(m, n, o):
        v, f = trimesh.intersections.slice_faces_plane(m.vertices, m.faces, n, o)[:2]
        return trimesh.Trimesh(v, f, process=False)
    keep, rest = [], t
    for ax in range(3):
        for side, v in ((-1, box[0][ax]), (1, box[1][ax])):
            n = np.zeros(3); n[ax] = side; o = np.zeros(3); o[ax] = v
            keep.append(half(rest, n, o)); rest = half(rest, -n, o)
    return trimesh.util.concatenate([k for k in keep if len(k.faces)])
