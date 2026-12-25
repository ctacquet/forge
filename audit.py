"""What is wrong with a model, in words: reads the .obj the game imports (and its _col.obj), without Blender or the editor.

An error is something a player sees or walks through; a warning is worth a look. Numbers in metres.
"""
import re
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree


class Mesh:
    """An OBJ of s&box: ModelDoc reads (a, b, c) and turns it into (c, a, b)."""

    def __init__(self, path):
        v, vt, at, uv, mats, mat = [], [], [], [], [], ""
        self.materials = []
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            w = line.split()
            if not w:
                continue
            if w[0] == "v":
                v.append((float(w[3]), float(w[1]), float(w[2])))
            elif w[0] == "vt":
                vt.append((float(w[1]), float(w[2])))
            elif w[0] == "usemtl":
                mat = w[1]
                if mat not in self.materials:
                    self.materials.append(mat)
            elif w[0] == "f":
                c = [(x.split("/") + ["", ""])[:2] for x in w[1:]]
                for i in range(1, len(c) - 1):
                    tri = (c[0], c[i], c[i + 1])
                    at.append([int(a) - 1 if int(a) > 0 else len(v) + int(a) for a, _ in tri])
                    uv.append([int(b) - 1 if b else -1 for _, b in tri])
                    mats.append(self.materials.index(mat) if mat in self.materials else -1)
        self.v = np.array(v, float).reshape(-1, 3)
        self.t = np.array(at, int).reshape(-1, 3)
        self.mat = np.array(mats, int)
        self.vt = np.array(vt, float).reshape(-1, 2)
        self.uv = np.array(uv, int).reshape(-1, 3)
        p = self.p = self.v[self.t]
        c = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        double = np.linalg.norm(c, axis=1)
        self.area = double / 2
        self.n = c / np.maximum(double, 1e-15)[:, None]
        # one number per place: corners split by their normal or texture are the same point again
        _, self.weld = np.unique((self.v / 1e-4).round().astype(np.int64), axis=0, return_inverse=True)
        self.weld = self.weld.ravel()
        w = self.weld[self.t] if len(self.t) else self.t
        size = self.weld.max() + 1 if len(self.v) else 0
        pairs = np.concatenate([w[:, [0, 1]], w[:, [1, 2]]]) if len(w) else np.zeros((0, 2), int)
        n, label = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (size, size)), directed=False) if size else (0, np.zeros(0, int))
        used, self.piece = np.unique(label[w[:, 0]], return_inverse=True) if len(w) else ([], np.zeros(0, int))
        self.pieces = len(used)

    def samples(self, step, most=120000):
        """Points spread over the surface, about one per step x step, corners included, and the triangle of each."""
        n = np.maximum(1, np.ceil(self.area / step ** 2)).astype(int)
        if n.sum() > most:
            n = np.maximum(1, (n * most / n.sum()).astype(int))
        tri = np.repeat(np.arange(len(self.t)), n)
        r = np.random.default_rng(1).random((len(tri), 2))
        r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]
        p = self.p[tri]
        pts = p[:, 0] + r[:, :1] * (p[:, 1] - p[:, 0]) + r[:, 1:] * (p[:, 2] - p[:, 0])
        return np.concatenate([pts, self.p.reshape(-1, 3)]), np.concatenate([tri, np.repeat(np.arange(len(self.t)), 3)])


def distance(points, mesh, near=48):
    """Distance of points to the surface of a mesh: exact to the triangles whose middles or corners are nearest."""
    if not len(mesh.t):
        return np.full(len(points), np.inf)
    around, tri = mesh.samples(max(.02, float(np.sqrt(mesh.area.sum() / 20000))), 40000)
    _, i = cKDTree(around).query(points, k=min(near, len(around)))
    i = tri[i.reshape(len(points), -1)]
    best = np.full(len(points), np.inf)
    for k in range(i.shape[1]):
        best = np.minimum(best, to_triangle(points, mesh.p[i[:, k]]))
    return best


def to_triangle(q, p):
    a, b, c = p[:, 0], p[:, 1], p[:, 2]

    def segment(x, y):
        d = y - x
        t = np.clip(((q - x) * d).sum(1) / np.maximum((d * d).sum(1), 1e-18), 0, 1)
        return np.linalg.norm(q - x - d * t[:, None], axis=1)
    out = np.minimum(np.minimum(segment(a, b), segment(b, c)), segment(c, a))
    n = np.cross(b - a, c - a)
    length = np.maximum(np.linalg.norm(n, axis=1), 1e-15)
    n = n / length[:, None]
    h = ((q - a) * n).sum(1)
    on = q - n * h[:, None]
    inside = np.ones(len(q), bool)
    for x, y in ((a, b), (b, c), (c, a)):
        inside &= (np.cross(y - x, on - x) * n).sum(1) >= 0
    return np.where(inside, np.minimum(out, np.abs(h)), out)


