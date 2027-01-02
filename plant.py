"""Trees and bushes: how they branch, where their leaves hang, and the picture the leaves wear. No Blender needed.

Leaves are cards, each with a sprig of many photographed leaves (leaves/*.png, CC0) cut out in it. The wind of s&box (foliage.shader) moves a point by the colour it carries: green is how far
its branch swings, blue is when, red is how much a leaf flutters. The wood of a branch and the leaves on it carry the same green and blue, so they stay together.
"""
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from hair import unit

CELL, ROWS, COLS = 1024, 3, 3        # one sprig in the picture, in pixels; points along a card and across it
MARGIN = 20                          # empty pixels round a leaf of a photo, for its shadow
SPRIGS = 4                           # sprigs in the picture, and as many again below them, darker: for the inside of the crown
UP = np.array([0.0, 0.0, 1.0])
# how it grows. bare: where the first branch leaves the trunk; rise: degrees above level, at the bottom and at the top; round: the outline, wide at which height
HABITS = {
    "tree": dict(stems=1, bare=.24, rise=(8, 58), curl=.55, limbs=2.6, twigs=4),
    "fir": dict(stems=1, bare=.07, rise=(-14, 38), curl=.34, limbs=13, twigs=3),
    "bush": dict(stems=8, bare=.0, rise=(40, 74), curl=.15, limbs=0, twigs=7),
}
# its photo, metres from the foot of its stem to its tip, leaves of a sprig half a metre long, how much narrower than the photo
LEAVES = {"oak": ("oak", .115, 46, 1), "elm": ("elm", .10, 54, 1), "beech": ("beech", .085, 62, 1), "maple": ("maple", .15, 34, 1), "willow": ("elm", .11, 70, .36), 
          "fir": ("fir", .30, 15, 1), "pine": ("pine", .22, 22, 1)}
RINDS = {"oak": .34, "beech": .34, "pine": .34, "birch": .62}            # leaves/bark_*.jpg, and how bright each is: oak and pine photographed (CC0), beech the one of oak made smooth, birch drawn
NEEDLES = {"fir", "pine"}            # their sprigs lie flat, one after the other
OLD = {"broad": "beech", "long": "willow", "needle": "fir"}          # what recipes said before the photos
PIECE = 2.6                          # metres of trunk that share a strip of the texture: in one strip, a tall tree would have its bark stretched
LEAF = .085                          # how bright a green leaf is, from 0 to 1, in linear light: a photo taken on a light table is three times that


def outline(kind, t):
    """How wide the crown is at a height, from 0 at its foot to 1 at its top: 1 at the widest."""
    if kind == "fir":
        return (1.02 - t) ** .85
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
            branch(wander(p, out, size, 2, UP * (.2 if kind != "fir" else -.1), r, .10), min(thick * .6, .014 + size * .008), .004, lambda u: own + (1 - own) * .55 * u ** 1.3, limb["beat"], 2)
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
        lead = branch(wander(path[-1] - path[-1] * (0, 0, .02), UP, height * .13, 4, (0, 0, 0), r, .08), trunk * .11 + .004, .004, lambda t: t ** 1.5 * .4, r.uniform(), 1)
        twigs(lead, 4, width * .16, .1)
    count, lop = max(6, round(h["limbs"] * crown + 4)), r.uniform(0, 6.3)
    for i in range(count):
        t = (i + r.uniform(.1, .9)) / count
        u = t ** (.9 if kind == "tree" else .74) * .98
        at = h["bare"] + (1 - h["bare"]) * u * (1 if kind == "fir" else .97)
        p, _ = along(path, min(.985, at * height / top))
        rise = math.radians(np.interp(u, (0, 1), h["rise"]) + r.uniform(-10, 10))
        a = 2.39996 * i + r.uniform(-.45, .45)
        way = np.array([math.cos(a) * math.cos(rise), math.sin(a) * math.cos(rise), math.sin(rise)])
        reach = width / 2 * outline(kind, u) * r.uniform(.70, 1.08) * (1 + .14 * math.cos(a - lop))         # never as wide on every side
        long = max(.12, reach / max(.35 if kind == "fir" else .62, math.cos(rise)) * (.86 if kind == "tree" else .92))
        thick = np.interp(at * height / top, np.linspace(0, 1, len(stem["radii"])), stem["radii"])
        limb = branch(wander(p, way, long, 5, UP * h["curl"], r, .07 if kind == "tree" else .03), min(thick * .62, .008 + long * (.020 if kind == "tree" else .010)), .006,
                      lambda t: t ** 1.6 * min(1, .25 + long * .25), r.uniform(), 1)
        if kind == "fir":
            twigs(limb, max(2, round(h["twigs"] * min(1.4, long / 1.1))), long * .34, .18)
            continue
        for j in range(n := max(2, round(1.6 * min(2.5, long)))):    # a limb forks before it carries twigs
            t = .30 + .62 * (j + r.uniform(.2, .8)) / n
            p, way = along(limb["path"], t)
            side = unit(np.cross(way, UP)) * (-1) ** j
            swing = np.interp(t, np.linspace(0, 1, len(limb["swing"])), limb["swing"])
            size, thin = long * (.72 - .38 * t) * r.uniform(.8, 1.15), np.interp(t, np.linspace(0, 1, len(limb["radii"])), limb["radii"])
            fork = branch(wander(p, unit(way * .8 + side * r.uniform(.55, .9) + UP * r.uniform(-.1, .5)), size, 3, UP * .35, r, .09), thin * .7, .005,
                          lambda q: swing + (1 - swing) * .45 * q ** 1.4, limb["beat"], 2)
            twigs(fork, max(2, round(h["twigs"] * min(1.2, size))), size * .55, .25)
        twigs(limb, h["twigs"], long * .32, .45)
    return made


