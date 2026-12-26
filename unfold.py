"""An unrolled surface that lies on itself: two places of the model would share the same spot of the texture, and one would wear the other's colours.
Runs in Blender."""
import numpy as np
from bpy_extras.mesh_utils import mesh_linked_uv_islands

import slivers


def crossing(t):
    """The pairs (n, 2) of flat triangles that cover each other; those that only share an edge or a corner do not. t: (faces, 3, 2)."""
    lo, hi = t.min(1), t.max(1)
    pairs = []
    order = np.argsort(lo[:, 0], kind="stable")
    ends = np.searchsorted(lo[order, 0], hi[order, 0])
    for k, i in enumerate(order):
        near = order[k + 1:ends[k]]
        near = near[(lo[near, 1] < hi[i, 1]) & (hi[near, 1] > lo[i, 1])]
        if len(near):
            pairs.append(np.stack((np.full(len(near), i), near), 1))
    if not pairs:
        return np.empty((0, 2), int)
    pairs = np.concatenate(pairs)
    a, b = t[pairs[:, 0]], t[pairs[:, 1]]
    both = np.concatenate((a, b), 1)
    sides = np.concatenate((np.roll(a, -1, 1) - a, np.roll(b, -1, 1) - b), 1)
    long = np.linalg.norm(sides, axis=2, keepdims=True)
    away = np.stack((-sides[..., 1], sides[..., 0]), -1) / np.maximum(long, 1e-20)
    seen = np.einsum("nsk,npk->nsp", away, both)                 # a side with a triangle on each hand keeps them apart
    p, q = seen[..., :3], seen[..., 3:]
    deep = np.minimum(p.max(2) - q.min(2), q.max(2) - p.min(2))
    deep[long[..., 0] < 1e-12] = np.inf
    return pairs[deep.min(1) > 1e-3 * long[..., 0].max(1)]


def layers(faces, uv, corner):
    """For each face of a piece, the sheet it goes to so that no sheet covers itself. It spreads from the largest face: what is folded over leaves together."""
    out = np.zeros(len(faces), int)
    pairs = crossing(uv[faces])
    if not len(pairs):
        return out
    foes, beside, by = [[] for _ in faces], [[] for _ in faces], {}
    for a, b in pairs:
        foes[a].append(b)
        foes[b].append(a)
    for i, f in enumerate(faces):
        for v in corner[f]:
            by.setdefault(v, []).append(i)
    for group in by.values():
        for i in group:
            beside[i] += [j for j in group if j != i]
    (ax, ay), (bx, by_) = (uv[faces][:, 1] - uv[faces][:, 0]).T, (uv[faces][:, 2] - uv[faces][:, 0]).T
    out[:] = -1
    for first in np.argsort(-np.abs(ax * by_ - ay * bx), kind="stable"):
        todo, at = [(first, 0)], 0
        while at < len(todo):
            i, k = todo[at]
            at += 1
            if out[i] >= 0:
                continue
            taken = {out[j] for j in foes[i]}
            if k in taken:
                k = next(n for n in range(len(taken) + 1) if n not in taken)
            out[i] = k
            todo += [(j, k) for j in beside[i] if out[j] < 0]
    return out


def thin(me, size):
    """What slivers.fill paints on a picture of the layout in use, `size` pixels wide."""
    uv, corner, points = np.empty(len(me.loops) * 2), np.empty(len(me.loops), int), np.empty(len(me.vertices) * 3)
    me.uv_layers.active.data.foreach_get("uv", uv)
    me.loops.foreach_get("vertex_index", corner)
    me.vertices.foreach_get("co", points)
    return slivers.lent(uv.reshape(-1, 3, 2), points.reshape(-1, 3), corner.reshape(-1, 3), [list(i) for i in mesh_linked_uv_islands(me)], size)


def apart(me, step=10.0):
    """Sends what covers something else of its own piece `step` higher, sheet by sheet: pieces of their own, to be packed again. How many faces moved."""
    layer = me.uv_layers.active.data
    uv, corner = np.empty(len(me.loops) * 2), np.empty(len(me.loops), int)
    layer.foreach_get("uv", uv)
    me.loops.foreach_get("vertex_index", corner)
    uv, corner, moved = uv.reshape(-1, 3, 2), corner.reshape(-1, 3), 0          # every face is a triangle by now
    for island in mesh_linked_uv_islands(me):
        if len(island) > 1:
            island = np.array(island)
            k = layers(island, uv, corner)
            uv[island, :, 1] += step * k[:, None]
            moved += int((k > 0).sum())
    layer.foreach_set("uv", uv.ravel())
    return moved
