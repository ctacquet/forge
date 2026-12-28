"""Trees and bushes: how they branch, where their leaves hang, and the picture the leaves wear. No Blender needed.

Leaves are cards, each with a sprig of many leaves cut out in it. The wind of s&box (foliage.shader) moves a point by the colour it carries: green is how far
its branch swings, blue is when, red is how much a leaf flutters. The wood of a branch and the leaves on it carry the same green and blue, so they stay together.
"""
import math

import numpy as np

from hair import unit

CELL, ROWS = 512, 3                  # one sprig in the picture, four of them; rows of points along a card
UP = np.array([0.0, 0.0, 1.0])
# how it grows. bare: where the first branch leaves the trunk; rise: degrees above level, at the bottom and at the top; round: the outline, wide at which height
HABITS = {
    "tree": dict(stems=1, bare=.26, rise=(20, 50), curl=.30, limbs=3.0, twigs=5),
    "fir": dict(stems=1, bare=.10, rise=(-12, 28), curl=.10, limbs=8.5, twigs=3),
    "bush": dict(stems=7, bare=.0, rise=(40, 74), curl=.15, limbs=0, twigs=6),
}
LEAVES = ("broad", "long", "needle")


def outline(kind, t):
    """How wide the crown is at a height, from 0 at its foot to 1 at its top: 1 at the widest."""
    if kind == "fir":
        return 1.02 - t
    return max(.12, math.sin(math.pi * min(1, .18 + .80 * t)) ** .7)


def wander(start, way, long, steps, bend, r, shake):
    """A path that turns little by little towards `bend`."""
    p, way, out = np.array(start, float), unit(np.array(way, float)), [np.array(start, float)]
    for _ in range(steps):
        way = unit(way + np.array(bend) / steps + r.normal(0, shake, 3))
        p = p + way * long / steps
        out.append(p)
    return np.array(out)


def along(path, t):
    """(place, way) at a share of a path."""
    k = min(len(path) - 2, int(t * (len(path) - 1)))
    f = t * (len(path) - 1) - k
    return path[k] * (1 - f) + path[k + 1] * f, unit(path[k + 1] - path[k])