def fitted(kind, height, width, trunk, leaves, seed=1):
    """(branches, cards) of a plant that measures what was asked, its leaves included. leaves: what `hang` takes."""
    made = grow(kind, height, width, trunk, seed)
    k = 1.0
    for _ in range(8):
        for b in made:                                   # before the draw: the last k is still to be given, to the wood and the leaves alike
            b["path"] = b["path"] * k
        cards = hang(made, **leaves, seed=seed)
        p = np.concatenate([cards["points"], *(b["path"] for b in made)])
        k = np.array([*(width / np.ptp(p[:, :2], axis=0)), height / p[:, 2].max()])
        if np.abs(k - 1).max() < .004:
            break
    cards["points"], cards["roots"] = cards["points"] * k, cards["roots"] * k        # the last centimetres, which a new draw would miss again
    for b in made:
        b["path"] = b["path"] * k
    return made, cards


def laid(branches, shared=16, gap=.004, rest=.9):
    """Where the bark lies in the texture: for each branch, {length it starts at: (x, y, wide, high)}. A trunk is cut every PIECE metres, and its foot, the only part
    one sees from near, has the most of the picture; the limbs have a strip each; the twigs share a few. rest: how fine all but the foot is, lowered until the foot has the whole height."""
    parts = [(k, a, b) for k, one in enumerate(branches) for a, b in pieces(one)]
    size = []
    for k, a, b in parts:
        far, one = lengths(branches[k]["path"]), branches[k]
        fine = 1 if one["order"] == 0 and a == 0 else rest
        size.append((2 * math.pi * np.interp(np.linspace(a, b, 5), far, one["radii"]).mean() * fine, (b - a) * fine))
    own = [i for i, (k, *_) in enumerate(parts) if branches[k]["order"] < 2]
    twigs = [i for i, (k, *_) in enumerate(parts) if branches[k]["order"] == 2]
    own += twigs[:shared]

    def columns(scale):
        """The strips stacked in columns, the widest first, or None when they do not fit."""
        out, made = {}, []                                   # a column: [x, how high it is filled, how wide]
        for i in sorted(own, key=lambda i: -size[i][0]):
            w, h = size[i][0] * scale + gap, size[i][1] * scale + gap
            if h > 1:
                return None
            c = next((c for c in made if c[1] + h <= 1.0001), None)
            if c is None:
                c = [made[-1][0] + made[-1][2] if made else 0.0, 0.0, w]
                if c[0] + w > 1:
                    return None
                made.append(c)
            out[i] = c[0] + gap / 2, c[1] + gap / 2, w - gap, h - gap
            c[1] += h
        return out
    lo, hi = 0.0, 1.0 / max(s[1] for s in size)
    if rest > .4 and not columns(hi * .97):
        return laid(branches, shared, gap, rest - .1)
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if columns(mid) else (lo, mid)
    out = columns(lo)
    for k, i in enumerate(twigs):
        out.setdefault(i, out[twigs[k % shared]])
    strips = [{} for _ in branches]
    for i, (k, a, _) in enumerate(parts):
        strips[k][a] = out[i]
    return strips


