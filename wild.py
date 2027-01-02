"""Where things grow in a scene: woods with an edge and glades, what lives in their shade, paths kept clear, and the ground that follows. No Blender needed.

Everything is a field over the country, a value for each place, read where it is needed: how deep in the wood, how much shade the crowns make,
how near a path, how steep. What grows is drawn against them, so a fern stands under trees and never on the path, without anyone placing it."""
import math
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

STEP = .5                                                    # metres between two values of a field
# how much a thing likes a place, from the shade there (0 to 1), how deep in the wood (0 outside, 1 from ten metres in), the damp (0 to 1)
# and how far from the edge of a path (metres, below 0 on it)
PLACES = {
    "any": lambda shade, deep, damp, off: np.ones_like(shade),
    "shade": lambda shade, deep, damp, off: np.clip(shade * 1.6 - .25, 0, 1) * (.35 + .65 * damp),
    "edge": lambda shade, deep, damp, off: np.exp(-((deep - .22) / .20) ** 2) * np.clip(1.5 - shade * 1.3, 0, 1),
    "open": lambda shade, deep, damp, off: np.clip(1 - shade * 2.2, 0, 1),
    "damp": lambda shade, deep, damp, off: np.clip(damp * 2 - .9, 0, 1),
    "dry": lambda shade, deep, damp, off: np.clip(1.1 - damp * 2, 0, 1),
    "path": lambda shade, deep, damp, off: smooth(1 - off / .35),                     # the one place where things lie on a path
    "verge": lambda shade, deep, damp, off: np.exp(-((off - .35) / .35) ** 2),
}


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def noise(x, y, size, seed):
    """Soft patches about `size` metres across, from 0 to 1, as many below .5 as above. x, y: metres."""
    r = np.random.default_rng(seed)
    a = r.uniform(0, 2 * math.pi, 14)
    k = 2 * math.pi / size * r.uniform(.45, 1.5, 14)
    out = sum(np.sin(x * math.cos(b) * q + y * math.sin(b) * q + p) for b, q, p in zip(a, k, r.uniform(0, 6.3, 14)))
    return .5 + .5 * np.tanh(out / 3.0)


def rounded(points, step=.5):
    """A path through the points without a corner."""
    p = np.array(points, float)
    if len(p) < 3:
        q = p
    else:
        e = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
        t = np.linspace(0, 1, 12, endpoint=False)[:, None]
        q = np.concatenate([.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(e, e[1:], e[2:], e[3:])] + [p[-1:]])
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    at = np.linspace(0, far[-1], max(2, round(far[-1] / step)))
    return np.stack([np.interp(at, far, q[:, k]) for k in (0, 1)], 1)


