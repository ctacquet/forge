"""Broken edges: pieces really gone from the sharp edges of a solid, which show in its outline, when the wear of looks.py is only painted.

The solid is kept where it is both inside its own faces and inside a rounded copy of itself, made larger by an uneven amount: where that amount is small the
round bites into the edge, elsewhere it passes outside and the edge stays. The flats are never touched, and the result is closed by construction.
"""
import math
from statistics import NormalDist

import bmesh
import numpy as np

from mathutils import Vector
from mathutils.bvhtree import BVHTree

import blend

# look: (how much longer the damage is along the grain, how rough the break is, triangles for each metre of edge)
BREAKS = {"concrete": (1.0, .15, 260), "wood": (6.0, .12, 100)}
CELLS = 5e4                  # on the surface: more of them only take time, unless the pieces gone would be too small to be seen by the grid
SHARE = np.linspace(.001, .999, 999)
STEPS = np.array([NormalDist().inv_cdf(float(s)) for s in SHARE])


def noise(p, scale, rng):
    """Smooth and random, about -1 to 1, in lumps `scale` wide (one number, or one for each axis)."""
    q = p / scale
    q = q - np.floor(q.min(0))
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    grid = rng.uniform(-1, 1, i.max(0) + 2)
    out = 0
    for c in np.ndindex(2, 2, 2):
        out = out + grid[tuple((i + c).T)] * np.prod(np.where(c, f, 1 - f), 1)
    return out * 1.5


def blurred(a, sigma):
    """sigma in cells."""
    r = math.ceil(sigma * 3)
    k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in range(3):
        pad = [(r, r) if i == axis else (0, 0) for i in range(3)]
        b, a = np.pad(a, pad), np.zeros_like(a)
        for j, w in enumerate(k):
            a += w * b[tuple(slice(j, j + a.shape[i]) if i == axis else slice(None) for i in range(3))]
    return a


def at(field, p, lo, voxel):
    """Values of a grid between its points."""
    q = (p - lo) / voxel
    i = np.clip(np.floor(q).astype(int), 0, np.array(field.shape) - 2)
    f = q - i
    return sum(field[tuple((i + c).T)] * np.prod(np.where(c, f, 1 - f), 1) for c in np.ndindex(2, 2, 2))


def thickness(me):
    """Of a plate that has as much volume and as much surface."""
    me.calc_loop_triangles()
    v = np.array([p.co for p in me.vertices])[np.array([t.vertices for t in me.loop_triangles])]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    return abs((v[:, 0] * n).sum()) / 3 / max(np.linalg.norm(n, axis=1).sum(), 1e-12)


def enough(me, look):
    """Triangles for its broken edges to show, from the length of its sharp edges."""
    bm = bmesh.new()
    bm.from_mesh(me)
    long = sum(e.calc_length() for e in bm.edges if e.is_convex and e.calc_face_angle(0) > math.radians(50))
    long += sum(e.calc_length() for e in bm.edges if e.is_convex and math.radians(20) < e.calc_face_angle(0) <= math.radians(50)) / 2      # a bevel has two
    bm.free()
    return int(min(4000, max(400, long * BREAKS[look][2])))


def largest(points, faces):
    """Without the crumbs that nothing holds any more."""
    group = np.arange(len(points))
    while True:                                          # each point takes the lowest number among its neighbours
        low = group[faces].min(1)
        new = group.copy()
        np.minimum.at(new, faces.ravel(), low.repeat(4))
        new = new[new]
        if (new == group).all():
            break
        group = new
    keep = group == np.bincount(group).argmax()
    return points[keep], (np.cumsum(keep) - 1)[faces[keep[faces[:, 0]]]]


def within(points, t):
    """Nothing grows: what sticks out of the solid of that tree goes back to its face."""
    for i, q in enumerate(points):
        near, out, _, _ = t.find_nearest(q)
        if out.dot(near) < out.dot(Vector(q)):
            points[i] = near
    return points


