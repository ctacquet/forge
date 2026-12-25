"""A soft body from limbs that melt into each other: rings along a path, one closed skin round them all. Runs in Blender (numpy only, but for the mesh)."""
import numpy as np

CORNERS = np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)])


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


def surface(limbs, round_, voxel):
    """(points, four-sided faces). Limbs are given on the left or in the middle: the right is their mirror."""
    ends = np.concatenate([np.array(p, float) for p in limbs])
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
    for path in limbs:
        d = limb(grid, path)
        f = d if f is None else melt(f, d, round_)
    f = f.reshape(n)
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
