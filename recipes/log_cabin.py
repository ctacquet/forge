"""Pieces of a log cabin with a roof of split shingles, on the grid of `cabin`: this one is the wall; also window, door, corner, post, floor, slope, gables, verges and a stone chimney."""
import math

from recipes.cabin import DARK, FLOOR, GRID, INSIDE, LONG, POST, TALL, door, floor, tone, window

ROWS = 12                               # logs one over the other
LOG = .099                              # their radius: a little less than half a post
PITCH = TALL / ROWS
STEEP = .62                             # the slope
EAVE = .55                              # how far the roof goes past the walls, below
SIDE = .38                              # and at the ends
TILT = math.degrees(math.atan(STEEP))
FALL = math.hypot(1, STEEP) * (GRID + EAVE)
BARK = "86725a"
CHINK = "857b69"
SHAKE = "6f675c"

SIZE = (0.29, 2.23, 2.64)
TRIS = 5200
SURFACE = "wood"
DENSITY = 430
VARIANTS = {
    "wall_b": dict(SEED=11),                            # other logs: `s.build` takes the walls in turn
    "wall_c": dict(SEED=12),
    "window": dict(piece="window", SIZE=(0.30, 2.23, 2.63), TRIS=8500, SEED=1),
    "door": dict(piece="door", SIZE=(0.29, 2.23, 2.64), TRIS=8500, SEED=2),
    "corner": dict(piece="corner", SIZE=(0.56, 0.56, 2.64), TRIS=3000, SEED=3),
    "post": dict(piece="post", SIZE=(.196, .196, 2.64), TRIS=300),
    "floor": dict(piece="floor", SIZE=(2.44, 2.44, 0.10), TRIS=1500),
    "slope": dict(piece="slope", SIZE=(3.13, 2.44, 2.01), TRIS=5000, HANGS=True, SEED=4),
    "slope_b": dict(piece="slope", SIZE=(3.13, 2.44, 2.01), TRIS=5000, HANGS=True, SEED=13),      # other shingles: taken in turn too
    "slope_c": dict(piece="slope", SIZE=(3.13, 2.44, 2.01), TRIS=5000, HANGS=True, SEED=14),
    "gable_l": dict(piece="gable", SIZE=(0.14, 2.44, 1.66), way=1, TRIS=1500, HANGS=True, SEED=5),
    "gable_r": dict(piece="gable", SIZE=(0.14, 2.44, 1.66), way=-1, TRIS=1500, HANGS=True, SEED=6),
    "verge_l": dict(piece="verge", SIZE=(3.14, 0.41, 2.04), way=1, TRIS=1500, HANGS=True, SEED=7),
    "verge_r": dict(piece="verge", SIZE=(3.13, 0.41, 2.04), way=-1, TRIS=1500, HANGS=True, SEED=8),
    "chimney": dict(piece="chimney", SIZE=(0.74, 1.28, 5.40), TRIS=20000, SEED=9, SURFACE="concrete", DENSITY=330),
}


def log(f, a, b, z, axis="y", x=0.0, calm=1.0):
    """A peeled log from a to b, never quite round nor straight, but true at its two ends where the next piece takes over. calm=0: free ends."""
    r, n = f.random, 16
    s = f.cyl(LOG, b - a, at=(x, a, z) if axis == "y" else (a, x, z), axis=axis, segs=n, name="log").grid(.32)
    p, q, k = r.uniform(0, 6.3), r.uniform(0, 6.3), 1 if axis == "y" else 0

    def bent(*v):
        t = (v[k] - a) / (b - a)
        free = math.sin(math.pi * min(1, max(0, t))) ** .5 if calm else 1
        across, up = v[1 - k] - x, v[2] - z
        swell = 1 + free * .05 * math.sin(3.1 * v[k] + p + 2 * math.atan2(up, across))
        out = [0, 0, z + up * swell + free * .005 * math.sin(2.3 * v[k] + q)]
        out[k], out[1 - k] = v[k], x + across * swell + free * .010 * math.sin(1.7 * v[k] + p)
        return tuple(out)
    return s.warp(bent)