def away(x, y, lines):
    """Metres to the nearest of the paths."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.full(x.shape, 1e9)
    for line in lines:
        for a, b in zip(line, line[1:]):
            d = b - a
            t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
            out = np.minimum(out, np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]))
    return out


def between(field, size, x, y):
    """The value of a field, `size` metres across, at any place."""
    k = lambda v: np.clip((np.asarray(v) + size / 2) / size * (len(field) - 1), 0, len(field) - 1.001)
    u, v = k(x), k(y)
    i, j = u.astype(int), v.astype(int)
    p, q = u - i, v - j
    return (field[i, j] * (1 - q) + field[i, j + 1] * q) * (1 - p) + (field[i + 1, j] * (1 - q) + field[i + 1, j + 1] * q) * p


class Country:
    """The fields of a piece of country. height(x, y): metres; free(x, y): metres to the nearest thing that must stay clear;
    off(x, y): metres to the edge of a path."""

    def __init__(self, size, height, free, seed=1, off=None):
        self.size, self.height, self.free, self.seed, self.off = size, height, free, seed, off or (lambda x, y: np.full(np.shape(x), 1e9))
        n = round(size / STEP) + 1
        self.at = np.linspace(-size / 2, size / 2, n)
        self.x, self.y = np.meshgrid(self.at, self.at, indexing="ij")
        z = height(self.x, self.y)
        self.steep = np.hypot(*np.gradient(z, self.at[1] - self.at[0]))
        bowl = z - self._soft(z, 14)                         # lower than what is around it: water goes there
        self.damp = np.clip(.5 - bowl / (4 * bowl.std() + 1e-9) + (noise(self.x, self.y, 17, seed + 5) - .5) * .5, 0, 1)
        self.deep, self.shade = np.zeros_like(z), np.zeros_like(z)
        self.stood = np.empty((0, 3))                        # (x, y, metres kept round it) of all that is planted

    def _soft(self, a, turns):
        for _ in range(turns):
            a = np.pad(a, 1, mode="edge")
            a = (a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]) / 4
        return a

    def read(self, field, x, y):
        return between(field, self.size, x, y)

    def wooded(self, share, size, seed):
        """Draws the wood: how much of the country it covers, and how large its pieces and its glades are."""
        v = noise(self.x, self.y, size, seed) + .25 * (noise(self.x, self.y, size / 4, seed + 1) - .5)
        v += .5 * smooth((np.hypot(self.x, self.y) / (self.size / 2) - .55) / .4)            # it closes round the place
        line = np.quantile(v, 1 - share)
        slope = np.hypot(*np.gradient(v, STEP)).mean()
        return np.clip((v - line) / (slope * 10), -1, 1)     # about ten metres from the edge to the heart

    def drawn(self, r, tries, like, gap, grow=(1, 1), trodden=False):
        """Places drawn where `like` (a field, 0 to 1) is high, `gap` metres from each other and from what stands: (x, y, size). trodden: on the paths too."""
        out = []
        half = self.size / 2 - 1
        x, y = r.uniform(-half, half, (2, tries))
        keep = r.random(tries) < self.read(like, x, y)
        x, y = x[keep], y[keep]
        size = r.uniform(*grow, len(x))
        away = self.free(x, y) if trodden else np.minimum(self.free(x, y), self.off(x, y))
        keep = (away > gap * size * .5) & (self.read(self.steep, x, y) < .8)
        if len(self.stood) and len(x):                       # not in the trunk of what is already there
            for near in cKDTree(np.stack([x, y], 1)).query_ball_point(self.stood[:, :2], self.stood[:, 2] + gap * .2):
                keep[near] = False
        cell, held = max(gap * grow[1], .2), {}
        for a, b, s in zip(x[keep], y[keep], size[keep]):
            i, j = int(a // cell), int(b // cell)
            near = [p for u in (-1, 0, 1) for v in (-1, 0, 1) for p in held.get((i + u, j + v), ())]
            if any(math.hypot(a - p[0], b - p[1]) < gap * (s + p[2]) / 2 for p in near):
                continue
            held.setdefault((i, j), []).append((a, b, s))
            out.append((a, b, s))
        return np.array(out).reshape(-1, 3)

    def trees(self, gap, share, patch, grow, seed):
        """Plants the wood: (x, y, size) of each tree. gap: metres from one trunk to the next."""
        r = np.random.default_rng(seed)
        edge = self.wooded(share, patch, seed)
        self.deep = np.maximum(self.deep, np.clip(edge, 0, 1))
        like = np.clip(edge * 6 + .10, 0, 1) * (edge > -.25)        # a few stand out in front
        found = self.drawn(r, round(self.size ** 2 / gap ** 2 * 7), like, gap, (.72, 1.28))
        if len(found):
            deep = self.read(self.deep, found[:, 0], found[:, 1])
            k = (found[:, 2] - .72) / .56                           # those with the most room are the tallest; at the edge they are young
            found[:, 2] = grow[0] + (grow[1] - grow[0]) * np.clip(k * .7 + deep * .45, 0, 1)
        return found

    def stands(self, found, trunk):
        """What is planted keeps its foot to itself."""
        if len(found):
            self.stood = np.concatenate([self.stood, np.c_[found[:, :2], np.full(len(found), trunk) * found[:, 2]]])

    def crowns(self, found, radius):
        """The shade that trees make, `radius` metres round each of size 1."""
        clear = 1 - self.shade
        for a, b, s in found:
            k = radius * s
            i0, j0 = (np.searchsorted(self.at, v - 1.6 * k) for v in (a, b))
            i1, j1 = (np.searchsorted(self.at, v + 1.6 * k) for v in (a, b))
            part = slice(i0, i1), slice(j0, j1)
            clear[part] *= 1 - .8 * smooth(1.5 - np.hypot(self.x[part] - a, self.y[part] - b) / k)
        self.shade = 1 - clear

    def likes(self, where):
        return PLACES[where](self.shade, self.deep, self.damp, self.off(self.x, self.y))

    def strewn(self, per_100m2, where, gap, grow, clump, seed):
        """Places of smaller things: (x, y, size). where: a word of PLACES; clump: metres across their patches, 0 for none."""
        r = np.random.default_rng(seed)
        like = self.likes(where)
        if clump:
            like = like * smooth((noise(self.x, self.y, clump, seed + 9) - .42) / .22)
        top = like.max()
        if top <= 0:
            return np.empty((0, 3))
        tries = round(per_100m2 * self.size ** 2 / 100 / max(like.mean(), .02) * top)
        return self.drawn(r, min(tries, 400_000), like / top, gap, grow, where == "path")[:round(per_100m2 * self.size ** 2 / 100)]


def species(x, y, kinds, seed, patch=22, likes=None):
    """Which of the kinds [(name, how often)] each one is: neighbours are often alike. likes(place): how much each spot is such a place, for those that carry a third
    word, the place they ask for: elsewhere they are rare, and leave the room to the others."""
    r = np.random.default_rng(seed)
    weight = np.array([k[1] for k in kinds], float)
    liked = np.stack([w * np.exp(4.5 * (noise(x, y, patch, seed + 31 * i) - .5)) for i, w in enumerate(weight / weight.sum())], 1)
    for i, k in enumerate(kinds):
        if len(k) > 2 and likes:
            liked[:, i] *= .03 + likes(k[2])
    return (np.cumsum(liked / liked.sum(1, keepdims=True), 1) < r.random(len(x))[:, None]).sum(1).clip(0, len(kinds) - 1)


# ---- a sky that was photographed

def light(path):
    """The sun of a .hdr picture of a whole sky: dict(up, way: degrees, colour: 0 to 1, blue: how bright the sky is, clear: how much brighter the sun is, 0 to 1)."""
    data = Path(path).read_bytes()
    head, _, rest = data.partition(b"\n\n")
    if not data.startswith(b"#?") or b"32-bit_rle_rgbe" not in head:
        raise ValueError(f"{Path(path).name} is not a .hdr picture")
    line, _, rest = rest.partition(b"\n")
    h, w = int(line.split()[1]), int(line.split()[3])
    a, rows, k = np.frombuffer(rest, np.uint8), np.empty((h, 4, w), np.uint8), 0
    for y in range(h):
        if not (a[k] == 2 and a[k + 1] == 2 and int(a[k + 2]) * 256 + int(a[k + 3]) == w):
            raise ValueError(f"{Path(path).name}: a .hdr picture written in a way Forge does not read")
        k += 4
        for c in range(4):
            x = 0
            while x < w:
                n = int(a[k])
                if n > 128:
                    rows[y, c, x:x + n - 128] = a[k + 1]
                    x, k = x + n - 128, k + 2
                else:
                    rows[y, c, x:x + n] = a[k + 1:k + 1 + n]
                    x, k = x + n, k + 1 + n
    rgb = rows[:, :3].transpose(0, 2, 1) * np.exp2(rows[:, 3].astype(float) - 136)[..., None]
    bright = rgb @ (.2126, .7152, .0722)
    sky = bright[:h // 2]
    hot = sky >= max(np.quantile(sky, .9997), sky.max() * .5)
    y, x = np.nonzero(hot)
    a = (x + .5) / w * 2 * math.pi
    share = sky[hot]
    way = math.atan2((np.sin(a) * share).sum(), (np.cos(a) * share).sum())
    colour = rgb[:h // 2][sky >= np.quantile(sky, .998)].mean(0)
    return dict(up=90 - 180 * float(((y + .5) * share).sum() / share.sum()) / h, way=math.degrees(way) % 360, colour=(colour / colour.max()).tolist(),
                blue=float(np.median(sky)), clear=float(np.clip(math.log10(max(sky.max() / np.median(sky), 1)) / 3, 0, 1)))