def touches(a, b, gap):
    """Do two sets of triangles come within gap of each other, or cross?"""
    return nearest(a, b, gap, gap) < gap


def nearest(a, b, reach, enough=0.0):
    """Exact distance between two sets of triangles: 0 when they cross, inf past `reach`. Stops looking once it is under `enough`."""
    gap, best = reach, np.inf
    alo, ahi, blo, bhi = a.min(1) - gap, a.max(1) + gap, b.min(1), b.max(1)
    for start in range(0, len(a), 500):
        cut = slice(start, start + 500)
        i, j = np.nonzero(np.all(alo[cut, None] < bhi, 2) & np.all(ahi[cut, None] > blo, 2))
        for k in range(0, len(i), 100000):
            p, q = a[cut][i[k:k + 100000]], b[j[k:k + 100000]]
            for x, y in ((p, q), (q, p)):
                for c in range(3):
                    if crosses(x[:, c], x[:, (c + 1) % 3], y).any():
                        return 0.0
                    best = min(best, to_triangle(x[:, c], y).min())
            for c in range(3):
                for d in range(3):
                    best = min(best, between(p[:, c], p[:, (c + 1) % 3], q[:, d], q[:, (d + 1) % 3]).min())
            if best < enough:
                return float(best)
    return float(best) if best < reach else np.inf


def crosses(a, b, t):
    """Does each segment a-b go through its triangle?"""
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ha, hb = ((a - t[:, 0]) * n).sum(1), ((b - t[:, 0]) * n).sum(1)
    through = ha * hb < 0
    at = a + (b - a) * (ha / np.where(through, ha - hb, 1))[:, None]
    for i in range(3):
        through &= (np.cross(t[:, (i + 1) % 3] - t[:, i], at - t[:, i]) * n).sum(1) >= 0
    return through