def logs(f, hole=None):
    """A wall: logs, the mortar between them, and the stones it stands on."""
    way = [f.box(.6, hole[0], hole[2] - hole[1], at=(0, 0, hole[1]))] if hole else []
    r = f.random

    def opened(s):
        (_, _, lo), (_, _, hi) = s.box()
        return s.cut(way) if way and lo < hole[2] and hi > hole[1] else s
    f.part(opened(f.box(.084, LONG - .004, TALL - .012, name="frame")), "concrete", CHINK, wear=.3, dirt=.7, name="frame", on="ground")
    for i in range(ROWS):
        f.part(opened(log(f, -LONG / 2, LONG / 2, (i + .5) * PITCH)), "wood", tone(f, BARK, .24), photo="wood", wear=.4, dirt=.75, name="log", on="frame")
    y = -LONG / 2 + .02
    while y < LONG / 2 - .12:
        wide = min(r.uniform(.22, .46), LONG / 2 - .02 - y)
        if not (hole and hole[1] < .5 and y < hole[0] / 2 and y + wide > -hole[0] / 2):
            stone(f, wide - .015, r.uniform(.12, .17), r.uniform(.10, .17), (.10, y + wide / 2, 0), on="frame")
        y += wide
    for s in (-1, 1):
        f.joint("log end", (0, s * LONG / 2, 0), (0, s, 0))


def stone(f, wide, deep, high, at, on, axis="y", segs=2):
    """A field stone, roughly squared."""
    r = f.random
    size = (deep, wide, high) if axis == "y" else (wide, deep, high)
    s = f.box(*size, at=at, name="stone").bevel(min(size) * .17, segs)
    lean = [r.uniform(-.10, .10) for _ in range(4)]
    cx, cy, cz = at[0], at[1], at[2] + high / 2
    s.warp(lambda x, y, z: (cx + (x - cx) * (1 + lean[0] * (z - cz) / high + lean[1] * (y - cy) / wide), cy + (y - cy) * (1 + lean[2] * (z - cz) / high), z))
    f.part(s, "concrete", tone(f, r.choice(("7d776c", "8a8172", "6b675f", "857663")), .2), photo="stone", wear=.3, dirt=.6, moss=.35, name="stone", on=on)


def corner(f):
    """Two walls end here: one row in two goes on past the other, to +x and to +y. The top one stops short: it would go through the roof."""
    half, out = POST / 2, .30
    f.part(f.box(POST - .03, POST - .03, TALL - .012, name="core"), "concrete", CHINK, dirt=.7, name="core", on="ground")
    for i in range(ROWS):
        axis, z = "xy"[i % 2], (i + .5) * PITCH
        f.part(log(f, -half, half + (.04 if i == ROWS - 1 else out + (.05 if i in (4, 5) else f.random.uniform(-.17, .05))), z, axis, calm=0), "wood", tone(f, BARK, .26), photo="wood", wear=.4, dirt=.7, name="log", on="core")
        f.part(log(f, -half, half + .030, z, "yx"[i % 2], calm=0), "wood", tone(f, BARK, .16), photo="wood", dirt=.7, name="log", on="core")
    f.hull(f.box(POST, POST, TALL))


def post(f):
    f.part(f.box(POST, POST, TALL, name="post").bevel(.012, 2), "wood", DARK, photo="wood", wear=.6, dirt=.7, name="post", on="ground")
    for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
        f.joint("log end", tuple(v * POST / 2 for v in way), way, wider=True)
    f.hull(f.box(POST, POST, TALL))


def laid(f, solid):
    """What is drawn flat, x down the slope and z out of it, put where the roof is."""
    return solid.rot(0, TILT, 0).move(-GRID / 2, 0, TALL + .05 + GRID * STEEP)


