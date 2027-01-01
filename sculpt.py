"""Strokes of a brush on a closed solid, as if it were clay: for what no cut or lathe gives (a face, a rock, a carved figure). `Solid.sculpt` calls it. Runs in Blender.

A stroke follows points that are first brought onto the surface. The triangles near it are halved until they are fine enough for its radius, in a way that leaves
no gap, then the points it reaches move, in steps short enough for the surface not to fold over itself."""
import numpy as np
from mathutils.bvhtree import BVHTree

MOST = 400_000               # triangles, more than that and it says so
# brush: (how high it goes without height=, in radii; how sharp its middle is; how much it draws points to its middle)
RAISES = {"draw": (.25, 1, 0), "clay": (.25, 3, 0), "dig": (-.25, 1, 0), "crease": (-.2, 0, .3), "ridge": (.2, 0, .3), "inflate": (.25, 1, 0)}
SHARES = {"pinch": .5, "flatten": .8, "fill": .8, "smooth": .8}        # brushes whose height is a strength, 0 to 1
BRUSHES = (*RAISES, "pull", *SHARES)


class SculptError(Exception):
    pass


def numbers(me):
    me.calc_loop_triangles()
    v, t = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3), t.reshape(-1, 3)


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-20)


def normals(v, t):
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    out = np.zeros_like(v)
    for k in range(3):
        for a in range(3):
            out[:, a] += np.bincount(t[:, k], n[:, a], len(v))
    return unit(out)


def spaced(p, r, step):
    """Points of a path no more than `step` radii apart, with their radii."""
    if len(p) == 1:
        return p, r
    at, out, wide = np.arange(len(p)), [], []
    for i in range(len(p) - 1):
        n = max(1, int(np.ceil(np.linalg.norm(p[i + 1] - p[i]) / (step * min(r[i], r[i + 1])))))
        s = i + np.arange(n) / n
        out.append(np.stack([np.interp(s, at, p[:, k]) for k in range(3)], 1))
        wide.append(np.interp(s, at, r))
    return np.concatenate([*out, p[-1:]]), np.concatenate([*wide, r[-1:]])


class Stroke:
    """A path with its radii; its other half when there is a mirror: each point of the solid follows the nearest of the two."""

    def __init__(self, p, r, pull, mirror):
        sides = [1] if mirror is None else [1, -1]
        self.ends, self.p, self.r, self.pull = [], [], [], []
        for s in sides:
            flip = np.ones(3)
            if mirror is not None:
                flip[mirror] = s
            self.ends.append((len(self.r), len(self.r) + len(r)))
            self.p.extend(p * flip)
            self.r.extend(r)
            self.pull.extend(np.broadcast_to(pull * flip, p.shape) if pull is not None else np.zeros(p.shape))
        self.p, self.r, self.pull = np.array(self.p), np.array(self.r), np.array(self.pull)

    def stick(self, v, t):
        """Onto the surface; how far the farthest point was from it, in radii."""
        tree = BVHTree.FromPolygons(v.tolist(), t.tolist())
        near = np.array([tree.find_nearest(q)[0] for q in self.p])
        off = (np.linalg.norm(near - self.p, axis=1) / self.r).max()
        self.p = near
        return off

    def near(self, q):
        """For each point: its distance in radii, and the two points of the path it is between, with the share of the second."""
        best, a_, b_, s_ = np.full(len(q), np.inf), np.zeros(len(q), int), np.zeros(len(q), int), np.zeros(len(q))
        for lo, hi in self.ends:
            for a in range(lo, max(hi - 1, lo + 1)):
                b = min(a + 1, hi - 1)
                d = self.p[b] - self.p[a]
                s = np.clip((q - self.p[a]) @ d / max(d @ d, 1e-20), 0, 1) if a != b else np.zeros(len(q))
                far = np.linalg.norm(q - self.p[a] - s[:, None] * d, axis=1) / (self.r[a] + s * (self.r[b] - self.r[a]))
                won = far < best
                best[won], a_[won], b_[won], s_[won] = far[won], a, b, s[won]
        return best, a_, b_, s_

    def box(self, more=1.0):
        wide = self.r[:, None] * more
        return (self.p - wide).min(0), (self.p + wide).max(0)


