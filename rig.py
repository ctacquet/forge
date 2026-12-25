"""Bones and clips of a recipe that moves, in metres and degrees, x forward, y left, z up. No Blender needed.

At rest every bone is straight: its axes are those of the model. A bone turns about its own place (`at`) and carries its children along.
"""
import math

import numpy as np

import dmx

INCH = 39.37
RATE = 30                       # frames per second of what is written
MOST = 4                        # bones that may pull one point: s&box drops the others


class RigError(Exception):
    pass


def turned(rot):
    """3 x 3 matrix of (x, y, z) degrees: about x first, then y, then z, as Solid.rot."""
    (cx, cy, cz), (sx, sy, sz) = ([f(math.radians(a)) for a in rot] for f in (math.cos, math.sin))
    return np.array([[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz], [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], [-sy, sx * cy, cx * cy]])


def between(keys, t, ease):
    """The value at t of [(time, (x, y, z))]."""
    for (a, was), (b, then) in zip(keys, keys[1:]):
        if t <= b:
            k = min(1.0, max(0.0, (t - a) / (b - a)))
            if ease == "smooth":
                k = k * k * (3 - 2 * k)
            return tuple(p + (q - p) * k for p, q in zip(was, then))
    return tuple(keys[-1][1])


class Clip:
    def __init__(self, name, seconds, moves, loop, ease):
        self.name, self.seconds, self.moves, self.loop, self.ease = name, seconds, moves, loop, ease
        self.frames = max(2, round(seconds * RATE) + 1)

    def pose(self, t):
        """{bone: (degrees, metres)} at t, from 0 (start) to 1 (end)."""
        if callable(self.moves):
            said = self.moves(t)
            return {b: v if isinstance(v[0], (tuple, list)) else (v, (0, 0, 0)) for b, v in said.items()}
        out = {}
        for bone, keys in self.moves.items():
            keys = keys if isinstance(keys, dict) else {"rot": keys}
            out[bone] = tuple(between(keys[k], t * self.seconds, self.ease) if k in keys else (0, 0, 0) for k in ("rot", "move"))
        return out


