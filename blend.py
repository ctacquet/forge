"""Two solids that flow into each other, with a round of a given radius where they meet: through a grid of distances (numpy and mathutils).

Each cell of the grid that the new surface crosses gets one point, put where the faces round it meet, so that edges away from the round stay sharp.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def tree(me):
    me.calc_loop_triangles()
    return BVHTree.FromPolygons([v.co for v in me.vertices], [t.vertices for t in me.loop_triangles])


def inside(t, axes):
    """Which points of a grid are in a solid: a line up through each column, and the crossings counted."""
    xs, ys, zs = axes
    out, up = np.zeros([len(a) for a in axes], bool), Vector((0, 0, 1))
    start = float(zs[0]) - 1
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            at, hits = Vector((x, y, start)), []
            while len(hits) < 200:
                hit = t.ray_cast(at, up)[0]
                if hit is None:
                    break
                hits.append(hit.z)
                at = Vector((x, y, hit.z + 1e-6))
            if hits:
                out[i, j] = np.searchsorted(hits, zs) % 2 == 1
    return out


def far(t, points):
    """Distance of each point to a solid's surface, and the way out of the face it is nearest to."""
    d, way = np.empty(len(points)), np.empty((len(points), 3))
    for i, p in enumerate(points):
        _, n, _, d[i] = t.find_nearest(p)
        way[i] = n
    return d, way


def meet(a, b, r):
    """The distance to both together, with a round of radius r in the corner between them."""
    return np.maximum(r, np.minimum(a, b)) - np.hypot(np.maximum(r - a, 0), np.maximum(r - b, 0))


SIGNS = {"add": (1, 1, 1), "cut": (-1, 1, -1), "intersect": (-1, -1, -1)}      # of the first, of the second, of the result


def blend(one, two, r, how, voxel):
    """(points, four-sided faces) of the closed surface."""
    sa, sb, out = SIGNS[how]
    trees = tree(one), tree(two)
    boxes = [np.array([v.co for v in me.vertices]) for me in (one, two)]
    lo, hi = np.min([b.min(0) for b in boxes], 0), np.max([b.max(0) for b in boxes], 0)
    if how != "add":
        lo, hi = boxes[0].min(0), boxes[0].max(0)
    lo, n = lo - voxel * (2.5 + np.array([.1371, .0713, .0397])), None      # off the round numbers of a recipe: no point falls on a face
    n = np.ceil((hi - lo) / voxel).astype(int) + 3
    axes = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]

    # distances: everywhere on a coarse grid, then exactly near the surface to come
    rough = [np.append(np.arange(0, k - 1, 4), k - 1) for k in n]
    coarse = np.stack(np.meshgrid(*(a[k] for a, k in zip(axes, rough)), indexing="ij"), -1)
    block = [np.abs(np.arange(k)[:, None] - q).argmin(1) for k, q in zip(n, rough)]
    fields = []
    signs = [np.where(inside(t, axes), -1, 1) for t in trees]
    for t in trees:
        d, _ = far(t, coarse.reshape(-1, 3))
        fields.append(d.reshape(coarse.shape[:3])[np.ix_(*block)])
    a, b = (f * s for f, s in zip(fields, signs))
    # a point is 2 cells from its coarse one along each axis at most, and either distance off by as much
    near = np.abs(meet(sa * a, sb * b, r)) < voxel * 4 * math.sqrt(3) * 1.5
    at = np.argwhere(near)
    where = lo + at * voxel
    for f, s, t in zip((a, b), signs, trees):
        f[near] = far(t, where)[0] * s[near]
    f = meet(sa * a, sb * b, r) * out
    full = f < 0

    # where the edges of the grid cross the surface: place and way out, for the four cells round each
    crossed, places, ways = [], [], []
    for k in range(3):
        step = np.eye(3, dtype=int)[k]
        head = tuple(slice(0, n[i] - step[i]) for i in range(3))
        tail = tuple(slice(step[i], None) for i in range(3))
        e = np.argwhere(full[head] != full[tail])
        u, v = f[tuple(e.T)], f[tuple((e + step).T)]
        p = lo + (e + (u / (u - v))[:, None] * step) * voxel
        (da, wa), (db, wb) = (far(t, p) for t in trees)
        ia, ib = (s[tuple((e + (np.abs(v) < np.abs(u))[:, None] * step).T)] for s in signs)
        ka, kb = np.maximum(r - sa * da * ia, 0), np.maximum(r - sb * db * ib, 0)
        alone = (ka <= 0) | (kb <= 0)
        ka, kb = np.where(alone, sa * da * ia <= sb * db * ib, ka), np.where(alone, sa * da * ia > sb * db * ib, kb)
        w = (ka[:, None] * sa * wa + kb[:, None] * sb * wb) * out
        w /= np.maximum(np.linalg.norm(w, axis=1), 1e-12)[:, None]
        i, j = np.eye(3, dtype=int)[(k + 1) % 3], np.eye(3, dtype=int)[(k + 2) % 3]
        crossed.append((np.stack([e - i - j, e - j, e, e - i], 1), full[tuple(e.T)]))
        places.append(p)
        ways.append(w)
    return skin(crossed, places, ways, lo, n, voxel)


def skin(crossed, places, ways, lo, n, voxel):
    """(points, four-sided faces) from where the edges of a grid cross a surface: for each way of the grid, the four cells round each edge and whether it
    leaves the solid, the place, the way out."""
    cells = np.concatenate([c for c, _ in crossed])
    p, w = np.concatenate(places).repeat(4, 0), np.concatenate(ways).repeat(4, 0)
    flat = np.ravel_multi_index(cells.reshape(-1, 3).T, n)
    used, back = np.unique(flat, return_inverse=True)
    count = np.bincount(back)
    middle = np.stack([np.bincount(back, p[:, i]) / count for i in range(3)], 1)
    # the point nearest to every plane through a crossing, square to its way out
    off = ((p - middle[back]) * w).sum(1)
    ata = np.stack([np.bincount(back, w[:, i] * w[:, j]) for i in range(3) for j in range(3)], 1).reshape(-1, 3, 3)
    atb = np.stack([np.bincount(back, w[:, i] * off) for i in range(3)], 1)
    points = middle + np.einsum("nij,nj->ni", np.linalg.pinv(ata, rcond=.05, hermitian=True), atb)
    corner = lo + np.stack(np.unravel_index(used, n), 1) * voxel
    points = np.clip(points, corner, corner + voxel)
    quads = back.reshape(-1, 4)
    out_first = np.concatenate([s for _, s in crossed])
    quads = np.where(out_first[:, None], quads, quads[:, ::-1])
    return points, quads