def roofing(f, low, high):
    """Deck and shingles between two places along the ridge."""
    r, n, row = f.random, 12, .27
    for i in range(n):
        s = f.box(FALL / n - .004, high - low, .022, at=((i + .5) * FALL / n, (low + high) / 2, 0), name="deck")
        f.part(laid(f, s), "wood", tone(f, INSIDE), photo="wood", dirt=.5, name="deck")
    f.part(laid(f, f.box(.16, high - low, .034, at=(FALL - .08, (low + high) / 2, .0215), name="starter")), "wood", DARK, photo="wood", name="starter", on="deck")
    i, joints = 0, []
    while FALL - i * row > .40:
        end, y, before, joints = FALL + .05 - i * row, low, joints, []
        while y < high - .001:
            wide = r.uniform(.11, .25)
            wide += .045 if any(abs(y + wide - j) < .022 for j in before) else 0        # a joint over a joint is a hole down to the deck
            wide = high - y if high - y - wide < .09 else wide
            joints.append(y + wide)
            long = min(.42, end - .01)
            loose = 2.5 if r.random() < .10 else 1           # split by hand and nailed by hand: some slipped, some curled
            s = f.box(long, wide - .006, r.uniform(.016, .024), at=(-long / 2, 0, 0), name="shingle").rot(r.uniform(-.6, .6) * loose, -3.5 - r.uniform(0, .5) * loose, r.uniform(-.8, .8) * loose)
            s.move(end + r.uniform(-.045, .020) * (loose if i else 1), y + wide / 2, .0555 + r.uniform(0, .005))
            f.part(laid(f, s), "wood", tone(f, SHAKE, .17), photo="wood", wear=.4, dirt=.7, moss=.45, name="shingle")
            y += wide
        i += 1
    f.part(laid(f, f.box(.24, high - low, .024, at=(.120, (low + high) / 2, .043), name="ridge").bevel(.004, 1)), "wood", tone(f, DARK), photo="wood", wear=.6, moss=.6, name="ridge", on="shingle")


def rafter(f, y):
    f.part(laid(f, f.box(FALL - .05, .08, .14, at=(FALL / 2, y, -.139), name="rafter").bevel(.006, 1)), "wood", DARK, photo="wood", wear=.4, dirt=.5, name="rafter", on="deck")


def slope(f):
    roofing(f, -GRID / 2, GRID / 2)
    for y in (-GRID / 4, GRID / 4):
        rafter(f, y)
    f.hull(laid(f, f.box(FALL, GRID, .07, at=(FALL / 2, 0, 0))))


def verge(f, way):
    """What goes past the gable, and the board that closes it."""
    low, high = sorted((way * GRID / 2, way * (GRID / 2 + SIDE)))
    roofing(f, low, high)
    f.part(laid(f, f.box(FALL + .03, .030, .21, at=(FALL / 2 + .01, way * (GRID / 2 + SIDE + .014), -.120), name="barge").bevel(.005, 1)), "wood", tone(f, DARK), photo="wood", wear=.7, dirt=.5, name="barge", on="deck")
    f.hull(laid(f, f.box(FALL, SIDE, .07, at=(FALL / 2, (low + high) / 2, 0))))


