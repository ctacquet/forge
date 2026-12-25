"""A soft body from limbs that melt into each other: rings along a path, one closed skin round them all. Runs in Blender (numpy only, but for the mesh)."""
import numpy as np

CORNERS = np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)])


class Limb:
    """A limb whose section has a front, a back and a width of its own, and that runs smoothly through its stations: (x, y, z, half width, front, back) and,
    after them, how square it is (2 is an oval, 3 almost a box). toward: where its front is. round: how softly it melts into the rest; end: how far its ends
    bulge, a round cap if not said."""

    def __init__(self, stations, toward, round_=None, cut=False, end=None, each=16):
        s = np.array([[*r, 2.0][:7] if len(r) > 5 else [*r, r[4], 2.0] for r in stations], float)
        t = np.append(0, np.cumsum(np.linalg.norm(np.diff(s[:, :3], axis=0), axis=1)))
        u = np.linspace(0, t[-1], each * max(1, len(s) - 1) + 1)
        v = np.stack([smooth(t, s[:, i], u) for i in range(7)], 1)
        self.at, self.size, self.round, self.cut, self.end, self.step = v[:, :3], v[:, 3:], round_, cut, end, u[1] - u[0]
        way = np.gradient(self.at, axis=0)
        self.way = way / np.linalg.norm(way, axis=1, keepdims=True)
        front = np.array(toward, float) - (self.way @ np.array(toward, float))[:, None] * self.way
        self.front = front / np.linalg.norm(front, axis=1, keepdims=True)
        self.side = np.cross(self.way, self.front)

    def far(self, points):
        """How far points are from it, below 0 inside; what is well away is only said to be away."""
        most = self.size[:, :3].max() * 1.3 + .15
        near = ((points > self.at.min(0) - most) & (points < self.at.max(0) + most)).all(1)
        out = np.full(len(points), 1.0)
        some = np.flatnonzero(near)
        for i in range(0, len(some), 20000):
            out[some[i:i + 20000]] = self._far(points[some[i:i + 20000]])
        return out

    def _far(self, p):
        i = ((p ** 2).sum(1)[:, None] - 2 * p @ self.at.T + (self.at ** 2).sum(1)[None]).argmin(1)
        e = ((p - self.at[i]) * self.way[i]).sum(1)
        j = np.clip(i + np.sign(e).astype(int), 0, len(self.at) - 1)
        w = np.where(i != j, np.clip(np.abs(e) / self.step, 0, 1), 0)[:, None]
        c, z = self.at[i] * (1 - w) + self.at[j] * w, self.size[i] * (1 - w) + self.size[j] * w
        d = p - c
        a, b, e = ((d * v[i]).sum(1) for v in (self.front, self.side, self.way))
        e = np.where(i == j, np.abs(e), 0)                       # past an end: a round cap
        ra, q = np.where(a > 0, z[:, 1], z[:, 2]), z[:, 3]
        cap = np.minimum(z[:, 0], np.minimum(z[:, 1], z[:, 2]))
        cap = np.minimum(cap, self.end or 9)
        k = ((np.abs(a) / ra) ** q + (np.abs(b) / z[:, 0]) ** q + (e / cap) ** q) ** (1 / q)
        long = np.sqrt(a * a + b * b + e * e)
        return np.where(k > 1e-3, long * (1 - 1 / np.maximum(k, 1e-3)), -cap)


def smooth(t, v, u):
    """A curve through the values v at t that never swings past them."""
    if len(t) < 3:
        return np.interp(u, t, v)
    h, d = np.diff(t), np.diff(v) / np.diff(t)
    m = np.zeros(len(t))
    same = d[:-1] * d[1:] > 0
    a, b = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    m[1:-1][same] = ((a + b)[same]) / (a[same] / d[:-1][same] + b[same] / d[1:][same])
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(t, u, side="right") - 1, 0, len(h) - 1)
    k = (u - t[i]) / h[i]
    return ((2 * k ** 3 - 3 * k ** 2 + 1) * v[i] + (k ** 3 - 2 * k ** 2 + k) * h[i] * m[i] + (3 * k ** 2 - 2 * k ** 3) * v[i + 1] + (k ** 3 - k ** 2) * h[i] * m[i + 1])


