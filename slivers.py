"""Pieces of the layout so thin that no pixel of the texture falls inside them: nothing is painted there, and they would show as a black hairline.
They take what is painted on the face beside them (no Blender needed)."""
import numpy as np


def inside(t, slack=.02):
    """How many pixel middles lie inside a flat triangle, well inside."""
    lo, hi = np.floor(t.min(0) - .5).astype(int), np.ceil(t.max(0) + .5).astype(int)
    x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
    deep = np.full(x.shape, np.inf)
    way = 1 if (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) > (t[1, 1] - t[0, 1]) * (t[2, 0] - t[0, 0]) else -1
    for a, b in zip(t, np.roll(t, -1, 0)):
        side = b - a
        deep = np.minimum(deep, way * (side[0] * (y - a[1]) - side[1] * (x - a[0])) / max(np.hypot(*side), 1e-12))
    return int((deep > slack).sum())


def missed(uv, islands, size):
    """The pieces without a single pixel. uv: (faces, 3, 2), from 0 to 1; islands: lists of faces."""
    t = uv * size
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
    return [np.array(i) for i in islands if area[i].sum() < 2 * size and not any(inside(t[f]) for f in i)]


def lent(uv, points, corner, islands, size):
    """(pixels to fill, pixel each one copies), as places in the flat list of the picture's pixels, its first row at the bottom.
    points: (n, 3); corner: the three points of each face. The lender shares a corner with the sliver, else it is the nearest face."""
    lost = missed(uv, islands, size)
    if not lost:
        return np.empty(0, int), np.empty(0, int)
    t = uv * size
    middle, place = t.mean(1), points[corner].mean(1)
    side = np.linalg.norm(np.roll(t, -1, 1) - t, axis=2).max(1)
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    thick = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / np.maximum(side, 1e-12)
    ways = np.cross(points[corner[:, 1]] - points[corner[:, 0]], points[corner[:, 2]] - points[corner[:, 0]])
    ways /= np.maximum(np.linalg.norm(ways, axis=1), 1e-20)[:, None]
    _, same = np.unique(points.round(6), axis=0, return_inverse=True)          # a seam doubles its points
    same = same.ravel()[corner]
    good = thick > 3                                                              # its middle is painted for sure
    if not good.any():
        return np.empty(0, int), np.empty(0, int)
    to, of = [], []
    for f in np.concatenate(lost):
        beside = np.flatnonzero(good & np.isin(same, same[f]).any(1))
        if len(beside):
            by = beside[np.argmax(ways[beside] @ ways[f])]
        else:
            by = np.flatnonzero(good)[np.linalg.norm(place[good] - place[f], axis=1).argmin()]
        steps = np.linspace(0, 1, int(side[f] * 2) + 2)[:, None]
        line = np.concatenate([p + (q - p) * steps for p, q in zip(t[f], np.roll(t[f], -1, 0))])
        near = np.unique(np.floor(line[:, None] + np.array([(x, y) for x in (-.7, 0, .7) for y in (-.7, 0, .7)])).astype(int).reshape(-1, 2), axis=0)
        near = near[((near >= 0) & (near < size)).all(1)]
        to.append(near[:, 1] * size + near[:, 0])
        x, y = np.clip(middle[by].astype(int), 0, size - 1)
        of.append(np.full(len(near), y * size + x))
    return np.concatenate(to), np.concatenate(of)


def fill(image, pixels):
    """Paints them in a picture of Blender."""
    to, of = pixels
    if len(to):
        got = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(got)
        got = got.reshape(-1, image.channels)
        got[to] = got[of]
        image.pixels.foreach_set(got.ravel())
        image.update()
