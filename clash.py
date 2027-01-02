"""Parts of a model that go through each other while it moves, though they do not at rest: a hand in the trunk, a foot in the other leg; a piston that comes apart. Runs in Blender."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import kit as K

GRID = np.array([(i, j, 6 - i - j) for i in range(7) for j in range(7 - i)]) / 6       # places on a triangle
LOOKS = 8                       # moments of each clip
DEEP = .008                     # metres that nobody sees


def solids(kit):
    """{bone: (points, triangles, the name of the part of each triangle)} of the parts that one bone carries whole."""
    out = {}
    for p in kit.parts:
        if isinstance(p["bone"], str) and p["bone"] != "root" and p["follow"] is None:
            out.setdefault(kit.rig.index(p["bone"]), []).append((K.triangles(p["solid"]), p["name"]))
    return {b: (np.concatenate([t for t, _ in some]).reshape(-1, 3), [n for t, n in some for _ in range(len(t))]) for b, some in out.items()}


def tree(points):
    return BVHTree.FromPolygons(points.tolist(), [(i, i + 1, i + 2) for i in range(0, len(points), 3)])


def strewn(points, which):
    """Places all over the large ones of these triangles: a bar goes through a plate without any of its corners being in it."""
    some = points.reshape(-1, 3, 3)[sorted(set(which))]
    some = some[np.linalg.norm(some - np.roll(some, 1, 1), axis=2).max(1) > .02]
    return np.einsum("gc,tcx->tgx", GRID, some).reshape(-1, 3)


def depth(points, other):
    """How far the deepest of these points is inside the other shape, and which one."""
    worst, at = 0.0, 0
    for i, p in enumerate(points):
        hit, n, _, d = other.find_nearest(p)
        if hit is not None and d > worst and (Vector(p) - hit).dot(n) < 0:
            worst, at = d, i
    return worst, at


def apart(rig, own, pairs):
    """Warnings for the pistons whose rod leaves its tube. pairs: [(bone of the tube, bone of the rod)], each at its own end and looking at the other."""
    out = []
    for one, two in pairs:
        a, b = rig.index(one), rig.index(two)
        if a not in own or b not in own:
            continue
        way = np.array(rig.at[b]) - rig.at[a]
        way /= np.linalg.norm(way)
        long = ((own[a][0] - rig.at[a]) @ way).max() + ((own[b][0] - rig.at[b]) @ -way).max()
        worst = (0.0, "", 0.0)
        for clip in rig.clips.values():
            for t in np.linspace(0, 1, 25):
                places, _ = rig.world(clip, t)
                worst = max(worst, (float(np.linalg.norm(places[b] - places[a]) - long), clip.name, t * clip.seconds))
        if worst[0] > 0:
            out.append(f"clip {worst[1]}: the rod {two} leaves its tube {one} by {worst[0] * 100:.1f} cm, at {worst[2]:.2f} s: draw one of them longer")
    return out


def found(kit):
    """Warnings, the deepest first."""
    rig, own = kit.rig, solids(kit)
    bones = sorted(own)
    at = np.array(rig.at)
    kin = lambda a, b: (a, b) in rig.kin or (b, a) in rig.kin or rig.up[a] == b or rig.up[b] == a or rig.up[a] == rig.up[b] and np.linalg.norm(at[a] - at[b]) < .02
    rest = {b: tree(own[b][0]) for b in bones}
    pairs = [(a, b) for i, a in enumerate(bones) for b in bones[i + 1:] if not kin(a, b) and not rest[a].overlap(rest[b])]
    worst = {}
    for clip in rig.clips.values():
        if clip.name.startswith("death"):
            continue                                     # worked out by its weight: it lies as it can
        for k in range(LOOKS):
            t = k / LOOKS if clip.loop else k / (LOOKS - 1)
            places, turns = rig.world(clip, t)
            now = {b: (own[b][0] - at[b]) @ turns[b].T + places[b] for b in bones}
            low, high = {b: p.min(0) for b, p in now.items()}, {b: p.max(0) for b, p in now.items()}
            trees = {}
            for a, b in pairs:
                if (low[a] > high[b]).any() or (low[b] > high[a]).any():
                    continue
                for c in (a, b):
                    if c not in trees:
                        trees[c] = tree(now[c])
                crossed = trees[a].overlap(trees[b])
                if not crossed:
                    continue
                far = 0.0
                for one, two, side in ((a, b, 0), (b, a, 1)):
                    near = np.concatenate([now[one], strewn(now[one], [c[side] for c in crossed])])
                    near = near[((near > low[two]) & (near < high[two])).all(1)]
                    far = max(far, depth(np.unique(near.round(5), axis=0), trees[two])[0])
                if far > max(DEEP, worst.get((a, b), (0,))[0]):
                    i, j = crossed[0]
                    worst[a, b] = far, clip.name, t * clip.seconds, own[a][1][i], own[b][1][j]
    return apart(rig, own, rig.pistons) + [f"clip {clip}: {one} ({rig.names[a]}) goes {far * 100:.1f} cm into {two} ({rig.names[b]}), at {t:.2f} s" for (a, b), (far, clip, t, one, two) in sorted(worst.items(), key=lambda w: -w[1][0])]