def chip(me, much, size, look, seed, fine=1.0):
    """(points, four-sided faces) of the closed surface. size: metres, how large the largest pieces gone are."""
    along, rough, _ = BREAKS[look]
    rng = np.random.default_rng(seed)
    v = np.array([p.co for p in me.vertices])
    frame = np.eye(3)
    if along > 1:                                        # worked out on a board made shorter, then pulled back to its length: splinters, and far fewer cells
        c = v - v.mean(0)
        frame = np.linalg.eigh(c.T @ c)[1][:, ::-1]      # its long side first
        frame[:, 2] *= np.sign(np.linalg.det(frame))
        long, wide = np.ptp(v @ frame, axis=0)[:2]
        frame = frame @ np.diag([1 / min(along, max(1, long / wide)), 1, 1])
    v = v @ frame
    me.calc_loop_triangles()
    lo, hi = v.min(0), v.max(0)
    c = v[np.array([t.vertices for t in me.loop_triangles])]
    skin = np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1).sum() / 2
    voxel = max(size / 5, min(size / 2.2, (skin / CELLS) ** .5)) * fine
    lo = lo - voxel * (2.5 + np.array([.1371, .0713, .0397]))        # off the round numbers of a recipe
    n = np.ceil((hi - lo) / voxel).astype(int) + 3
    axes = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]
    t = BVHTree.FromPolygons(v.tolist(), [t.vertices for t in me.loop_triangles])
    full = blend.inside(t, axes)

    # exact distances close to the surface, one cell or more elsewhere
    close = np.zeros(n, bool)
    for axis in range(3):
        a, b = (tuple(s if i == axis else slice(None) for i in range(3)) for s in (slice(1, None), slice(None, -1)))
        turn = full[a] != full[b]
        close[a] |= turn
        close[b] |= turn
    for axis in range(3):                                # and their neighbours: the rounded copy needs a clean start
        a, b = (tuple(s if i == axis else slice(None) for i in range(3)) for s in (slice(1, None), slice(None, -1)))
        was = close.copy()
        close[a] |= was[b]
        close[b] |= was[a]
    d = np.where(full, -2.0, 2.0) * voxel
    where = lo + np.argwhere(close) * voxel
    d[close] = blend.far(t, where)[0] * np.where(full[close], -1, 1)
    # the share of solid around each point, told as a distance: exact on a flat, larger at an edge, larger still at a corner
    round_ = -size * np.interp(blurred(np.clip(.5 - d / (2 * voxel), 0, 1), size / voxel), SHARE, STEPS)

    # how far outside the round passes: near nothing where a piece is gone
    band = np.abs(round_) < 1.6 * size
    p = lo + np.argwhere(band) * voxel
    lumps = noise(p, size * 3.2, rng) + .5 * noise(p, size * 1.3, rng)
    gone = np.clip((lumps - (.75 - 1.25 * much)) / .40, 0, 1)
    small = np.clip((noise(p, size * 2, rng) - (.85 - .7 * much)) / .5, 0, 1) * .6
    deep = np.maximum(gone * np.clip(.85 + .35 * noise(p, size * 1.6, rng), 0, 1.1), small)
    slack = np.full(n, 9.0 * size)
    slack[band] = size * (.78 - .62 * deep + rough * noise(p, size * .7, rng) * np.minimum(1, 2 * deep))
    round_ = round_ - np.maximum(slack, .19 * size)
    full = np.maximum(d, round_) < 0
    for _ in range(20):                                  # two corners of a square that touch only across it would share an edge: they go
        lone = np.zeros(n, bool)
        for i, j in ((0, 1), (0, 2), (1, 2)):
            c = [tuple(slice(1, None) if k == i and x or k == j and y else slice(None, -1) if k in (i, j) else slice(None) for k in range(3)) for x, y in ((0, 0), (1, 1), (1, 0), (0, 1))]
            a, b, x, y = (full[q] for q in c)
            for q, bad in ((c[0], a & b & ~x & ~y), (c[2], x & y & ~a & ~b)):
                lone[q] |= bad
        if not lone.any():
            break
        round_[lone] = .05 * voxel
        full &= ~lone
    slope = np.stack(np.gradient(round_), -1)

    crossed, places, ways = [], [], []
    for k in range(3):
        step = np.eye(3, dtype=int)[k]
        head = tuple(slice(0, n[i] - step[i]) for i in range(3))
        tail = tuple(slice(step[i], None) for i in range(3))
        e = np.argwhere(full[head] != full[tail])
        a, b = tuple(e.T), tuple((e + step).T)
        # each of the two surfaces crosses at its own place: the one further in counts
        def cross(g):
            u, w = g[a], g[b]
            return np.where((u < 0) != (w < 0), u / np.where(u == w, 1, u - w), np.nan)
        cuts = np.stack([cross(d), cross(round_)])
        far_in = np.where(full[a], np.where(np.isnan(cuts), 2, cuts), np.where(np.isnan(cuts), 2, 1 - cuts))
        own = far_in.argmin(0)
        s = np.where(own == 0, cuts[0], cuts[1])
        q = lo + (e + s[:, None] * step) * voxel
        w = blend.far(t, q)[1]
        g = np.stack([at(slope[..., i], q, lo, voxel) for i in range(3)], 1)
        w = np.where((own == 1)[:, None], g / np.maximum(np.linalg.norm(g, axis=1), 1e-12)[:, None], w)
        i, j = np.eye(3, dtype=int)[(k + 1) % 3], np.eye(3, dtype=int)[(k + 2) % 3]
        crossed.append((np.stack([e - i - j, e - j, e, e - i], 1), full[a]))
        places.append(q)
        ways.append(w)
    points, faces = largest(*blend.skin(crossed, places, ways, lo, n, voxel))
    return within(points, t) @ np.linalg.inv(frame), faces