def lengths(path):
    """How far along it each of its points is, in metres."""
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]


def pieces(branch):
    """[(from, to)], in metres along it: a trunk in lengths of PIECE or a little more, the rest whole."""
    long = lengths(branch["path"])[-1]
    cuts = np.linspace(0, long, max(1, int(long / PIECE)) + 1) if branch["order"] == 0 else (0.0, long)
    return list(zip(map(float, cuts), map(float, cuts[1:])))


def calm(p):
    """How much of its swing a point keeps: the game pushes points by where they are round the trunk, and two neighbours close to its middle would part."""
    return min(1.0, math.hypot(p[0], p[1]) / .6)


def wood(branches, sides=(20, 6, 3)):
    """(points, faces, texture place of each corner of each face, place in a picture of bark, wind colours) of tubes round the branches, each closed at both ends."""
    points, faces, uv, rind, wind, base = [], [], [], [], [], 0
    strips = laid(branches)
    for k, b in enumerate(branches):
        path, n, far = b["path"], sides[b["order"]], lengths(b["path"])
        if b["order"] == 0:                                          # closer rings at its foot, and one at each cut of its bark
            new = np.unique(np.r_[far[far > PIECE], np.arange(0, min(PIECE, far[-1]), .16), [c for p in pieces(b) for c in p]].round(6))
            new = new[np.r_[True, np.diff(new) > 1e-3]]
            b = dict(b, radii=np.interp(new, far, b["radii"]), swing=np.interp(new, far, b["swing"]), path=np.stack([np.interp(new, far, v) for v in path.T], 1))
            path, far = b["path"], new
        way = unit(np.gradient(path, axis=0))
        side = np.cross(way[0], UP if abs(way[0][2]) < .9 else (1.0, 0, 0))
        a = np.arange(n) * 2 * np.pi / n
        for i, (p, w) in enumerate(zip(path, way)):
            side = unit(side - w * (side @ w))
            other = np.cross(w, side)
            ring = np.outer(np.cos(a), side) + np.outer(np.sin(a), other)
            knobs = .035 * np.sin(2 * a + 1.3 * far[i] + k) + .030 * np.sin(3 * a - 2.1 * far[i]) + .022 * np.sin(5 * a + 3.7 * far[i]) + .016 * np.sin(8 * a - 6.1 * far[i])
            round_ = 1 + (knobs + .30 * math.exp(-4.5 * far[i] / max(.3, 9 * b["radii"][0])) * np.cos(5 * a + 1)) * (b["order"] == 0)        # a trunk is no pipe: roots at its foot
            points.append(p + ring * (b["radii"][i] * round_)[:, None])
            wind.append(np.tile((0, b["swing"][i] * calm(b["path"][i]), b["beat"]), (n, 1)))
        about = 2 * math.pi * b["radii"][0]
        turns = max(1, round(about / .7))                            # copies of the picture round it: a whole number, so that it joins
        tall = about / turns
        starts = sorted(strips[k])
        for i in range(len(path) - 1):
            low = max(s for s in starts if s <= far[i] + 1e-3)
            (x, y, w, h), high = strips[k][low], next((s for s in starts if s > low), far[-1])
            s = np.clip((far[i:i + 2] - low) / (high - low), 0, 1)
            for j in range(n):
                q = (j + 1) % n
                faces.append((base + i * n + j, base + i * n + q, base + (i + 1) * n + q, base + (i + 1) * n + j))
                uv += [(x + w * u / n, y + h * v) for u, v in ((j, s[0]), (j + 1, s[0]), (j + 1, s[1]), (j, s[1]))]
                rind += [(turns * u / n + k * .37, v / tall + k * .61) for u, v in ((j, far[i]), (j + 1, far[i]), (j + 1, far[i + 1]), (j, far[i + 1]))]
        faces += [tuple(range(base + n - 1, base - 1, -1)), tuple(range(base + (len(path) - 1) * n, base + len(path) * n))]
        for end, of in ((.04, starts[0]), (.96, starts[-1])):        # the two ends borrow a little of the strip
            x, y, w, h = strips[k][of]
            uv += [(x + w * (.5 + .01 * math.cos(t)), y + h * (end + .002 * math.sin(t))) for t in a]
            rind += [(.01 * math.cos(t), .01 * math.sin(t)) for t in a]
        base += len(path) * n
    return np.concatenate(points), faces, np.array(uv), np.array(rind), np.concatenate(wind)