def grow(kind, height, width, trunk, seed=1):
    """The branches: [dict(path, radii, swing (0 to 1 at each point), beat (0 to 1), order (0 trunk, 1 limb, 2 twig))]."""
    h, r, made = HABITS[kind], np.random.default_rng(seed), []

    def branch(path, r0, r1, swing, beat, order, flare=0.0):
        t = np.linspace(0, 1, len(path))
        made.append(dict(path=path, radii=(r0 * (1 - t) + r1 * t) * (1 + flare * np.exp(-t * 14)), swing=np.asarray(swing(t), float), beat=beat, order=order))
        return made[-1]

    def twigs(limb, count, long, first=.35):
        for i in range(count):
            t = first + (1 - first) * (i + r.uniform(.2, .8)) / count
            p, way = along(limb["path"], t)
            side = unit(np.cross(way, UP)) * (-1) ** i
            out = unit(way * .75 + side * r.uniform(.6, 1) + UP * (r.uniform(-.1, .45) if kind != "fir" else r.uniform(-.15, .05)))
            own = np.interp(t, np.linspace(0, 1, len(limb["swing"])), limb["swing"])
            thick = np.interp(t, np.linspace(0, 1, len(limb["radii"])), limb["radii"])
            size = long * (1.15 - .55 * t) * r.uniform(.8, 1.2)
            branch(wander(p, out, size, 3, UP * (.2 if kind != "fir" else -.1), r, .10), min(thick * .6, .014 + size * .008), .004, lambda u: own + (1 - own) * .55 * u ** 1.3, limb["beat"], 2)
    if h["stems"] > 1:
        n = max(4, round(h["stems"] * min(2, max(.7, width / 1.2))))
        for i in range(n):
            a = 2.4 * i + r.uniform(-.3, .3)
            lean = math.sqrt((i + .5) / n)
            way = np.array([math.cos(a) * lean * width / 2, math.sin(a) * lean * width / 2, height * (1.02 - .42 * lean ** 2)])
            foot = np.array([math.cos(a), math.sin(a), 0]) * trunk * 1.2 * lean + UP * -.01
            long = np.linalg.norm(way) * .80
            stem = branch(wander(foot, unit(way * (.85, .85, 1.1)), long, 5, UP * -.10, r, .07), trunk * r.uniform(.45, .7), .006, lambda t: t ** 1.5 * .7, r.uniform(), 1)
            twigs(stem, h["twigs"], long * .42, .25)
        return made
    top = height * (.97 if kind == "fir" else .90)
    path = wander((0, 0, -.01), UP, top + .01, 10, (0, 0, 0), r, .012 if kind == "fir" else .05)
    path[:, 2] = np.linspace(-.01, top, len(path))
    stem = branch(path, trunk, trunk * .10 + .004, lambda t: 0 * t, 0.0, 0, flare=.55)
    crown = height * (1 - h["bare"])
    if kind == "tree":                                               # the leader goes on up, and carries leaves too
        lead = branch(wander(path[-1] - path[-1] * (0, 0, .02), UP, height * .10, 4, (0, 0, 0), r, .08), trunk * .11 + .004, .004, lambda t: t ** 1.5 * .4, r.uniform(), 1)
        twigs(lead, 4, width * .16, .1)
    count = max(6, round(h["limbs"] * crown + 4))
    for i in range(count):
        t = (i + r.uniform(.1, .9)) / count
        u = t ** (.9 if kind == "tree" else 1.1) * .97
        at = h["bare"] + (1 - h["bare"]) * u * (1 if kind == "fir" else .97)
        p, _ = along(path, min(.985, at * height / top))
        rise = math.radians(np.interp(u, (0, 1), h["rise"]) + r.uniform(-8, 8))
        a = 2.39996 * i + r.uniform(-.3, .3)
        way = np.array([math.cos(a) * math.cos(rise), math.sin(a) * math.cos(rise), math.sin(rise)])
        reach = width / 2 * outline(kind, u) * r.uniform(.82, 1.05)
        long = max(.12, reach / max(.35, math.cos(rise)) * (.86 if kind == "tree" else .92))
        thick = np.interp(at * height / top, np.linspace(0, 1, len(stem["radii"])), stem["radii"])
        limb = branch(wander(p, way, long, 5, UP * h["curl"], r, .07 if kind == "tree" else .03), min(thick * .62, .008 + long * (.020 if kind == "tree" else .010)), .006,
                      lambda t: t ** 1.6 * min(1, .25 + long * .25), r.uniform(), 1)
        n = max(2, round(h["twigs"] * min(1.4, long / 1.1)))
        twigs(limb, n, long * (.45 if kind == "tree" else .34), .30 if kind == "tree" else .18)
    return made


def fitted(kind, height, width, trunk, leaves, seed=1):
    """(branches, cards) of a plant that measures what was asked, its leaves included. leaves: what `hang` takes."""
    made = grow(kind, height, width, trunk, seed)
    k = 1.0
    for _ in range(8):
        for b in made:                                   # before the draw: the last k is still to be given, to the wood and the leaves alike
            b["path"] = b["path"] * k
        cards = hang(made, **leaves, seed=seed)
        p = cards["points"]
        k = np.array([*(width / np.ptp(p[:, :2], axis=0)), height / p[:, 2].max()])
        if np.abs(k - 1).max() < .004:
            break
    cards["points"], cards["roots"] = cards["points"] * k, cards["roots"] * k        # the last centimetres, which a new draw would miss again
    for b in made:
        b["path"] = b["path"] * k
    return made, cards