def limb(points, path):
    """How far points are from a limb, below 0 inside. path: [(x, y, z, half width, half height)], the width along y, the height across the path."""
    path = np.array(path, float)
    best = np.full(len(points), np.inf)
    for a, b in zip(path, path[1:]):
        way = b[:3] - a[:3]
        t = np.clip((points - a[:3]) @ way / max(way @ way, 1e-12), 0, 1)[:, None]
        off = points - a[:3] - t * way
        size = a[3:] + t * (b[3:] - a[3:])
        q = np.stack([off[:, 1] / size[:, 0], np.hypot(off[:, 0], off[:, 2]) / size[:, 1]], 1)
        far = np.linalg.norm(q, axis=1)
        flat = np.linalg.norm(q / size, axis=1)          # how quickly that grows: makes it metres again
        best = np.minimum(best, np.where(far < 1e-6, -size.min(1), far * (far - 1) / np.maximum(flat, 1e-9)))
    return best


def melt(a, b, r):
    h = np.maximum(r - np.abs(a - b), 0) / r
    return np.minimum(a, b) - h * h * r / 4


def parted(f, voxel):
    """Cells that touch by an edge only would share it between four faces, a leak: the thinner of the two is emptied."""
    for _ in range(12):
        full, thin = f < 0, np.zeros(f.shape, bool)
        for a, b in ((0, 1), (0, 2), (1, 2)):
            u, v = np.moveaxis(full, (a, b), (0, 1)), np.moveaxis(f, (a, b), (0, 1))
            t = np.moveaxis(thin, (a, b), (0, 1))
            for p, q, r, s in (((0, 0), (1, 1), (0, 1), (1, 0)), ((0, 1), (1, 0), (0, 0), (1, 1))):
                cut = lambda w, o: w[o[0]:w.shape[0] - 1 + o[0], o[1]:w.shape[1] - 1 + o[1]]
                bad = cut(u, p) & cut(u, q) & ~cut(u, r) & ~cut(u, s)
                first = cut(v, p) > cut(v, q)
                cut(t, p)[bad & first] = True
                cut(t, q)[bad & ~first] = True
        if not thin.any():
            break
        f = np.where(thin, voxel * .05, f)
    return f


def surface(limbs, round_, voxel):
    """(points, four-sided faces). Limbs are given on the left or in the middle: the right is their mirror."""
    ends = np.concatenate([np.c_[p.at, p.size[:, :3]] if isinstance(p, Limb) else np.array(p, float)[:, [0, 1, 2, 3, 4, 4]] for p in limbs if not getattr(p, "cut", False)])
    most = ends[:, 3:].max(1)[:, None] + round_
    lo, hi = (ends[:, :3] - most).min(0), (ends[:, :3] + most).max(0)
    lo[1], hi[1] = -max(hi[1], -lo[1]), max(hi[1], -lo[1])
    lo = lo - voxel * 2.37
    lo[1] = -np.ceil(hi[1] / voxel + 2) * voxel - voxel / 2                # the same cells on both sides
    n = np.ceil((hi - lo) / voxel).astype(int) + 4
    n[1] = round(-2 * lo[1] / voxel) + 1
    axes = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    grid[:, 1] = np.abs(grid[:, 1])
    f = None
    for path in sorted(limbs, key=lambda p: getattr(p, "cut", False)):               # what is carved, once all is there
        if not isinstance(path, Limb):
            d, r = limb(grid, path), round_
        else:
            d, r = path.far(grid), path.round or round_
        f = d if f is None else -melt(-f, d, r) if getattr(path, "cut", False) else melt(f, d, r)
    f = parted(f.reshape(n), voxel)
    full = f < 0
    at = lambda e: tuple(e.T)
    cells, places, quads, ways = [], [], [], []
    for k in range(3):
        step = np.eye(3, dtype=int)[k]
        i, j = np.eye(3, dtype=int)[(k + 1) % 3], np.eye(3, dtype=int)[(k + 2) % 3]
        a, b = (tuple(slice(o * step[m], n[m] - (1 - o) * step[m]) for m in range(3)) for o in (0, 1))
        e = np.argwhere(full[a] != full[b])
        u, v = f[at(e)], f[at(e + step)]
        p = lo + (e + (u / (u - v))[:, None] * step) * voxel
        cells.append(np.stack([e - i - j, e - j, e, e - i], 1))
        places.append(p)
        ways.append(full[at(e)])
    cells = np.concatenate(cells)
    used, back = np.unique(np.ravel_multi_index(cells.reshape(-1, 3).T, n), return_inverse=True)
    p, count = np.concatenate(places).repeat(4, 0), np.bincount(back)
    points = np.stack([np.bincount(back, p[:, m]) / count for m in range(3)], 1)
    quads = back.reshape(-1, 4)
    return points, np.where(np.concatenate(ways)[:, None], quads, quads[:, ::-1])
