"""Exact distances between triangles, with numpy alone: shared by the checks of audit.py and by those a recipe asks for (kit.py)."""
import numpy as np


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


def corners(t):
    """One corner of each separate piece of some triangles."""
    p, at = np.unique(t.reshape(-1, 3), axis=0, return_inverse=True)
    at, first = at.reshape(-1, 3), np.arange(len(p))
    while True:                                          # each point takes the lowest number of its triangles, until a piece has only one
        low = first.copy()
        np.minimum.at(low, at, first[at].min(1)[:, None])
        low = low[low]
        if (low == first).all():
            return p[np.unique(first)]
        first = low


def inside(a, b):
    """Is a piece of a within the closed solid b? One corner of each tells. (Asked of solids that do not cross.)"""
    c = corners(a)
    for one in c[np.all((c > b.min((0, 1))) & (c < b.max((0, 1))), 1)]:      # the others are out of its box: no need to ask
        p = np.repeat(one[None], len(b), 0)
        far = p + np.array([.313, .217, .925]) * (np.ptp(b, (0, 1)).max() * 4 + np.abs(b - one).max())
        if crosses(p, far, b).sum() % 2:
            return True
    return False


def clearance(a, b):
    """The gap between two solids given as triangles: 0 when they touch, cross, or one is inside the other."""
    p, q = np.unique(a.reshape(-1, 3), axis=0), np.unique(b.reshape(-1, 3), axis=0)
    reach = min(np.linalg.norm(p[i:i + 256, None] - q, axis=2).min() for i in range(0, len(p), 256))      # no corner is nearer than the answer
    d = nearest(a, b, float(reach) + 1e-6)
    d = float(reach) if d == np.inf else d
    return 0.0 if d and (inside(a, b) or inside(b, a)) else d