class Rig:
    def __init__(self):
        self.names, self.up, self.at, self.tip, self.apart, self.girth = ["root"], [-1], [np.zeros(3)], [None], [False], [0.0]
        self.clips, self.graph = {}, None

    def __bool__(self):
        return len(self.names) > 1

    def index(self, name):
        if name not in self.names:
            raise RigError(f"no bone {name}: {', '.join(self.names)}")
        return self.names.index(name)

    def bone(self, name, at, parent="root", tip=None, apart=False, girth=0.0):
        """girth: the thickness of what is round it, in metres: a point within it is its own, however near another bone passes."""
        if name in self.names:
            raise RigError(f"two bones are called {name}")
        self.up.append(self.index(parent))
        self.names.append(name)
        self.at.append(np.array(at, float))
        self.tip.append(None if tip is None else np.array(tip, float))
        self.apart.append(apart)
        self.girth.append(girth)

    def clip(self, name, seconds, moves, loop=False, ease="smooth"):
        if name in self.clips:
            raise RigError(f"two clips are called {name}")
        c = Clip(name, seconds, moves, loop, ease)
        for t in (0, .5, 1):
            for bone in c.pose(t):
                self.index(bone)
        self.clips[name] = c

    def segment(self, i):
        """From where to where a bone goes: to its tip, else to its first child, else a point."""
        end = self.tip[i]
        if end is None:
            end = next((self.at[j] for j, p in enumerate(self.up) if p == i), self.at[i])
        return self.at[i], end

    def group(self, name):
        """The bone, itself or above it, that comes apart from the rest: what is hidden by another group shows when it moves."""
        i = self.index(name)
        while i and not self.apart[i]:
            i = self.up[i]
        return i

    def local(self, clip=None, t=0.0):
        """(places, turns) of each bone in its parent."""
        said = clip.pose(t) if clip else {}
        places, turns = [], []
        for i, name in enumerate(self.names):
            rot, move = said.get(name, ((0, 0, 0), (0, 0, 0)))
            places.append((self.at[i] - self.at[self.up[i]] if i else self.at[0]) + move)
            turns.append(turned(rot))
        return np.array(places), np.array(turns)

    def world(self, clip=None, t=0.0):
        places, turns = self.local(clip, t)
        for i, p in enumerate(self.up):
            if i:
                places[i], turns[i] = places[p] + turns[p] @ places[i], turns[p] @ turns[i]
        return places, turns

    def weights(self, points, owners, bones, follows=(), soft=()):
        """(bone numbers, weights), four each per point. owners: which part each point is of; bones: for each part, its bone or a list of
        them, and then the nearest ones share the point. soft: for each part, over how many metres the bones hand over to each other;
        follows: {part: another one}, which it moves with as if it grew on it."""
        n = len(points)
        index, weight = np.zeros((n, MOST), int), np.zeros((n, MOST))
        weight[:, 0] = 1
        for k, said in enumerate(bones):
            mine = owners == k
            if isinstance(said, str):
                index[mine, 0] = self.index(said)
                continue
            if not mine.any():
                continue
            some = np.array([self.index(b) for b in said])
            p, far = points[mine], []
            for i in some:
                a, b = self.segment(i)
                along = np.clip(((p - a) @ (b - a)) / max((b - a) @ (b - a), 1e-12), 0, 1)
                far.append(np.maximum(np.linalg.norm(p - a - along[:, None] * (b - a), axis=1) - self.girth[i], .02 if self.girth[i] else 0))
            far = np.array(far).T
            near = np.argsort(far, axis=1, kind="stable")[:, :MOST]
            d = np.take_along_axis(far, near, 1)
            w = (np.maximum(d[:, :1], 1e-4) / np.maximum(d, 1e-4)) ** 5       # quickly less: a leg does not pull the other one
            w[w < .02] = 0
            w /= w.sum(1, keepdims=True)
            if len(soft) and soft[k]:                    # each point takes the mean of those round it
                whole = np.zeros((len(p), len(some)))
                np.put_along_axis(whole, near, w, 1)
                mean = np.empty_like(whole)
                for i in range(0, len(p), 1000):
                    pull = np.exp(-((p[i:i + 1000, None] - p[None]) ** 2).sum(2) / (2 * (soft[k] / 2) ** 2))
                    mean[i:i + 1000] = pull @ whole / pull.sum(1, keepdims=True)
                near = np.argsort(-mean, axis=1, kind="stable")[:, :MOST]
                w = np.take_along_axis(mean, near, 1)
                w[w < .02] = 0
                w /= w.sum(1, keepdims=True)
            rows = np.flatnonzero(mine)[:, None]
            index[rows, np.arange(near.shape[1])] = some[near]
            weight[rows, np.arange(near.shape[1])] = w
        for k, other in dict(follows).items():          # as the point it is rooted at: a tuft of hair does not bend
            mine, skin = np.flatnonzero(owners == k), np.flatnonzero(owners == other)
            if len(mine) and len(skin):
                far = ((points[mine, None] - points[None, skin]) ** 2).sum(2)
                root = skin[far.min(0).argmin()]
                index[mine], weight[mine] = index[root], weight[root]
        index[weight == 0] = 0
        return index, weight

    def posed(self, points, links, clip, t):
        """Where the points are at t of a clip."""
        places, turns = self.world(clip, t)
        index, weight = links
        out = np.zeros_like(points)
        for k in range(index.shape[1]):
            b = index[:, k]
            out += weight[:, k:k + 1] * (np.einsum("nij,nj->ni", turns[b], points - np.array(self.at)[b]) + places[b])
        return out

    def problems(self, points, links):
        """(errors, warnings) of the clips."""
        errors, warnings = [], []
        low = min(0.0, points[:, 2].min())
        for c in self.clips.values():
            if c.loop:
                a, b = (self.posed(points, links, c, t) for t in (0, 1))
                gap = np.linalg.norm(a - b, axis=1).max()
                if gap > .001:
                    errors.append(f"clip {c.name} loops, but its end is {gap * 1000:.0f} mm away from its start: it will jump")
            under = min((self.posed(points, links, c, f / 12)[:, 2].min(), f) for f in range(13))
            if under[0] < low - .01:
                warnings.append(f"clip {c.name} goes {(low - under[0]) * 100:.1f} cm under the ground, {under[1] / 12:.0%} through")
        if self.clips and not self.graph:
            warnings.append("clips but no graph: nothing plays them (toggle or play)")
        return errors, warnings

    # ---- files, in inches
    def bones(self):
        return [(n, p, (self.at[i] - self.at[p] if i else self.at[0]) * INCH) for i, (n, p) in enumerate(zip(self.names, self.up))]

    def write_clip(self, path, clip):
        made = [self.local(clip, f / (clip.frames - 1)) for f in range(clip.frames)]
        turns = np.array([[dmx.quat(r) for r in turns] for _, turns in made])
        for f in range(1, len(turns)):                  # q and -q turn the same: keep the nearer one, or a bone spins between two frames
            turns[f][(turns[f] * turns[f - 1]).sum(1) < 0] *= -1
        rate = (clip.frames - 1) / clip.seconds
        dmx.animation(path, clip.name, self.bones(), np.array([p for p, _ in made]) * INCH, turns, rate)