def gable(f, way):
    """Half of the wall under the end of the roof: upright boards, a batten on each joint; highest at y = way x half a square."""
    n, wide = 9, GRID / 9
    top = lambda y: TALL + .045 + (GRID / 2 + way * y) * STEEP
    f.part(f.outline([(-GRID / 2, TALL - .03), (GRID / 2, TALL - .03), (GRID / 2, top(GRID / 2)), (-GRID / 2, top(-GRID / 2))], .05, plane="yz", name="frame"), "wood", DARK, photo="wood", name="frame")
    for i in range(n):
        a, b = -GRID / 2 + i * wide, -GRID / 2 + (i + 1) * wide
        for x in (.036, -.036):
            s = f.outline([(a + .002, TALL - .05), (b - .002, TALL - .05), (b - .002, top(b) - .004), (a + .002, top(a) - .004)], .024, at=(x, 0, 0), plane="yz", name="board")
            f.part(s, "wood", tone(f, BARK, .14), photo="wood", wear=.4, dirt=.6, name="board", on="frame")
        if i:
            s = f.outline([(a - .024, TALL - .05), (a + .024, TALL - .05), (a + .024, top(a) - .022), (a - .024, top(a) - .022)], .020, at=(.056, 0, 0), plane="yz", name="batten")
            f.part(s, "wood", tone(f, DARK), photo="wood", wear=.6, name="batten", on="board")
    f.part(f.box(.05, GRID, .15, at=(.070, 0, TALL - .10), name="beam").bevel(.006, 1), "wood", DARK, photo="wood", wear=.6, dirt=.5, name="beam", on="board")
    f.hull(f.outline([(-GRID / 2, TALL), (GRID / 2, TALL), (GRID / 2, top(GRID / 2)), (-GRID / 2, top(-GRID / 2))], .1, plane="yz"))


def chimney(f):
    """Field stones, wide at the hearth and narrow above the roof; its back to -x, against the wall."""
    r, z, top = f.random, 0.0, TALL + GRID * STEEP + .95
    half = lambda z: (.34 - .10 * min(1, max(0, (z - 1.35) / .5)), .62 - .30 * min(1, max(0, (z - 1.35) / .5)))
    for lo, hi in ((0, 1.35), (1.33, 1.45), (1.43, 1.55), (1.53, 1.65), (1.63, top)):        # in steps, each narrow enough to stay behind its stones
        dx, dy = half(hi + .12 if lo else 0)
        f.part(f.box(2 * dx - .044, 2 * dy - .044, hi - lo, at=(0, 0, lo), name="core"), "concrete", "8f8676", dirt=.6, name="core", on="ground" if not lo else "core")
    while z < top - .05:
        high = min(r.uniform(.15, .25), top - z)
        dx, dy = half(z + high / 2)
        for s in (-1, 1):
            y = -dy
            while y < dy - .02:                              # front and back
                wide = r.uniform(.18, .46)
                wide = dy - y if dy - y - wide < .14 else wide
                up, low = (r.uniform(-.045, .045) if 0 < z < top - .5 else 0 for _ in "ab")                       # no two of a row end at the same height
                stone(f, wide - .012, .17 + r.uniform(0, .03), high + .006 + up - low, (s * (dx - .085 + r.uniform(0, .014)), y + wide / 2, z + low), on="core")
                y += wide
            stone(f, 2 * dx - .33, .17 + r.uniform(0, .02), high + .006, (0, s * (dy - .085 + r.uniform(0, .014)), z), on="core", axis="x")
        z += high
    f.part(f.box(.64, .80, .07, at=(0, 0, top - .004), name="slab").bevel(.014, 2), "concrete", "7b766c", wear=.5, moss=.4, chips=.3, name="slab", on="core")
    f.part(f.cyl(.10, .24, at=(0, 0, top + .06), segs=16, name="flue"), "rust", "5a4032", wear=.5, name="flue", on="slab")
    f.hull(f.box(.68, 1.24, 1.5), f.box(.48, .64, top, at=(0, 0, 0)))


def make(f, piece="wall", way=1):
    if piece == "wall":
        logs(f)
        f.hull(f.box(2 * LOG, LONG, TALL))
    elif piece == "window":
        window(f, clad=logs, more=.045)
    elif piece == "door":
        door(f, clad=logs, more=.045)
    elif piece == "floor":
        floor(f)
    elif piece in ("gable", "verge"):
        globals()[piece](f, way)
    else:
        globals()[piece](f)