def laid(branches, shared=16, gap=.004):
    """Where the bark of each branch lies in the texture: (x, y, wide, high). The trunk and the limbs have a strip each; the twigs share a few."""
    size = [(2 * math.pi * b["radii"].mean(), np.linalg.norm(np.diff(b["path"], axis=0), axis=1).sum()) for b in branches]
    own = [i for i, b in enumerate(branches) if b["order"] < 2]
    twigs = [i for i, b in enumerate(branches) if b["order"] == 2]
    own += twigs[:shared]

    def columns(scale):
        """The strips stacked in columns, the widest first, or None when they do not fit."""
        out, made = {}, []                                   # a column: [x, how high it is filled, how wide]
        for i in sorted(own, key=lambda i: -size[i][0]):
            w, h = size[i][0] * scale + gap, min(1.0, size[i][1] * scale + gap)
            c = next((c for c in made if c[1] + h <= 1.0001), None)
            if c is None:
                c = [made[-1][0] + made[-1][2] if made else 0.0, 0.0, w]
                if c[0] + w > 1:
                    return None
                made.append(c)
            out[i] = c[0] + gap / 2, c[1] + gap / 2, w - gap, h - gap
            c[1] += h
        return out
    lo, hi = 0.0, 50.0 / max(s[1] for s in size)
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if columns(mid) else (lo, mid)
    out = columns(lo)
    for k, i in enumerate(twigs):
        out.setdefault(i, out[twigs[k % shared]])
    return out


def calm(p):
    """How much of its swing a point keeps: the game pushes points by where they are round the trunk, and two neighbours close to its middle would part."""
    return min(1.0, math.hypot(p[0], p[1]) / .6)


def wood(branches, sides=(10, 6, 3)):
    """(points, faces, texture place of each corner of each face, grain: a place in the bark that runs along each branch, wind colours) of tubes round the branches, each closed at both ends."""
    points, faces, uv, grain, wind, base = [], [], [], [], [], 0
    strips = laid(branches)
    for k, b in enumerate(branches):
        path, n = b["path"], sides[b["order"]]
        way = unit(np.gradient(path, axis=0))
        side = np.cross(way[0], UP if abs(way[0][2]) < .9 else (1.0, 0, 0))
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        a = np.arange(n) * 2 * np.pi / n
        for i, (p, w) in enumerate(zip(path, way)):
            side = unit(side - w * (side @ w))
            other = np.cross(w, side)
            ring = np.outer(np.cos(a), side) + np.outer(np.sin(a), other)
            points.append(p + ring * b["radii"][i])
            scale = max(.35, min(1.0, b["radii"][0] / .06))              # finer cracks on a thin branch
            grain.append(np.c_[np.full(n, far[i] / (.16 * scale)), np.c_[np.cos(a), np.sin(a)] * b["radii"][i] / (.035 * scale)] + k * 7.3)
            wind.append(np.tile((0, b["swing"][i] * calm(b["path"][i]), b["beat"]), (n, 1)))
        for i in range(len(path) - 1):
            for j in range(n):
                q = (j + 1) % n
                faces.append((base + i * n + j, base + i * n + q, base + (i + 1) * n + q, base + (i + 1) * n + j))
                (x, y, w, h), s = strips[k], far / far[-1]
                uv += [(x + w * u / n, y + h * v) for u, v in ((j, s[i]), (j + 1, s[i]), (j + 1, s[i + 1]), (j, s[i + 1]))]
        faces += [tuple(range(base + n - 1, base - 1, -1)), tuple(range(base + (len(path) - 1) * n, base + len(path) * n))]
        for end in (.04, .96):                                       # the two ends borrow a little of the strip
            uv += [(x + w * (.5 + .3 * math.cos(t)), y + h * (end + .03 * math.sin(t))) for t in a]
        base += len(path) * n
    return np.concatenate(points), faces, np.array(uv), np.concatenate(grain), np.concatenate(wind)