def between(a, b, c, d):
    """Distance where two segments pass each other; their ends are to_triangle's business."""
    u, v, w = b - a, d - c, a - c
    uu, uv, vv, uw, vw = ((x * y).sum(1) for x, y in ((u, u), (u, v), (v, v), (u, w), (v, w)))
    det = uu * vv - uv * uv
    ok = det > 1e-12 * uu * vv
    det = np.where(ok, det, 1)
    s, t = (uv * vw - vv * uw) / det, (uu * vw - uv * uw) / det
    ok &= (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
    return np.where(ok, np.linalg.norm(w + u * s[:, None] - v * t[:, None], axis=1), np.inf)


def flicker(m, gap=.0006, least=4e-4):
    """Area drawn twice in the same plane, facing the same way: the two fight for the pixel and flicker. (area, a place)"""
    under = (m.n[:, 2] < -.99) & (m.p[:, :, 2].max(1) < m.v[:, 2].min() + .005)      # soles on the ground: never seen
    big = np.flatnonzero((m.area > 1e-6) & ~under)
    key = np.c_[(m.n[big] * 50).round(), ((m.n[big] * m.p[big, 0]).sum(1) / .004).round()].astype(int)
    total, place, worst = 0.0, None, 0.0
    order = np.lexsort(key.T)
    cut = np.flatnonzero(np.any(np.diff(key[order], axis=0), axis=1)) + 1
    for g in np.split(big[order], cut):
        if len(g) < 2 or len(set(m.piece[g])) < 2:
            continue
        n = m.n[g[0]]
        u = np.cross(n, (0, 0, 1) if abs(n[2]) < .9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        flat = np.stack([m.p[g] @ u, m.p[g] @ w], -1)
        depth = (m.p[g] @ n).mean(1)
        lo, hi = flat.min(1), flat.max(1)
        for i in range(len(g) - 1):
            j = np.arange(i + 1, len(g))
            j = j[(m.piece[g[j]] != m.piece[g[i]]) & (np.abs(depth[j] - depth[i]) < gap) & np.all(lo[j] < hi[i] - 1e-4, 1) & np.all(hi[j] > lo[i] + 1e-4, 1)]
            for k in j:
                a = overlap(flat[i], flat[k])
                if a > 1e-6 and buried(m, (np.clip(m.p[g[i]].mean(0), m.p[g[k]].min(0), m.p[g[k]].max(0)) + n * .003)):
                    continue
                total += a
                if a > worst:
                    worst, place = a, m.p[g[i]].mean(0)
    return (total, place) if total > least else (0.0, None)


def buried(m, point):
    """Is a point inside one of the solids? (how much of the view around it their faces fill)"""
    a, b, c = (m.p[:, i] - point for i in range(3))
    x, y, z = (np.linalg.norm(q, axis=1) for q in (a, b, c))
    top = (a * np.cross(b, c)).sum(1)
    turn = np.arctan2(top, x * y * z + (a * b).sum(1) * z + (b * c).sum(1) * x + (c * a).sum(1) * y) / (2 * np.pi)
    return np.bincount(m.piece, turn, m.pieces).max() > .5


def overlap(a, b):
    """Area two triangles share in a plane."""
    def area(p):
        x, y = np.array(p).T
        return .5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    a, b = (p if area(p) > 0 else p[::-1] for p in (a, b))
    shape = [tuple(p) for p in a]
    for i in range(3):
        (x0, y0), (x1, y1) = b[i], b[(i + 1) % 3]
        side = [(x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) for x, y in shape]
        cut = []
        for k, p in enumerate(shape):
            q, s, r = shape[(k + 1) % len(shape)], side[k], side[(k + 1) % len(shape)]
            if s >= 0:
                cut.append(p)
            if s * r < 0:
                t = s / (s - r)
                cut.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        shape = cut
        if len(shape) < 3:
            return 0.0
    return abs(area(shape))


def spot(p):
    return "(" + ", ".join(f"{x:.2f}" for x in p) + ")"


def audit(obj, collision=None, tris=None, size=None, floats=True):
    """(numbers, errors, warnings) of a model. tris: its budget; size: what it should measure; floats: False for a model that hangs."""
    m = Mesh(obj)
    errors, warnings = [], []
    if not len(m.t):
        return dict(tris=0), ["no triangle"], []
    lo, hi = m.v[m.t.ravel()].min(0), m.v[m.t.ravel()].max(0)
    info = dict(tris=len(m.t), pieces=m.pieces, size=[round(float(x), 3) for x in hi - lo], materials=len(m.materials))
    if tris and len(m.t) > tris:
        warnings.append(f"{len(m.t)} triangles, over its budget of {tris}")
    if size:
        off = [abs(a - b) for a, b in zip(hi - lo, size)]
        if max(off) > max(.01, .02 * max(size)):
            errors.append(f"measures {spot(hi - lo)}, meant {spot(size)}")
    thin = m.area < 1e-10
    if thin.sum() > .02 * len(m.t):
        warnings.append(f"{thin.sum()} triangles with no area")

    # leaks and pieces turned inside out
    w = m.weld[m.t]
    e = np.sort(np.concatenate([w[:, [0, 1]], w[:, [1, 2]], w[:, [2, 0]]]), 1)
    who = np.tile(m.piece, 3)
    real = e[:, 0] != e[:, 1]
    _, first, count = np.unique(e[real], axis=0, return_index=True, return_counts=True)
    open_pieces = set(who[real][first[count % 2 == 1]])
    info["closed"] = m.pieces - len(open_pieces)
    vol = np.bincount(m.piece, (m.p[:, 0] * np.cross(m.p[:, 1], m.p[:, 2])).sum(1) / 6, m.pieces)
    area = np.bincount(m.piece, m.area, m.pieces)
    inside_out = [k for k in range(m.pieces) if k not in open_pieces and vol[k] < -1e-3 * area[k] ** 1.5]      # a flat straw has no inside
    if inside_out:
        p = m.p[m.piece == inside_out[0]].reshape(-1, 3).mean(0)
        errors.append(f"{len(inside_out)} piece(s) turned inside out: the game shows their back, near {spot(p)}")

    # pieces that touch nothing
    if floats and 1 < m.pieces <= 4000:
        step = max(.01, float(np.sqrt(m.area.sum() / 60000)))
        pts, tri = m.samples(step)
        piece = m.piece[tri]
        near = max(.012, step * 1.6)
        pairs = cKDTree(pts).query_pairs(near, output_type="ndarray")
        link = piece[pairs]
        link = link[link[:, 0] != link[:, 1]]
        n, group = connected_components(coo_matrix((np.ones(len(link)), link.T), (m.pieces, m.pieces)), directed=False)
        low = np.full(n, np.inf)
        np.minimum.at(low, group[piece], pts[:, 2])
        areas = np.bincount(group[m.piece], m.area, n)
        held = low < max(lo[2], min(0, hi[2])) + .03      # on the ground: 0, or its lowest point when it starts higher
        held[areas.argmax()] = True
        loose = []
        for g in np.flatnonzero(~held):      # the points above are only spread about: measure before accusing
            mine = group[m.piece] == g
            if not touches(m.p[mine], m.p[~mine], .012):
                loose.append(m.p[mine].reshape(-1, 3))
        for p in sorted(loose, key=lambda p: -np.ptp(p, 0).max())[:4]:
            errors.append(f"a piece touches nothing near {spot((p.min(0) + p.max(0)) / 2)} ({spot(np.ptp(p, 0))} m)")
        if len(loose) > 4:
            errors.append(f"and {len(loose) - 4} other loose pieces")
        info["floating"] = len(loose)

    area, place = flicker(m)
    info["flicker_cm2"] = round(area * 1e4)
    if area > .0025:
        errors.append(f"{area * 1e4:.0f} cm2 drawn twice in the same plane: it flickers, worst near {spot(place)}")

    # textures
    if (m.uv < 0).any():
        errors.append(f"{int((m.uv < 0).any(1).sum())} triangles without texture coordinates")
    else:
        q = m.vt[m.uv]
        a, b = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
        flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
        seen = m.area > 1e-5
        info["uv_area"] = round(float(flat.sum()), 3)
        smeared = seen & (flat < 1e-10)
        share = m.area[smeared].sum() / m.area.sum()
        if share > .005:
            warnings.append(f"{share:.0%} of the surface shows one single line of its texture (smeared)")

    # what stops a player against what is drawn
    if collision and Path(collision).exists():
        c = Mesh(collision)
        info["collision"] = len(c.t)
        if len(c.t):
            clo, chi = c.v.min(0), c.v.max(0)
            past = max(float((clo * [1, 1, 1] < lo - .15).any() and (lo - clo).max()), float((chi - hi).max()))
            if past > .15:
                pts, _ = c.samples(.08, 20000)
                far = distance(pts, m)
                if far.max() > .25:
                    warnings.append(f"an invisible wall: the collision stands {far.max():.2f} m from anything drawn, near {spot(pts[far.argmax()])}")
    return info, errors, warnings


HELD = .001          # further apart than this, two pieces do not hold together
NEAR = .012          # closer than this, they were meant to


def planned(parts, made, triangles, colours=True):
    """(errors, warnings): what was built against the list written before modelling.
    parts: rows (name, how many, size of one or None, middle of them all or None, colour or None, look or None); made: (name, on, look, colour) of each piece."""
    if not parts:
        return [], []
    errors, warnings = [], []
    for name, count, size, place, colour, look in parts:
        mine = [i for i, m in enumerate(made) if m[0] == name]
        if not mine:
            errors.append(f"PARTS: no {name}, it was forgotten")
            continue
        if len(mine) != count:
            warnings.append(f"PARTS: {len(mine)} {name}, {count} planned")
        lo, hi = (np.array([getattr(triangles[i].reshape(-1, 3), end)(0) for i in mine]) for end in ("min", "max"))
        for what, want, got in (("size", size, np.median(hi - lo, 0)), ("middle", place, (lo.min(0) + hi.max(0)) / 2)):
            slack = .01 + (.1 * np.array(size) if size else 0)
            if want and (np.abs(got - want) > slack).any():
                warnings.append(f"PARTS: {name}, {what} {', '.join(f'{v:.3f}' for v in got)}, planned {', '.join(f'{v:.3f}' for v in want)}")
        looks, tones = {made[i][2] for i in mine}, {made[i][3] for i in mine}
        if look and looks != {look}:
            warnings.append(f"PARTS: {name} is in {', '.join(sorted(looks))}, {look} planned")
        if colours and colour and tones != {colour}:
            warnings.append(f"PARTS: {name} has colour {', '.join(sorted(map(str, tones)))}, {colour} planned")
    for name in sorted({m[0] for m in made} - {p[0] for p in parts}):
        warnings.append(f"PARTS: {name} was built but is not in the list")
    return errors, warnings


def markings(found):
    """(errors, warnings) of the markings, from build.py: (name, share on the model, share hidden, pixels high)."""
    errors, warnings = [], []
    for name, on, hidden, high in found:
        if on < .9:
            (errors if on < .5 else warnings).append(f"marking '{name}': only {on:.0%} of it falls on the model; move it, turn it, or give more depth")
        if hidden > .1:
            warnings.append(f"marking '{name}': {hidden:.0%} of it is hidden behind another piece")
        if high < 14:
            warnings.append(f"marking '{name}': {high:.0f} pixels high in the texture, it will be blurred; make it taller or raise DENSITY")
    return errors, warnings


def attachments(solids):
    """(errors, warnings) of how the pieces of a recipe hold. solids: [(name, what it is on: names, or "ground", or nothing, its triangles)]."""
    errors, warnings, n = [], [], len(solids)
    lo = np.array([t.min((0, 1)) for *_, t in solids])
    hi = np.array([t.max((0, 1)) for *_, t in solids])
    solids = [(name, tuple(on or ()), t) for name, on, t in solids]
    known = {}

    def apart(i, j, reach=NEAR):
        i, j = sorted((i, j))
        if (i, j, reach) not in known:
            far = np.maximum(lo[i] - hi[j], lo[j] - hi[i]).max() >= reach
            d = np.inf if far else nearest(solids[i][2], solids[j][2], reach)
            if d > 0 and not far and (inside(solids[i][2], solids[j][2]) or inside(solids[j][2], solids[i][2])):
                d = 0.0
            known[i, j, reach] = d
        return known[i, j, reach]

    def groups(members):
        """Members that hold to one another."""
        left, out = list(members), []
        while left:
            group, edge = [], [left.pop()]
            while edge:
                i = edge.pop()
                group.append(i)
                near = [j for j in left if apart(i, j) <= HELD]
                left = [j for j in left if j not in near]
                edge += near
            out.append(group)
        return out

    names = {name for name, _, _ in solids}
    accused = set()
    for name, on in dict.fromkeys((s[0], s[1]) for s in solids if s[1]):
        mine = [i for i in range(n) if solids[i][0] == name and solids[i][1] == on]
        for target in on:
            if target != "ground" and target not in names:
                errors.append(f"{name} is on {target}, and no part has that name: {', '.join(sorted(names))}")
                continue
            for group in groups(mine):
                if target == "ground":
                    d = max(0.0, float(lo[group, 2].min()))
                else:
                    others = [j for j in range(n) if solids[j][0] == target and j not in group]
                    d = min((apart(i, j) for i in group for j in others), default=np.inf)
                    if d == np.inf:      # further than NEAR: say how far all the same
                        d = min((apart(i, j, 10.0) for i in group for j in others), default=np.inf)
                if d > HELD:
                    accused.update(group)
                    middle = (lo[group].min(0) + hi[group].max(0)) / 2
                    errors.append(f"{name} stands {d * 1000:.1f} mm off {target}, which it is on, near {spot(middle)}")
    held = groups(range(n))
    biggest = max(held, key=lambda g: np.prod(hi[g].max(0) - lo[g].min(0)), default=[])
    for group in held:
        if group is biggest or accused & set(group) or lo[group, 2].min() <= HELD:
            continue
        d, j, i = min(((apart(i, j), j, i) for i in group for j in range(n) if j not in group), default=(np.inf, 0, 0))
        if d < NEAR:
            warnings.append(f"{solids[i][0]} stands {d * 1000:.1f} mm off {solids[j][0]}, near {spot((lo[i] + hi[i]) / 2)}: attached?")
    return errors, warnings


def inside(a, b):
    """Is the first corner of a within the closed solid b? (Asked of solids that do not cross.)"""
    p = np.repeat(a[0, :1], len(b), 0)
    far = p + np.array([.313, .217, .925]) * (np.ptp(b, (0, 1)).max() * 4 + np.abs(b - p[0]).max())
    return bool(crosses(p, far, b).sum() % 2)


def files_of(vmdl):
    """(drawn .obj, collision .obj or None) named by a .vmdl, relative to Assets."""
    text = Path(vmdl).read_text(encoding="utf-8", errors="replace")
    drawn = re.search(r'_class = "RenderMeshFile".*?filename = "([^"]+\.obj)"', text, re.S)
    solid = re.search(r'_class = "Physics(?:Mesh|Hull)File".*?filename = "([^"]+\.obj)"', text, re.S)
    return drawn and drawn.group(1), solid and solid.group(1)
