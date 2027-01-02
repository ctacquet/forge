"""Bones and clips of a recipe that moves, in metres and degrees, x forward, y left, z up. No Blender needed.

At rest every bone is straight: its axes are those of the model. A bone turns about its own place (`at`) and carries its children along.
"""
import math

import numpy as np

import dmx

INCH = 39.37
RATE = 30                       # frames per second of what is written
FOLLOW = {f"{a}_{s}_IK_target": f"{b}_{s}" for s in "LR" for a, b in (("hand", "hand"), ("foot", "ankle"))}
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


def glide(keys, t, hits=()):
    """The value at t of [(time, vector)], without a stop at each key and without going past any of them. hits: the times of keys where something strikes:
    it gets there at full speed, and stops dead."""
    x = [k for k, _ in keys]
    if t <= x[0] or len(x) == 1:
        return np.array(keys[0][1], float)
    if t >= x[-1]:
        return np.array(keys[-1][1], float)
    i = max(j for j in range(len(x) - 1) if x[j] <= t)
    y = np.array([v for _, v in keys], float)
    h = np.diff(x)
    d = np.diff(y, axis=0) / h[:, None]

    def slope(j):
        if j in (0, len(x) - 1):
            return np.zeros(y.shape[1])
        a, b = d[j - 1], d[j]
        w, v = 2 * h[j] + h[j - 1], h[j] + 2 * h[j - 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(a * b > 0, (w + v) / (w / a + v / b), 0)
    struck = lambda j: any(abs(x[j] - hit) < 1e-6 for hit in hits)
    m = np.zeros(y.shape[1]) if struck(i) else slope(i)
    n = 2 * d[i] if struck(i + 1) else slope(i + 1)
    if struck(i + 1):
        m = np.sign(m) * np.minimum(np.abs(m), .5 * np.abs(d[i]))
    k, m, n = (t - x[i]) / h[i], m * h[i], n * h[i]
    return (2 * k ** 3 - 3 * k ** 2 + 1) * y[i] + (k ** 3 - 2 * k ** 2 + k) * m + (3 * k ** 2 - 2 * k ** 3) * y[i + 1] + (k ** 3 - k ** 2) * n


def behind(t, late, still):
    """The time of a part that comes `late` seconds after the others. Not at the times of `still`: the start, the end and the blows, where all are together."""
    return t if late <= 0 else t - late * min(1.0, min(abs(t - s) for s in still) / (3 * late))


def struck(name, hit, keys):
    """The times of the blows of a movement, each of which must be one of its keys."""
    hits = [] if hit is None else [float(h) for h in np.atleast_1d(hit)]
    for h in hits:
        if not any(abs(h - t) < 1e-6 for t, _ in keys):
            raise RigError(f"{name}: hit={h:g} is the second of none of its keys: {', '.join(f'{t:g}' for t, _ in keys)}")
    return hits


JOLT = 30                       # degrees between two frames, when the frames around are calm
SLIP = .12                     # metres a second that a sole may slide over the ground: more is seen


class Clip:
    def __init__(self, name, seconds, moves, loop, ease):
        self.name, self.seconds, self.moves, self.loop, self.ease = name, seconds, moves, loop, ease
        self.frames = max(2, round(seconds * RATE) + 1)
        self.hits = []                                   # the seconds when a blow lands

    def pose(self, t):
        """{bone: (degrees, metres)} at t, from 0 (start) to 1 (end)."""
        if callable(self.moves):
            said = self.moves(t)
            return {b: v if isinstance(v, tuple) and np.ndim(v[0]) else (v, (0, 0, 0)) for b, v in said.items()}
        out = {}
        for bone, keys in self.moves.items():
            keys = keys if isinstance(keys, dict) else {"rot": keys}
            out[bone] = tuple(between(keys[k], t * self.seconds, self.ease) if k in keys else (0, 0, 0) for k in ("rot", "move"))
        return out


class Rig:
    def __init__(self):
        self.pistons = []                                # [(bone of the tube, bone of the rod)]
        self.paces = {}                                  # {clip: metres a second ahead and to the left} of what stands on the ground
        self.names, self.up, self.at, self.tip, self.apart, self.girth, self.reach, self.ahead = ["root"], [-1], [np.zeros(3)], [None], [False], [0.0], [None], [None]
        self.clips, self.graph, self.masks = {}, None, {}       # masks: name -> the bones that a movement played over another one takes
        self.kin = set()                                 # pairs of bones that hold on each other without one carrying the other: a piston and its two ends
        self.rest, self.unit, self.body = None, INCH, None      # a skeleton of somebody else's (person.py): how its bones are turned at rest, and its skin

    def adopt(self, names, up, at, rest, body, unit):
        """Takes the bones of a skeleton that exists instead of its own. body: (points, bone numbers, weights) of its skin, which clothes follow;
        unit: how many of its files' lengths make a metre."""
        n = len(names)
        self.names, self.up, self.at, self.tip, self.apart, self.girth, self.reach, self.ahead = list(names), list(up), list(np.array(at, float)), [None] * n, [False] * n, [0.0] * n, [None] * n, [None] * n
        self.rest, self.unit, self.body = np.array(rest, float), unit, body

    def __bool__(self):
        return len(self.names) > 1

    def index(self, name):
        if name not in self.names:
            raise RigError(f"no bone {name}: {', '.join(self.names)}")
        return self.names.index(name)

    def bone(self, name, at, parent="root", tip=None, apart=False, girth=0.0, reach=None, ahead=None):
        """girth: the thickness of what is round it, in metres: a point within it is its own, however near another bone passes.
        reach: how far it holds, in metres: past that, distance counts three times, so that a leg does not carry the belly along.
        ahead: the direction, one metre long, in which it holds: behind its joint (and a fifth of its girth), distance counts three times, so that a head that lifts does not
        push a fold into the nape."""
        if name in self.names:
            raise RigError(f"two bones are called {name}")
        self.up.append(self.index(parent))
        self.names.append(name)
        self.at.append(np.array(at, float))
        self.tip.append(None if tip is None else np.array(tip, float))
        self.apart.append(apart)
        self.girth.append(girth)
        self.reach.append(reach)
        self.ahead.append(ahead)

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
        while i > 0 and not self.apart[i]:
            i = self.up[i]
        return max(i, 0)                                 # a body may have several roots: they are one piece

    def local(self, clip=None, t=0.0):
        """(places, turns) of each bone in its parent."""
        said = clip.pose(t) if clip else {}
        places, turns = [], []
        for i, name in enumerate(self.names):
            rot, move = said.get(name, ((0, 0, 0), (0, 0, 0)))
            places.append((self.at[i] - self.at[self.up[i]] if self.up[i] >= 0 else self.at[i]) + move)
            turns.append(rot if np.ndim(rot) == 2 else turned(rot))
        return np.array(places), np.array(turns)

    def world(self, clip=None, t=0.0):
        places, turns = self.local(clip, t)
        for i, p in enumerate(self.up):
            if p >= 0:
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
            if self.body:                                # clothes: each point as the skin nearest to it
                index[mine], weight[mine] = self.as_skin(points[mine], soft[k] if len(soft) else 0)
                continue
            some = np.array([self.index(b) for b in said])
            p, far = points[mine], []
            for i in some:
                a, b = self.segment(i)
                along = np.clip(((p - a) @ (b - a)) / max((b - a) @ (b - a), 1e-12), 0, 1)
                away = np.linalg.norm(p - a - along[:, None] * (b - a), axis=1)
                if self.reach[i] is not None:
                    away += 2 * np.maximum(away - self.reach[i], 0)
                if self.ahead[i] is not None:
                    away += 2 * np.maximum((a - p) @ np.array(self.ahead[i], float) - self.girth[i] / 5, 0)
                far.append(np.maximum(away - self.girth[i], .02 if self.girth[i] else 0))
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

    def as_skin(self, points, soft):
        """The weights of the body under each point, a mean of what lies within `soft` metres past the nearest."""
        skin, bones, pulls = self.body
        index, weight = np.zeros((len(points), MOST), int), np.zeros((len(points), MOST))
        whole = np.zeros((len(skin), len(self.names)))
        np.put_along_axis(whole, bones, pulls, 1)
        for i in range(0, len(points), 500):
            far = np.sqrt(((points[i:i + 500, None] - skin[None]) ** 2).sum(2))
            past = far - far.min(1, keepdims=True)
            pull = np.exp(-(past / max(soft, .004)) ** 2 * 2) * (past < 3 * max(soft, .004))
            mean = pull @ whole / pull.sum(1, keepdims=True)
            four = np.argsort(-mean, axis=1, kind="stable")[:, :MOST]
            w = np.take_along_axis(mean, four, 1)
            w[w < .02] = 0
            index[i:i + 500], weight[i:i + 500] = four, w / w.sum(1, keepdims=True)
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
            slip = self.slip(points, links, c, low) if c.name in self.paces else 0
            if slip > SLIP:
                warnings.append(f"clip {c.name}: what stands on the ground slides {slip * 100:.0f} cm a second over it: {'its speed does not match its steps' if any(self.paces[c.name]) else 'keep the feet where they are'}")
            jolt = None if c.name.startswith("death") else self.jolt(c)      # a fall has shocks
            if jolt:
                warnings.append("clip {}: {} turns {:.0f} degrees in a single frame, at {:.2f} s: a jolt (a hand that passes too near its shoulder, or two keys too close)".format(c.name, *jolt))
        if self.clips and not self.graph:
            warnings.append("clips but no graph: nothing plays them (toggle or play)")
        return errors, warnings

    def slip(self, points, links, clip, low):
        """Metres a second that the soles slide over the ground, on average while they touch it, when it advances at the speed it is made for."""
        at, step = [self.posed(points, links, clip, f / 24) for f in range(25)], clip.seconds / 24
        far, often = 0.0, 0
        for a, b in zip(at, at[1:]):
            on = (a[:, 2] < low + .003) & (b[:, 2] < low + .003)
            if on.any():
                far, often = far + np.median(np.linalg.norm((b - a)[on, :2] + np.array(self.paces[clip.name]) * step, axis=1)), often + 1
        return far / step / often if often else 0.0

    def jolt(self, clip):
        """(bone, degrees, second) of the worst lonely jump between two frames: a quick movement has quick neighbours, a joint that flips has none."""
        turns = np.array([self.local(clip, f / (clip.frames - 1))[1] for f in range(clip.frames)])
        if len(turns) < 4:
            return None
        cos = (np.einsum("fbij,fbij->fb", turns[:-1], turns[1:]) - 1) / 2
        step = np.degrees(np.arccos(np.clip(cos, -1, 1)))
        around = np.roll(step, 1, 0), np.roll(step, -1, 0)
        if not clip.loop:
            around[0][0], around[1][-1] = 0, 0
        lonely = np.where(step > 4 * np.maximum(*around), step, 0)
        for hit in clip.hits:                            # meant to be the quickest
            lonely[max(0, math.ceil(hit * (clip.frames - 1) / clip.seconds - 1e-6) - 1)] = 0
        f, b = np.unravel_index(lonely.argmax(), lonely.shape)
        return (self.names[b], step[f, b], f / (clip.frames - 1) * clip.seconds) if lonely[f, b] > JOLT else None

    # ---- files
    def bones(self, unit=INCH):
        """[(name, parent, place in the parent, turn in the parent)]."""
        out = []
        for i, (n, p) in enumerate(zip(self.names, self.up)):
            at, turn = self.at[i] - (self.at[p] if p >= 0 else 0), dmx.STRAIGHT
            if self.rest is not None:
                back = self.rest[p].T if p >= 0 else np.eye(3)
                at, turn = back @ at, dmx.quat(back @ self.rest[i])
            out.append((n, p, at * unit, turn))
        return out

    def parts(self, clip, t):
        """(places, turns) of each bone in its parent, as files say them: turns count from how the bone is at rest."""
        if self.rest is None:
            return self.local(clip, t)
        places, turns = self.world(clip, t)
        turns = turns @ self.rest
        for target, bone in FOLLOW.items():                  # s&box brings hands and feet to these: they are where the hand is
            if target in self.names and bone in self.names:
                i, j = self.names.index(target), self.names.index(bone)
                places[i] = places[j] + turns[j] @ self.rest[j].T @ (self.at[i] - self.at[j])
                turns[i] = turns[j] @ self.rest[j].T @ self.rest[i]
        out, ways = np.empty_like(places), np.empty_like(turns)
        for i, p in enumerate(self.up):
            back = turns[p].T if p >= 0 else np.eye(3)
            out[i], ways[i] = back @ (places[i] - (places[p] if p >= 0 else 0)), back @ turns[i]
        return out, ways

    def write_clip(self, path, clip):
        made = [self.parts(clip, f / (clip.frames - 1)) for f in range(clip.frames)]
        turns = np.array([[dmx.quat(r) for r in turns] for _, turns in made])
        for f in range(1, len(turns)):                  # q and -q turn the same: keep the nearer one, or a bone spins between two frames
            turns[f][(turns[f] * turns[f - 1]).sum(1) < 0] *= -1
        rate = (clip.frames - 1) / clip.seconds
        dmx.animation(path, clip.name, self.bones(self.unit), np.array([p for p, _ in made]) * self.unit, turns, rate)