def hang(branches, kind, size, count, seed=1, droop=.25):
    """The cards on the last branches: dict(points, uv, normals, triangles, colours, card). size: metres, the length of a sprig."""
    r = np.random.default_rng(seed + 100)
    twigs = [b for b in branches if b["order"] == 2] + [b for b in branches if b["order"] == 1]
    share = np.array([np.linalg.norm(np.diff(b["path"], axis=0), axis=1).sum() * (1 if b["order"] == 2 else .35 if kind != "needle" else .6) for b in twigs])
    many = np.maximum(1, np.floor(share / share.sum() * count + r.uniform(0, 1, len(twigs)))).astype(int)
    ends = np.concatenate([b["path"] for b in twigs])
    middle, reach = (ends.min(0) + ends.max(0)) / 2, np.ptp(ends, axis=0) / 2 + .01
    out = dict(points=[], uv=[], normals=[], triangles=[], colours=[], card=[])
    n = 0
    for b, m in zip(twigs, many):
        for i in range(m):
            t = 1.0 if i == 0 else 1 - (i + r.uniform(-.4, .4)) / m * (.85 if b["order"] == 2 else .6)
            t = min(1, max(.05, t))
            p, way = along(b["path"], t)
            side = unit(np.cross(way, UP) + r.normal(0, .05, 3)) * (-1) ** i
            free = kind != "needle"
            go = unit(way * (1 if t == 1 or not free else .55) + side * (0 if t == 1 else r.uniform(.5, 1.0)) + UP * r.uniform(-.25, .35) * free + r.normal(0, .12, 3))
            face = unit(UP * (.7 if free else 1.0) + unit((p - middle) / reach) * .9 + r.normal(0, .45, 3))
            across = unit(np.cross(go, face))
            face = np.cross(across, go)
            long = size * r.uniform(.75, 1.2)
            wide = long * (.86 if free else .74)
            u0, v0 = (n % 4 % 2) / 2, (n % 4 // 2) / 2
            flip = r.random() < .5
            swing = np.interp(t, np.linspace(0, 1, len(b["swing"])), b["swing"]) * calm(p)
            for k in range(ROWS):
                q = k / (ROWS - 1)
                line = p + go * long * (q * .97 - .03) - UP * droop * long * q ** 2 + face * long * .06 * math.sin(math.pi * q)
                for s in (-1, 1):
                    place = line + across * s * wide / 2
                    out["points"].append(place)
                    out["uv"].append((u0 + .5 * (.01 + .98 * ((s > 0) ^ flip)), v0 + .5 * (.01 + .98 * q)))
                    out["normals"].append(unit(unit((place - middle) / reach) * 1.0 + UP * .35 + face * .35))
                    out["colours"].append((q * .8 + .2 * abs(s) * q, swing, b["beat"], 1))
                    out["card"].append(n)
            base = n * ROWS * 2
            out["triangles"] += [(base + 2 * k + a, base + 2 * k + c, base + 2 * k + d) for k in range(ROWS - 1) for a, c, d in ((0, 1, 2), (1, 3, 2))]
            n += 1
    made = {k: np.array(v, int if k in ("triangles", "card") else float) for k, v in out.items()}
    made["roots"] = made["points"].reshape(-1, ROWS * 2, 3)[:, :2].mean(1)
    return made


def fewer(leaves, one, larger):
    """The same with one card in so many, larger: for a plant seen from afar."""
    keep = leaves["card"] % one == 0
    number = np.cumsum(keep) - 1
    root = leaves["roots"][leaves["card"]]
    out = {k: leaves[k][keep] for k in ("uv", "normals", "colours", "card")}
    out["points"] = (root + (leaves["points"] - root) * larger)[keep]
    t = leaves["triangles"]
    out["triangles"] = number[t[keep[t[:, 0]]]]
    return out


# ---- the picture

def lin(hexa):
    return np.array([int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]) ** 2.2


class Sprig:
    """One cell of the picture, painted leaf over leaf, twice as fine as it is kept."""

    def __init__(self, r):
        self.n, self.r = CELL * 2, r
        self.tone, self.cover = np.zeros((self.n, self.n, 3)), np.zeros((self.n, self.n))

    def paint(self, foot, tip, half, shade):
        """A shape along a line from foot to tip (0 to 1, y up). half(u): its half width; shade(u, v): its colour, v from -1 to 1 across."""
        a, b = np.array(foot) * self.n, np.array(tip) * self.n
        long = np.linalg.norm(b - a)
        most = max(half(u / 8) for u in range(9)) * self.n + 2
        lo = np.maximum(np.floor(np.minimum(a, b) - most), 0).astype(int)
        hi = np.minimum(np.ceil(np.maximum(a, b) + most), self.n).astype(int)
        if (hi <= lo).any() or long < 1:
            return
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        d = (b - a) / long
        u, v = ((x - a[0]) * d[0] + (y - a[1]) * d[1]) / long, (y - a[1]) * d[0] - (x - a[0]) * d[1]
        w = half(np.clip(u, 0, 1)) * self.n
        on = (u >= 0) & (u <= 1) & (np.abs(v) <= w)
        part = (slice(lo[1], hi[1]), slice(lo[0], hi[0]))
        self.tone[part][on] = shade(u[on], v[on] / np.maximum(w[on], 1e-6))
        self.cover[part][on] = 1


def sprig(kind, colour, tip, seed):
    r = np.random.default_rng(seed)
    s, green, pale, bark = Sprig(r), lin(colour), lin(tip), lin("5a4732")

    def stem(a, b, w):
        s.paint(a, b, lambda u: w * (1.1 - .6 * u), lambda u, v: bark * (1.1 - .5 * np.abs(v))[:, None])

    def leaf(foot, way, long, wide, point=1.0):
        mine = (green * (1 - (k := r.uniform(0, .75))) + pale * k) * r.uniform(.72, 1.18)

        def half(u):
            return wide * long * np.sin(np.pi * np.clip(u, 0, 1) ** (.72 * point)) ** .85

        def shade(u, v):
            vein = np.exp(-(v / .07) ** 2) * .35 + np.exp(-((np.mod(u * 7 - np.abs(v) * 1.3, 1) - .5) / .13) ** 2) * .12
            light = .86 + .16 * np.sign(v) * np.minimum(1, np.abs(v) * 4) + vein - .22 * np.abs(v) ** 4 - .15 * (1 - u)
            return mine * light[:, None]
        s.paint(foot, np.array(foot) + np.array([math.cos(way), math.sin(way)]) * long, half, shade)
    up = math.pi / 2
    if kind == "needle":
        def comb(a, b, long):
            a, b = np.array(a), np.array(b)
            way = math.atan2(*(b - a)[::-1])
            for i in range(n := round(np.linalg.norm(b - a) * 95)):
                at = a + (b - a) * (i + .5) / n
                for side in (-1, 1):
                    w = way + side * r.uniform(.65, 1.0)
                    tone = (green * (1 - (k := r.uniform(0, .8))) + pale * k) * r.uniform(.65, 1.2)
                    s.paint(at, at + np.array([math.cos(w), math.sin(w)]) * long * r.uniform(.8, 1.15) * (1.1 - .45 * i / n), lambda u: .0042 * (1.05 - .7 * u),
                            lambda u, v, t=tone: t * (1 - .35 * np.abs(v))[:, None])
            stem(a, b, .005)
        for side in (-1, 1):
            for i in range(6):
                y = .08 + i * .125 + r.uniform(-.02, .02) + side * .02
                long = (.40 - .045 * i) * r.uniform(.9, 1.08)
                w = up - side * r.uniform(.75, .95)
                comb((.5, y), (.5 + math.cos(w) * long, min(.97, y + math.sin(w) * long)), .075)
        comb((.5, 0), (.5, .92), .08)
    else:
        many, long, wide, point = (13, .235, .30, 1.0) if kind == "broad" else (22, .27, .105, .9)
        arms = [((.5, 0), (.5 + r.uniform(-.04, .04), .80), .0085)]
        for side in (-1, 1):
            for k in range(2):
                y = .16 + .26 * k + r.uniform(-.03, .05)
                arms.append(((.5, y), (.5 + side * r.uniform(.24, .32), y + r.uniform(.20, .30)), .005))
        for a, b, w in arms:
            stem(a, b, w)
        spots = []
        for a, b, w in arms:
            a, b = np.array(a), np.array(b)
            way, n = math.atan2(*(b - a)[::-1]), max(4, round(many * np.linalg.norm(b - a) / .8))
            for i in range(n):
                t = .12 + .88 * (i + .5) / n
                spots.append((a + (b - a) * t, way + (-1) ** i * r.uniform(.5, 1.1), long * r.uniform(.78, 1.1) * (1.1 - .3 * t)))
            spots.append((b, way + r.uniform(-.2, .2), long))
        for k in r.permutation(len(spots)):
            at, way, size = spots[k]
            end = at + np.array([math.cos(way), math.sin(way)]) * size
            size *= min(1, *((.985 - at[i]) / max(end[i] - at[i], 1e-6) if end[i] > .985 else (at[i] - .015) / max(at[i] - end[i], 1e-6) if end[i] < .015 else 1 for i in (0, 1)))
            if size > .05:
                leaf(at, way, size, wide, point)
    small = lambda a: a.reshape(CELL, 2, CELL, 2, -1).mean((1, 3))
    cover = small(s.cover)[..., 0]
    tone = small(s.tone * s.cover[..., None]) / np.maximum(cover, 1e-6)[..., None]
    mean = tone[cover > .5].mean(0)
    return np.where(cover[..., None] > .02, tone, mean), cover             # no black behind the leaves: it would show at their edges from afar


def picture(kind, colour, tip, seed=1):
    """The four sprigs, 0 to 255, their cover as a fourth channel."""
    cells = [sprig(kind, colour, tip, seed * 10 + i) for i in range(4)]
    whole = [np.concatenate([np.clip(t, 0, 1) ** (1 / 2.2), c[..., None]], 2) for t, c in cells]
    out = np.concatenate([np.concatenate(whole[:2], 1), np.concatenate(whole[2:], 1)], 0)
    return (out[::-1] * 255).round().astype(np.uint8)                       # the rows of a file go down, those of a texture go up


# ---- the wind

# The wind of s&box is a setting of the engine, r_world_wind_strength: 40, which the shader gets as 0.4, too weak for the 0 to 1 its editor offers here.
# So the leaves (EDGE) and the branches (BRANCH) go further: about 1 cm at 40, and a branch sweeps 5 cm in a gale of 150.
EDGE, BRANCH = 3.0, 4.0


def sway(height):
    """How hard the whole plant leans (g_flSwayStrength): its top swings about 1 % of its height each way in the wind s&box has by itself."""
    return round(min(25.0, max(1.0, math.sqrt(height * .010 * 39.37 / 1.5) / (height * 39.37 * 1e-4))), 2)


def blown(points, normals, colours, time, wind=(.4, 0, 0), strength=1.0, speed=1.0, edge=(1.0, EDGE), branch=(.5, BRANCH)):
    """Where foliage.shader puts points (inches) at a time: to check here what the game will do. edge, branch: (frequency, amplitude)."""
    p, wind = np.array(points, float), np.array(wind, float)
    force = np.linalg.norm(wind)
    bend = (p[:, 2] * strength * 1e-4) ** 2
    p[:, :2] += np.outer(bend * (force + math.sin(time * speed) + math.sin(time * speed * .7) * .5), wind[:2] / force)
    red, green, beat = colours[:, 0], colours[:, 1], colours[:, 2]
    phase = np.stack([np.fmod((p * (2 * beat)[:, None]).sum(1), 50000), np.fmod(beat, 50000)], 1)
    w = np.stack([(time * f + phase[:, i])[:, None] * np.array(q) for i, (f, q) in enumerate(((edge[0], (1.975, .793)), (branch[0], (.375, .193))))], 1) % 1 * 2 - 1
    w = np.abs((w + .5) % 1 * 2 - 1)
    w = (w * w * (3 - 2 * w)).sum(2)
    calm = min(1, force * .2)
    flat = np.c_[p[:, :2], np.zeros(len(p))] + .001
    turn = (1 - np.abs((flat / np.linalg.norm(flat, axis=1)[:, None]) @ (wind / force))) ** 2
    p += (w[:, 0] * red * edge[1] * calm)[:, None] * normals
    p += np.outer(w[:, 1] * green * branch[1] * calm, UP)
    return p + np.outer(w[:, 1] * green * branch[1] * turn * calm, wind)