def hang(branches, kind, size, count, seed=1, droop=.25):
    """The cards on the last branches: dict(points, uv, normals, triangles, colours, card). size: metres, the length of a sprig."""
    r, free = np.random.default_rng(seed + 100), kind not in NEEDLES
    twigs = [b for b in branches if b["order"] == 2] + [b for b in branches if b["order"] == 1]
    share = np.array([np.linalg.norm(np.diff(b["path"], axis=0), axis=1).sum() * (1 if b["order"] == 2 else .30 if free else 1.3) for b in twigs])
    many = np.maximum(1, np.floor(share / share.sum() * count + r.uniform(0, 1, len(twigs)))).astype(int)
    ends = np.concatenate([b["path"] for b in twigs])
    middle, reach = (ends.min(0) + ends.max(0)) / 2, np.ptp(ends, axis=0) / 2 + .01
    out = dict(points=[], uv=[], normals=[], triangles=[], colours=[], card=[])
    n = 0
    for b, m in zip(twigs, many):
        tuft = along(b["path"], .75)[0]
        for i in range(m):
            t = 1.0 if i == 0 else 1 - (i + r.uniform(-.4, .4)) / m * (.85 if b["order"] == 2 or not free else .6)
            t = min(1, max(.05, t))
            p, way = along(b["path"], t)
            side = unit(np.cross(way, UP) + r.normal(0, .05, 3)) * (-1) ** i
            go = unit(way * (1 if t == 1 else .55 if free else .8) + side * (0 if t == 1 else r.uniform(.5, 1.0)) + UP * r.uniform(-.25, .35) * (1 if free else .5) + r.normal(0, .14, 3))
            edge = r.random() < .25                              # some stand across the others: the crown has no side from which it is flat
            face = unit((side if edge else UP) * (.7 if free else .9) + unit((p - middle) / reach) * .9 + r.normal(0, .45, 3))
            across = unit(np.cross(go, face))
            face = np.cross(across, go)
            long = size * r.uniform(.75, 1.2) * (1 if free else min(1, .42 + .95 * (ends[:, 2].max() - p[2]) / ends[:, 2].max()))         # short ones at the tip of a fir
            wide = long * (.94 if free else .80)
            deep = np.linalg.norm((p - middle) / reach) < r.uniform(.45, .80)       # inside the crown, in the shade of the others
            u0, v0 = r.integers(SPRIGS) / SPRIGS, 0 if deep else .5
            flip = r.random() < .5
            swing = np.interp(t, np.linspace(0, 1, len(b["swing"])), b["swing"]) * calm(p)
            for k in range(ROWS):
                q = k / (ROWS - 1)
                line = p + go * long * (q * .97 - (.03 if free else .12)) - UP * droop * long * q ** 2 + face * long * .06 * math.sin(math.pi * q)
                for s in (0, -1, 1):
                    place = line + across * s * wide / 2 - face * abs(s) * wide * .10 * q         # folded along its stem
                    place[2] = max(place[2], .02 + .03 * abs(s) * q)                     # what reaches the ground lies on it
                    out["points"].append(place)
                    out["uv"].append((u0 + (.005 + .99 * (.5 + (.5 - flip) * s)) / SPRIGS, v0 + .5 * (.005 + .99 * q)))
                    out["normals"].append(unit(unit((place - middle) / reach) * .9 + unit(place - tuft + UP * .15 * size) * .45 + UP * .30 + face * .35))
                    out["colours"].append((q * .8 + .2 * abs(s) * q, swing, b["beat"], 1))
                    out["card"].append(n)
            base = n * ROWS * COLS
            for k in range(ROWS - 1):
                a, c = base + k * COLS, base + (k + 1) * COLS
                out["triangles"] += [(a + 1, a, c + 1), (a, c, c + 1), (a, a + 2, c), (a + 2, c + 2, c)]
            n += 1
    made = {k: np.array(v, int if k in ("triangles", "card") else float) for k, v in out.items()}
    made["roots"] = made["points"][::ROWS * COLS]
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