def mix(values, a, b, s):
    return values[a] + (values[b] - values[a]) * (s if values.ndim == 1 else s[:, None])


def finer(v, t, stroke, fine):
    """Halves the edges near the stroke that are longer than `fine` of its radius; the new points go on the curve that the normals at both ends tell."""
    for _ in range(14):
        lo, hi = stroke.box(1.3)
        c = v[t]
        close = np.flatnonzero(((c.max(1) >= lo) & (c.min(1) <= hi)).all(1))
        keys = np.sort((t[close] * len(v) + t[close][:, [1, 2, 0]]).ravel())
        edges = np.stack((keys // len(v), keys % len(v)), 1)
        edges = edges[edges[:, 0] < edges[:, 1]]         # each one once: a closed solid has it both ways
        long = np.linalg.norm(v[edges[:, 0]] - v[edges[:, 1]], axis=1)
        far, a, b, s = stroke.near((v[edges[:, 0]] + v[edges[:, 1]]) / 2)
        r = mix(stroke.r, a, b, s)
        edges = edges[long > r * fine * (1 + np.maximum(far - long / (2 * r) - 1, 0) * 4)]        # longer and longer past its rim
        if not len(edges):
            return v, t
        if len(t) + 2 * len(edges) > MOST:
            raise SculptError(f"more than {MOST} triangles: larger radii, or detail= under 1")
        n = normals(v, t)
        p, q, np_, nq = v[edges[:, 0]], v[edges[:, 1]], n[edges[:, 0]], n[edges[:, 1]]
        d = q - p
        bow = (np_ * (np_ * d).sum(1)[:, None] - nq * (nq * d).sum(1)[:, None]) / 8
        bow[(np_ * nq).sum(1) < .7] = 0                  # a sharp edge stays straight
        keys = edges[:, 0] * len(v) + edges[:, 1]

        def middle(a, b):
            k = np.minimum(a, b) * len(v) + np.maximum(a, b)
            i = np.minimum(np.searchsorted(keys, k), len(keys) - 1)
            return np.where(keys[i] == k, len(v) + i, -1)
        m = np.stack([middle(t[:, k], t[:, (k + 1) % 3]) for k in range(3)], 1)
        many = (m >= 0).sum(1)
        new = [t[many == 0]]
        for k in range(3):                               # one edge halved: two triangles
            on = (many == 1) & (m[:, k] >= 0)
            a, b, c, x = t[on, k], t[on, (k + 1) % 3], t[on, (k + 2) % 3], m[on, k]
            new += [np.stack((a, x, c), 1), np.stack((x, b, c), 1)]
            on = (many == 2) & (m[:, k] < 0)             # two: the corner between them, and a four-sided rest
            a, b, c, x, y = t[on, k], t[on, (k + 1) % 3], t[on, (k + 2) % 3], m[on, (k + 1) % 3], m[on, (k + 2) % 3]
            new += [np.stack((x, c, y), 1), np.stack((a, b, x), 1), np.stack((a, x, y), 1)]
        on = many == 3
        (a, b, c), (x, y, z) = t[on].T, m[on].T
        new += [np.stack(q, 1) for q in ((a, x, z), (x, b, y), (z, y, c), (x, y, z))]
        v, t = np.concatenate((v, (p + q) / 2 + bow)), np.concatenate(new)
    return v, t


def turned(v, t, on, rounds=3):
    """The same surface with fewer needles: an edge between two triangles of `on` is turned to join their other corners where that opens their angles."""
    hit = np.zeros(len(v), bool)
    hit[on] = True
    t, n = t.copy(), len(v)
    for _ in range(rounds):
        f = np.flatnonzero(hit[t].all(1))
        if not len(f):
            break
        a, b, c = t[f].ravel(), t[f][:, [1, 2, 0]].ravel(), t[f][:, [2, 0, 1]].ravel()
        face = f.repeat(3)
        order = np.argsort(a * n + b)
        keys = (a * n + b)[order]
        up = np.flatnonzero(a < b)                       # each edge once, with its other side
        i = np.minimum(np.searchsorted(keys, b[up] * n + a[up]), len(keys) - 1)
        up, other = up[keys[i] == b[up] * n + a[up]], order[i[keys[i] == b[up] * n + a[up]]]
        p, q, x, y, one, two = a[up], b[up], c[up], c[other], face[up], face[other]

        def angle(o, u, w):
            d, e = unit(v[u] - v[o]), unit(v[w] - v[o])
            return np.arccos(np.clip((d * e).sum(1), -1, 1))
        gain = angle(x, p, q) + angle(y, p, q) - np.pi   # Delaunay: the two corners that look at the edge
        n1, n2 = np.cross(v[q] - v[p], v[x] - v[p]), np.cross(v[p] - v[q], v[y] - v[q])
        m1, m2 = np.cross(v[y] - v[x], v[q] - v[x]), np.cross(v[x] - v[y], v[p] - v[y])
        whole = unit(n1 + n2)
        flat = (unit(n1) * unit(n2)).sum(1) > .85
        good = flat & (gain > .05) & ((unit(m1) * whole).sum(1) > .8) & ((unit(m2) * whole).sum(1) > .8)
        k = np.flatnonzero(good)
        beside = t[hit[t].any(1)]                        # an edge that exists already is not made twice
        sides = np.sort((beside * n + beside[:, [1, 2, 0]]).ravel())
        for u, w in ((x, y), (y, x)):
            want = u[k] * n + w[k]
            k = k[sides[np.minimum(np.searchsorted(sides, want), len(sides) - 1)] != want]
        k = k[np.argsort(-gain[k], kind="stable")]
        # only those that are the first to ask for each of the four corners: no two then touch
        first = np.full(n, len(k))
        four = np.stack((p[k], q[k], x[k], y[k]), 1)
        np.minimum.at(first, four, np.arange(len(k))[:, None])
        k = k[(first[four] == np.arange(len(k))[:, None]).all(1)]
        if not len(k):
            break
        few = len(k) < len(f) / 200
        t[one[k]], t[two[k]] = np.stack((x[k], y[k], q[k]), 1), np.stack((y[k], x[k], p[k]), 1)
        if few:
            break
    return t


def around(v, t, on):
    """The middle of the neighbours of each point of `on`."""
    hit = np.zeros(len(v), bool)
    hit[on] = True
    f = t[hit[t].any(1)]
    a, b = np.concatenate((f, f[:, [1, 2, 0]])).ravel(), np.concatenate((f[:, [1, 2, 0]], f)).ravel()
    count = np.maximum(np.bincount(a, minlength=len(v)), 1)
    return np.stack([np.bincount(a, v[b, k], len(v)) / count for k in range(3)], 1)[on]


def stroke(v, t, brush, path, radius, height, mirror, fine):
    """(points, triangles) after one stroke."""
    p, r = spaced(path, radius, .4)
    pull = np.array(height, float) if brush == "pull" else None
    s = Stroke(p, r, pull, mirror)
    off = s.stick(v, t)
    if off > 1:
        raise SculptError(f"its path passes {off * r.max():.3f} m from the surface, more than its radius: bring it nearer")
    far = np.linalg.norm(pull) if pull is not None else abs(height) if brush in RAISES else 0
    steps = max(1, int(np.ceil(far / r.min() / .3)))
    if steps > 60:
        raise SculptError(f"it goes {far:.3f} m with a radius of {r.min():.3f} m: a larger radius, or several strokes")
    sharp = brush in ("crease", "ridge", "pinch")
    for _ in range(steps):
        v, t = finer(v, t, s, fine * (.6 if sharp else 1))
        d, a, b, k = s.near(v)
        on = np.flatnonzero(d < 1)
        if not len(on):
            raise SculptError("it touches no point")
        t = turned(v, t, on, 8)
        d, a, b, k = d[on], a[on], b[on], k[on]
        n = normals(v, t)
        soft = (1 - d ** 2) ** 2                         # round at the middle, and dies out at the rim
        weight = np.zeros(len(v))
        weight[on] = soft
        # which way the surface looks at each point of the path: that of what lies round it, as a whole
        way = np.zeros_like(s.p)
        for i, (q, wide) in enumerate(zip(s.p, s.r)):
            w = np.clip(1 - np.linalg.norm(v[on] - q, axis=1) / wide, 0, 1)
            way[i] = (n[on] * w[:, None]).sum(0)
        way = unit(way)
        out, mid = unit(mix(way, a, b, k)), mix(s.p, a, b, k)
        if brush == "pull":
            v[on] += mix(s.pull, a, b, k) / steps * soft[:, None]
            s.p += s.pull / steps                        # the brush goes with what it pulls
        elif brush in RAISES:
            _, flat, draws = RAISES[brush]
            shape = (1 - d) ** 2 if sharp else np.minimum(1, (1 - d ** 2) * 2.2) ** 2 if flat > 1 else soft
            v[on] += (n[on] if brush == "inflate" else out) * (shape * height / steps)[:, None]
            if draws:
                to = mid - v[on]
                to -= out * (to * out).sum(1)[:, None]
                v[on] += to * (soft * draws / steps)[:, None]
            if steps > 1:
                s.p += way * height / steps
        elif brush == "pinch":
            to = mid - v[on]
            to -= out * (to * out).sum(1)[:, None]
            v[on] += to * (soft * height)[:, None]
        elif brush in ("flatten", "fill"):
            level = np.array([np.average(v[on], axis=0, weights=np.exp(-3 * ((v[on] - q) ** 2).sum(1) / wide ** 2)) for q, wide in zip(s.p, s.r)])
            up = ((mix(level, a, b, k) - v[on]) * out).sum(1)
            v[on] += out * ((up if brush == "flatten" else np.maximum(up, 0)) * soft * height)[:, None]
        else:
            for _ in range(8):
                v[on] += (around(v, t, on) - v[on]) * (soft * height * .7)[:, None]
        if brush != "smooth":                            # points slide along the surface to stay evenly spread
            for _ in range(2):
                n, to = normals(v, t)[on], around(v, t, on) - v[on]
                v[on] += (to - n * (to * n).sum(1)[:, None]) * np.minimum(1, 2 * soft)[:, None] * (.15 if sharp else .4)
    return v, t


def sculpt(me, strokes, mirror, detail):
    """(points, triangles) once all the strokes are made, one after the other."""
    v, t = numbers(me)
    for i, one in enumerate(strokes, 1):
        try:
            brush, path, radius, *rest = one
            if brush not in BRUSHES:
                raise SculptError(f"no such brush; there are {' '.join(BRUSHES)}")
            path = np.atleast_2d(np.array(path, float))
            radius = np.broadcast_to(np.array(radius, float), len(path)).copy()
            if path.shape[1] != 3 or len(rest) > 1 or not (radius > 0).all():
                raise ValueError
            height = rest[0] if rest else None
            if brush == "pull":
                if np.shape(height) != (3,):
                    raise SculptError("pull goes somewhere: its last value is (dx, dy, dz), in metres")
            elif height is None:
                height = SHARES[brush] if brush in SHARES else RAISES[brush][0] * radius.max()
            else:
                height = float(height)
                if brush in SHARES and not 0 <= height <= 1:
                    raise SculptError(f"its last value is a strength from 0 to 1, not {height}")
                if brush in ("dig", "crease"):
                    height = -height
            v, t = stroke(v, t, brush, path, radius, height, mirror, .22 / detail)
        except SculptError as e:
            raise SculptError(f"stroke {i} ({one[0]}): {e}") from None
        except (ValueError, TypeError, IndexError):
            raise SculptError(f"stroke {i}: written (brush, (x, y, z) or [points], radius or [one for each point], height)") from None
    return v, t