def hexed(c):
    """The other way of lin: what is too bright is cut."""
    return "".join(f"{round(255 * min(1, v) ** (1 / 2.2)):02x}" for v in c)


def lin(hexa):
    return np.array([int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]) ** 2.2


def split(strip):
    """The leaves of a picture (rows, columns, 4; 0 to 1, its first row at the bottom), side by side with nothing between them: [(colours in linear light, cover)], the foot of each in the middle of its first row."""
    on = strip[..., 3] > .5
    full = on.any(0)
    ends = np.flatnonzero(np.diff(np.r_[False, full, False].astype(int))).reshape(-1, 2)
    out = []
    for x0, x1 in ends:
        rows = np.flatnonzero(on[:, x0:x1].any(1))
        if x1 - x0 < 3 or len(rows) < 8:                                       # a speck
            continue
        a = strip[rows[0]:rows[-1] + 1, x0:x1]
        foot = np.flatnonzero((a[:max(2, len(a) // 50), :, 3] > .5).any(0)).mean()
        half = int(math.ceil(max(foot, a.shape[1] - foot))) + MARGIN
        wide = np.zeros((len(a) + 2 * MARGIN, 2 * half + 1, 4))
        wide[MARGIN:-MARGIN, half - round(foot):half - round(foot) + a.shape[1]] = a
        out.append((wide[..., :3] ** 2.2, wide[..., 3]))
    if not out:
        raise ValueError("no leaf in it: leaves side by side on a transparent background, the stem of each at the bottom")
    return out


def shadow(cover):
    """What a leaf hides of the light of those under it: softer than the leaf, a little larger and beside it."""
    n = max(2, len(cover) // 16)
    for axis in (0, 1):
        for _ in range(2):
            cover = sum(np.roll(cover, k, axis) for k in range(-n + 1, n + 1)) / (2 * n)
    return np.roll(cover, (-n // 2, n // 2), (0, 1))


def dyed(leaves, colour=None, tip=None, warm=True):
    """The leaves of a photo as bright as real ones, or of the colours asked: ([colours, cover, shadow], draw(r): what multiplies one of them, its mean colour)."""
    mean = np.mean([c[a > .5].mean(0) for c, a in leaves], axis=0)
    light = mean @ (.2126, .7152, .0722)
    if colour is None:
        low, high = mean / light * LEAF * .72, mean / light * LEAF * 1.35 * np.array((1.12, 1, .8) if warm else (.92, 1, 1.15))         # the young ones, paler, warmer on a broadleaf and bluer on a fir
    else:
        low, high = lin(colour), lin(tip or colour)
    plain = [np.dstack([np.clip(c / mean, 0, 3) ** (1.25 if warm else .85), a, shadow(a)]).astype(np.float32) for c, a in leaves]
    return plain, lambda r: (low + (high - low) * r.beta(1.3, 2.2)) * r.uniform(.82, 1.16), (low * .62 + high * .38)


class Sprig:
    """One cell of the picture, laid leaf over leaf: each tilts its own way, and shades what is under it."""

    def __init__(self, n):
        self.n = n
        self.tone, self.cover, self.lean, self.open = np.zeros((n, n, 3)), np.zeros((n, n)), np.zeros((n, n, 2)), np.ones((n, n))

    def lay(self, sheet, foot, way, long, pitch, roll, tint, narrow=1.0, shade=.42):
        """A leaf: its foot (0 to 1, y up), the way it goes, its length, how far its tip comes up and how far it turns round its stem, in radians; shade: on what is under it."""
        h, w = sheet.shape[:2]
        d, s = np.array((math.cos(way), math.sin(way))), np.array((math.sin(way), -math.cos(way)))
        a, b = long * self.n * math.cos(pitch), long * self.n * math.cos(roll) * narrow         # pixels for the height of the photo, along and across
        foot = np.array(foot) * self.n
        a, b = a * h / (h - 2 * MARGIN), b * h / (h - 2 * MARGIN)
        foot = foot - d * a * MARGIN / h
        ends = np.array([foot + d * a * u + s * b * v * w / h for u in (0, 1) for v in (-.5, .5)])
        lo, hi = np.maximum(np.floor(ends.min(0)), 0).astype(int), np.minimum(np.ceil(ends.max(0)), self.n).astype(int)
        if (hi <= lo).any():
            return
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5 - foot[0], np.arange(lo[1], hi[1]) + .5 - foot[1])
        u, v = (x * d[0] + y * d[1]) / a * h, (x * s[0] + y * s[1]) / b * h + w / 2 - .5
        part = slice(lo[1], hi[1]), slice(lo[0], hi[0])

        i, j = np.clip(np.floor(u), 0, h - 2).astype(int), np.clip(np.floor(v), 0, w - 2).astype(int)
        p, q = np.clip(u - i, 0, 1)[..., None], np.clip(v - j, 0, 1)[..., None]
        at, flat = i * w + j, sheet.reshape(-1, 5)
        seen = (flat[at] * (1 - q) + flat[at + 1] * q) * (1 - p) + (flat[at + w] * (1 - q) + flat[at + w + 1] * q) * p
        self.open[part] *= 1 - shade * seen[..., 4]
        on = seen[..., 3]
        mid = np.tanh((v - w / 2) / (w * .10))                                  # the two halves of a leaf, folded along its vein
        n = -math.sin(pitch) * d + math.sin(roll) * s
        lean = n + (mid * .30)[..., None] * s
        light = (1 + .10 * mid * math.copysign(1, roll))[..., None]
        for whole, mine in ((self.tone, seen[..., :3] * tint * light), (self.lean, lean)):
            whole[part] = whole[part] * (1 - on[..., None]) + mine * on[..., None]
        self.open[part] = self.open[part] * (1 - on) + on
        self.cover[part] += on * (1 - self.cover[part])

    def stem(self, path, thick, bark):
        path = np.array(path) * self.n
        for k, (a, b) in enumerate(zip(path, path[1:])):
            r = max(1.0, thick * self.n * (1 - .6 * k / (len(path) - 1)))
            lo, hi = np.maximum(np.minimum(a, b) - r - 2, 0).astype(int), np.minimum(np.maximum(a, b) + r + 2, self.n).astype(int)
            x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
            d = b - a
            t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
            on = np.clip(r - np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]) + .5, 0, 1)
            part = slice(lo[1], hi[1]), slice(lo[0], hi[0])
            self.tone[part] = self.tone[part] * (1 - on[..., None]) + bark * on[..., None]
            self.cover[part] += on * (1 - self.cover[part])


def spread(tone, cover):
    """The colours carried on under the holes, so that no edge shows from afar."""
    if len(cover) == 1:
        return tone / max(float(cover[0, 0]), 1e-6) * np.ones((1, 1, 1)) if cover[0, 0] > 1e-6 else tone
    n = len(cover) // 2
    half = lambda a: a.reshape(n, 2, n, 2, -1).mean((1, 3))
    weight = half(cover)[..., 0]
    far = spread(half(tone * cover[..., None]) / np.maximum(weight, 1e-6)[..., None], np.minimum(1, weight * 4)).repeat(2, 0).repeat(2, 1)
    k = np.clip(cover * 2, 0, 1)[..., None]
    return tone * k + far * (1 - k)


def sprig(kind, leaves, draw, size, seed, inner=False, n=CELL):
    """One cell: (colours in linear light, cover, which way it leans, how open to the sky). size: metres, the length of the sprig."""
    _, long, many, narrow = LEAVES[kind]
    r, s = np.random.default_rng(seed), Sprig(n)
    bark, up = lin("54432f") * r.uniform(.8, 1.2), math.pi / 2
    long = min(.50 if kind in NEEDLES else .30, long / size)
    conifer, arms = kind in NEEDLES, []

    def arm(a, way, far, bend, thick):
        t = np.linspace(0, 1, 7)
        w = way + bend * t
        arms.append((np.array(a) + np.c_[np.cumsum(np.cos(w)), np.cumsum(np.sin(w))] * (far / 7) * np.minimum(1, t * 99)[:, None] - 0, thick))
        return arms[-1][0]
    main = arm((.5, .0), up + r.uniform(-.08, .08), .84, r.uniform(-.35, .35), .0065)
    if not conifer:
        for i in range(6):                                   # long and apart: a sprig as full as a plate looks like one giant leaf from a few metres
            at, side = .05 + .14 * i + r.uniform(-.04, .04), (-1) ** i
            foot = along(np.c_[main, main[:, 0] * 0], at)[0][:2]
            arm(foot, up + side * r.uniform(.75, 1.2), (.50 - .060 * i) * r.uniform(.75, 1.12), -side * r.uniform(.0, .6), .004)
    spots = []
    total = sum(np.linalg.norm(np.diff(a, axis=0), axis=1).sum() for a, _ in arms)
    for k, (path, _) in enumerate(arms):
        far = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
        count = max(3, round((many * .56 * (size / .5) ** 1.2 if not conifer else many) * far / total * (.8 if inner else 1)))
        for i in range(count):
            t = (.10 if k == 0 else .16) + (.90 if k == 0 else .84) * (i + r.uniform(.2, .8)) / count
            p, way = along(np.c_[path, path[:, 0] * 0], min(1, t))
            way = math.atan2(way[1], way[0]) + (-1) ** i * (r.uniform(.6, .95) if conifer else r.uniform(.45, 1.15)) * (1 - .35 * t)
            spots.append((p[:2], way, long * r.uniform(.78, 1.12) * (1.15 - .55 * t if conifer else 1.08 - .25 * t)))
        spots.append((path[-1], math.atan2(*(path[-1] - path[-2])[::-1]) + r.uniform(-.2, .2), long * (.7 if conifer else 1)))
    for path, thick in arms:
        s.stem(path, thick, bark)
    for k in r.permutation(len(spots)):
        at, way, far = spots[k]
        pitch, roll = r.normal(0, .16 if conifer else .38), r.normal(0, .25 if conifer else .50)
        tip = at + np.array((math.cos(way), math.sin(way))) * far
        room = min([1.0, *((.97 - at[i]) / (tip[i] - at[i]) if tip[i] > .97 else (at[i] - .03) / (at[i] - tip[i]) if tip[i] < .03 else 1 for i in (0, 1))])        # never cut by the edge of the card
        if room < .55:
            continue
        s.lay(leaves[r.integers(len(leaves))], at, way, far * room, float(np.clip(pitch, -.9, .9)), float(np.clip(roll, -1.1, 1.1)), draw(r) * (r.uniform(.6, 1.4) if conifer else r.uniform(.62, 1.35) if r.random() > .14 else np.array((1.5, 1.45, 1.75))), narrow, .72 if conifer else .60)        # twigs of needles still told apart once the needles are too small to see
    dark = .62 if inner else 1.0
    s.open = np.clip(s.open, .25, 1)
    seen = spread(np.concatenate([s.tone, s.lean, s.open[..., None]], 2), s.cover)           # the light too: bright holes would outline each leaf from afar
    return seen[..., :3] * (.60 + .40 * seen[..., 5:]) * (.72 if inner else 1), s.cover, seen[..., 3:5], seen[..., 5] * dark


def picture(kind, strip, colour=None, tip=None, size=.5, seed=1, n=CELL):
    """What the cards wear, 0 to 255, files upside down as a texture wants: dict(color, mask, normal, ao), and its mean colour in linear light. strip: the photo of its leaves, see `split`."""
    leaves, draw, mean = dyed(split(strip), colour, tip, kind not in NEEDLES)
    with ThreadPoolExecutor(4) as pool:                       # numpy works outside the lock of Python
        cells = [list(pool.map(lambda i: sprig(kind, leaves, draw, size, seed * 10 + i + 50 * inner, bool(inner), n), range(SPRIGS))) for inner in (1, 0)]
    tone, cover, lean, open_ = (np.concatenate([np.concatenate([c[k] for c in row], 1) for row in cells], 0) for k in range(4))
    up = np.concatenate([lean * .8, np.ones((*cover.shape, 1))], 2)
    up /= np.linalg.norm(up, axis=2, keepdims=True)
    byte = lambda v: (np.clip(v[::-1], 0, 1) * 255).round().astype(np.uint8)          # the rows of a file go down, those of a texture go up
    half = lambda v: v.reshape(n, 2, n * SPRIGS // 2, 2, -1).mean((1, 3)).squeeze()
    return dict(color=byte(np.clip(tone, 0, 1) ** (1 / 2.2)), mask=byte(cover), normal=byte(half(up) * .5 + .5), ao=byte(half(open_))), mean


# ---- plants that were photographed

def surface(me, place):
    """One of them, out of Blender: dict(points, normals, uv, triangles, card: which leaf each point is of)."""
    me.calc_loop_triangles()
    n = len(me.vertices)
    co, no = np.empty(3 * n), np.empty(3 * len(me.loops))
    me.vertices.foreach_get("co", co)
    me.corner_normals.foreach_get("vector", no)
    which, corner, uv = np.empty(len(me.loops), int), np.empty(3 * len(me.loop_triangles), int), np.empty(2 * len(me.loops))
    me.loops.foreach_get("vertex_index", which)
    me.loop_triangles.foreach_get("loops", corner)
    me.uv_layers[0].data.foreach_get("uv", uv)
    each, first, back = np.unique(np.c_[which, (uv.reshape(-1, 2) * 1e5).round()], axis=0, return_index=True, return_inverse=True)
    points = co.reshape(-1, 3) @ place[:3, :3].T                       # from its own origin, which is where it comes out of the ground
    low, high = points[:, 2].min(), points[:, 2].max()
    if low > .02 * high or -low > .6 * high:                 # unless that origin is anywhere
        points = points - [*((points[:, :2].min(0) + points[:, :2].max(0)) / 2), low]
    points[:, 2] = np.maximum(points[:, 2], 0)               # leaves that hang lower than the foot lie on the ground
    tri = back.ravel()[corner].reshape(-1, 3)
    leaf = np.arange(n)                                      # the points of a leaf take the number of its lowest one
    edges = which[corner].reshape(-1, 3)
    while True:
        low = leaf[edges].min(1)
        new = leaf.copy()
        for k in range(3):
            np.minimum.at(new, edges[:, k], low)
        new = new[new]
        if (new == leaf).all():
            break
        leaf = new
    normals = no.reshape(-1, 3)[first] @ np.linalg.inv(place[:3, :3])
    return dict(points=points[which[first]], normals=unit(normals), uv=uv.reshape(-1, 2)[first], triangles=tri, card=np.unique(leaf[which[first]], return_inverse=True)[1])


def worn(ink, lean, shade, colour=None):
    """Its pictures, as `picture` gives them, and its mean colour. ink, lean, shade: (rows, columns, channels), from 0 to 1, or None."""
    byte = lambda v: (np.clip(v[::-1], 0, 1) * 255).round().astype(np.uint8)
    on = ink[..., 3] if ink.shape[2] == 4 else np.ones(ink.shape[:2])
    tone = ink[..., :3] ** 2.2
    mean = tone[on > .5].mean(0)
    if colour:
        tone, mean = tone * lin(colour) / np.maximum(mean, 1e-4), lin(colour)
    return dict(color=byte(np.clip(tone, 0, 1) ** (1 / 2.2)), mask=byte(on), normal=byte(lean[..., :3] if lean is not None else np.full((8, 8, 3), (.5, .5, 1))),
                ao=byte(shade[..., 0] if shade is not None else np.ones((8, 8)))), mean


def tuft(each, height, count=1, wide=0.0, seed=1):
    """`count` of them mixed over a tuft, as `hang` gives the leaves of a tree. The tallest measures `height`."""
    r = np.random.default_rng(seed)
    k, out, base, leaves = height / max(s["points"][:, 2].max() for s in each), [], 0, 0
    for i in range(count):
        s = each[i % len(each)]
        a, far, grow = r.uniform(0, 2 * math.pi), wide / 2 * math.sqrt((i + r.uniform(0, .9)) / count) * (count > 1), k * (r.uniform(.65, 1) if i else 1)
        turn = np.array(((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1)))
        p = s["points"] @ turn * grow
        t = np.clip(p[:, 2] / height, 0, 1)
        p = p + [math.cos(2.39996 * i) * far, math.sin(2.39996 * i) * far, 0]
        tip = np.zeros(s["card"].max() + 1, int)
        order = np.argsort(-p[:, 2])
        tip[s["card"][order]] = order                        # the lowest point of each leaf: it grows from there
        out.append(dict(points=p, normals=unit(s["normals"] @ turn * .6 + UP * .6), uv=s["uv"], triangles=s["triangles"] + base, card=s["card"] + leaves, roots=p[tip],
                        colours=np.c_[t, t ** 1.5, np.full(len(p), r.uniform()), np.ones(len(p))]))
        base, leaves = base + len(p), leaves + len(tip)
    return {w: np.concatenate([o[w] for o in out]) for w in out[0]}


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
