"""Pieces of a wooden cabin that fit on a grid: this one is the wall; also window, door, post, floor, roof, rim and cap."""
U = .0254                   # one unit of the editor: the pieces fall on its grid
GRID = 96 * U               # from one post to the next
POST = 8 * U
TALL = 104 * U
FLOOR = 4 * U               # the top of the floor: walls and posts go down to the ground beside it
LONG = GRID - POST          # a wall goes from the face of a post to the face of the next
CAP = .165                  # half the block over a post

SIZE = (.128, LONG, TALL)
TRIS = 3500
SURFACE = "wood"
DENSITY = 420
VARIANTS = {
    "window": dict(piece="window", SIZE=(.199, LONG, TALL), CLOSE=[(.05, -.30, 1.50, .55), (-.05, .3, 1.0, .5)], TRIS=5000, SEED=1),
    "door": dict(piece="door", SIZE=(.170, LONG, TALL), CLOSE=[(.06, .30, 1.2, .5), (.06, -.4, 2.0, .5)], TRIS=5000, SEED=2),
    "post": dict(piece="post", SIZE=(POST, POST, TALL), TRIS=200),
    "floor": dict(piece="floor", SIZE=(GRID, GRID, FLOOR), TRIS=1500),
    "roof": dict(piece="roof", SIZE=(GRID, GRID, .182), TRIS=1500, HANGS=True),
    "rim": dict(piece="rim", SIZE=(.185, GRID - 2 * CAP, .185), TRIS=500, HANGS=True),
    "cap": dict(piece="cap", SIZE=(2 * CAP, 2 * CAP, .236), TRIS=300, HANGS=True),
}

CORE = .034                 # half the frame inside a wall, x from -CORE to CORE; the outside of the cabin is +x
OUTSIDE = "7d7263"          # colours
INSIDE = "94754f"
DARK = "5b4a38"


def tone(f, colour, much=.10):
    """The same colour, a little lighter or darker: no two boards are alike."""
    k = 1 + f.random.uniform(-much, much)
    return "".join(f"{min(255, round(int(colour[i:i + 2], 16) * k)):02x}" for i in (0, 2, 4))


def clad(f, hole=None):
    """The frame and the boards of a wall; hole: (width, bottom, top) of an opening in its middle."""
    r, n, m = f.random, 15, 12
    way = [f.box(.5, hole[0], hole[2] - hole[1], at=(0, 0, hole[1]))] if hole else []

    def opened(s):
        (_, _, lo), (_, _, hi) = s.box()
        return s.cut(way) if way and lo < hole[2] and hi > hole[1] else s
    f.part(opened(f.box(2 * CORE, LONG - .003, TALL - .002, name="frame")), "wood", DARK, photo="wood", wear=.1, name="frame", on="ground")
    high = TALL / n
    for i in range(n):                                       # outside: each board covers the top of the one below
        z, top, back, low = i * high, (i + 1) * high - .001, CORE - .002, CORE + .029 + r.uniform(0, .001)
        lip = [(CORE + .0135, z), (CORE + .0135, z - .012), (low, z - .012)] if i else [(low, z)]
        board = f.outline([(back, z), *lip, (CORE + .0128, top), (back, top)], LONG, plane="xz", name="siding").bevel(.0015, 1)
        f.part(opened(board), "wood", tone(f, OUTSIDE), photo="wood", wear=.6, dirt=.6, name="siding", on="frame")
    wide = LONG / m
    for i in range(m):                                       # inside: upright boards
        y = -LONG / 2 + (i + .5) * wide
        s = f.box(.018, wide - .002, TALL, at=(-CORE - .008 - r.uniform(0, .001), y, 0), name="lining").bevel(.002, 1)
        a = wide / 2 + .001
        if hole and abs(y) - a < hole[0] / 2:
            s = opened(s)
        f.part(s.warp(lambda x, yy, z, y=y: (x, y + max(-a, min(a, yy - y)), z)) if i in (0, m - 1) else s, "wood", tone(f, INSIDE), photo="wood", wear=.35, dirt=.4, name="lining", on="frame")
    for s in ([-1, 1] if hole and hole[1] < .5 else [0]):
        side = (LONG - hole[0] - .22) / 2 if s else LONG
        f.part(f.box(.016, side, .12, at=(-CORE - .024, s * (LONG - side) / 2, FLOOR - .01), name="skirting").bevel(.003, 1), "wood", DARK, photo="wood", wear=.5, dust=.6, name="skirting", on="lining")
    for s in (-1, 1):
        f.joint("wall end", (0, s * LONG / 2, 0), (0, s, 0))


def cased(f, wide, low, high, bottom=True, more=0.0):
    """The boards round an opening, on both faces, and those that line it. more: metres that each face stands further out, in a thicker wall."""
    paint = dict(look="wood", colour="b3a888", wear=.8, dirt=.6)
    deep, mid = .118 + 2 * more, .005
    for s in (-1, 1):
        f.part(f.box(deep, .024, high - low, at=(mid, s * (wide / 2 - .012), low), name="jamb").bevel(.002, 1), **paint, on="frame")
        for x in (CORE + .034 + more, -CORE - .024 - more):
            f.part(f.box(.022, .10, high - low + (.0 if bottom else -.004), at=(x, s * (wide / 2 + .035), low), name="casing").bevel(.003, 1), **paint, on="jamb")
    f.part(f.box(deep, wide - .046, .024, at=(mid, 0, high - .024), name="head").bevel(.002, 1), **paint, on="jamb")
    for x in (CORE + .036 + more, -CORE - .026 - more):
        f.part(f.box(.026, wide + .21, .11, at=(x, 0, high - .012), name="lintel").bevel(.003, 1), **paint, on="casing")
    return paint


def window(f, clad=clad, more=0.0):
    wide, low, high = 1.00, .98, 2.02
    clad(f, (wide, low, high))
    paint = cased(f, wide, low, high, more=more)
    f.part(f.box(.176 + 2 * more, wide + .26, .034, at=(.040, 0, low - .022), name="sill").bevel(.005), **paint, dust=.7, moss=.25, name="sill", on="frame")
    w, h, z = wide - .05, high - low - .038, low + .013
    for s in (-1, 1):
        f.part(f.box(.036, .05, h, at=(0, s * (w / 2 - .025), z), name="stile").bevel(.003, 1), **paint, name="stile", on="sill")
        f.part(f.box(.034, w - .09, .05, at=(0, 0, z + (h - .05 if s > 0 else 0)), name="rail").bevel(.003, 1), **paint, name="rail", on="stile")
    f.part(f.box(.030, .022, h - .09, at=(0, 0, z + .045), name="bar").bevel(.003, 1), **paint, name="bar", on="rail")
    f.part(f.box(.028, w - .09, .022, at=(0, 0, z + h / 2 - .011), name="bar").bevel(.003, 1), **paint, name="bar", on="stile")
    f.part(f.box(.005, w - .08, h - .08, at=(0, 0, z + .04), name="pane"), "glass", "a9b8ae", dirt=.55, name="pane", on="rail")
    f.hull(f.box(.12, LONG, TALL))


def door(f, clad=clad, more=0.0):
    wide, low, high = 1.02, FLOOR + .004, 2.36         # s&box lifts a player 46 cm to climb a step: less than 2.32 and the head stops them
    clad(f, (wide, low, high))
    paint = cased(f, wide, low, high, bottom=False, more=more)
    f.part(f.box(.150 + 2 * more, wide - .046, .022, at=(.015, 0, low - .002), name="threshold").bevel(.003, 1), "wood", DARK, photo="wood", wear=.9, name="threshold", on="frame")
    free = wide - .048 - .008                                # between the jambs, 4 mm of play on each side
    z, tall, x = low + .027, high - low - .056, .036
    hinge = (x + .026, free / 2 + .002, z)
    f.bone("leaf", hinge, apart=True)
    leaf, iron = dict(bone="leaf"), dict(look="steel", colour="3a3a3a", rust=.45, wear=.5)
    n = 5
    for i in range(n):
        y = -free / 2 + (i + .5) * free / n
        f.part(f.box(.028, free / n - .003, tall, at=(x, y, z), name="plank").bevel(.003, 1), "wood", tone(f, "6f7a6a"), photo="wood", wear=.8, dirt=.5, name="plank", **leaf)
    for h in (.18, tall - .30):
        f.part(f.box(.024, free - .06, .12, at=(x - .025, 0, z + h), name="ledge").bevel(.004, 1), "wood", tone(f, "6f7a6a"), photo="wood", wear=.7, name="ledge", on="plank", **leaf)
        f.part(f.box(.006, .52, .042, at=(x + .016, free / 2 - .262, z + h + .04), name="strap").bevel(.0015, 1), **iron, name="strap", on="plank", **leaf)
        for k in range(4):
            f.part(f.cyl(.009, .006, at=(x + .017, free / 2 - .08 - k * .13, z + h + .061), axis="x", r2=.005, segs=10, name="nail"), **iron, name="nail", on="strap", **leaf)
        f.part(f.cyl(.010, .075, at=(hinge[0], hinge[1], z + h + .024), segs=12, name="hinge"), **iron, name="hinge", on="strap", **leaf)
    grip = [(x + .013, -free / 2 + .09, z + .88), (x + .055, -free / 2 + .09, z + .90), (x + .055, -free / 2 + .09, z + 1.06), (x + .013, -free / 2 + .09, z + 1.08)]
    f.part(f.tube(grip, .009, 10, bend=.03, name="handle"), **iron, name="handle", on="plank", **leaf)
    f.part(f.tube([(-p[0] + 2 * x - .002, p[1], p[2]) for p in grip], .009, 10, bend=.03, name="handle"), **iron, name="handle", on="plank", **leaf)
    side = (LONG - wide) / 2
    for s in (-1, 1):
        f.hull(f.box(.12, side, TALL, at=(0, s * (LONG - side) / 2, 0)))
    f.hull(f.box(.12, wide, TALL - high, at=(0, 0, high)))
    f.hull(f.box(.12, wide, low + .018))
    f.hull(f.box(.04, free, tall, at=(x, 0, z)), bone="leaf")
    f.clip("open", 1.1, {"leaf": [(0, (0, 0, 0)), (.85, (0, 0, 104)), (1.1, (0, 0, 100))]})
    f.clip("close", .9, {"leaf": [(0, (0, 0, 100)), (.75, (0, 0, 0)), (.82, (0, 0, 2)), (.9, (0, 0, 0))]})
    f.toggle("b_open", on="open", off="close")


def post(f):
    f.part(f.box(POST, POST, TALL, name="post").bevel(.007), "wood", DARK, photo="wood", wear=.6, dirt=.7, name="post", on="ground")
    for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
        f.joint("wall end", tuple(v * POST / 2 for v in way), way, wider=True)


def floor(f):
    r, n = f.random, 12
    for x in (-GRID / 2 + .04, 0, GRID / 2 - .04):
        f.part(f.box(.08, GRID, FLOOR - .028, at=(x, 0, 0), name="joist").bevel(.003, 1), "wood", DARK, photo="wood", name="joist", on="ground")
    for i in range(n):
        s = f.box(GRID, GRID / n, .030, at=(0, -GRID / 2 + (i + .5) * GRID / n, FLOOR - .030 - r.uniform(0, .0015)), name="board").bevel(.0025, 1)
        f.part(s, "wood", tone(f, "86694a", .14), photo="wood", wear=.9, dirt=.6, dust=.55, name="board", on="joist")
    f.hull(f.box(GRID, GRID, FLOOR))
    edges(f, "floor")


def roof(f):
    n = 10
    for x in (-GRID / 4, GRID / 4):
        f.part(f.box(.10, GRID, .142, at=(x, 0, TALL - .140), name="beam").bevel(.005, 1), "wood", DARK, photo="wood", wear=.4, dust=.4, name="beam")
    for i in range(n):
        f.part(f.box(GRID, GRID / n, .024, at=(0, -GRID / 2 + (i + .5) * GRID / n, TALL), name="deck").bevel(.002, 1), "wood", tone(f, INSIDE), photo="wood", dirt=.5, name="deck", on="beam")
    for i in range(3):                                       # three strips of tarred felt, each one over the edge of the next
        y = GRID / 3
        s = f.outline([(-GRID / 2 + i * y, TALL + .022), (-GRID / 2 + (i + 1) * y, TALL + .022), (-GRID / 2 + (i + 1) * y, TALL + .042), (-GRID / 2 + i * y, TALL + .034)], GRID, plane="yz", name="felt")
        f.part(s.bevel(.002, 1), "rubber", "2f302e", dirt=.7, moss=.4, name="felt", on="deck")
    f.hull(f.box(GRID, GRID, .04, at=(0, 0, TALL)))
    edges(f, "roof")


def edges(f, what):
    for s in (-1, 1):
        f.joint(f"{what} front", (s * GRID / 2, 0, 0), (s, 0, 0))
        f.joint(f"{what} side", (0, s * GRID / 2, 0), (0, s, 0))


def rim(f):
    long = GRID - 2 * CAP
    look = dict(look="wood", wear=.7, dirt=.6)
    f.part(f.box(.110, long, .066, at=(.052, 0, TALL - .002), name="filler"), **look, colour=DARK, name="filler")
    f.part(f.box(.026, long, .160, at=(.119, 0, TALL - .100), name="fascia").bevel(.003, 1), **look, colour=tone(f, OUTSIDE), name="fascia", on="filler")
    f.part(f.box(.185, long, .026, at=(.0625, 0, TALL + .059), name="coping").bevel(.004, 1), **look, colour=tone(f, OUTSIDE), moss=.5, name="coping", on="fascia")
    f.hull(f.box(.185, long, .185, at=(.0625, 0, TALL - .100)))
    for s in (-1, 1):
        f.joint("rim end", (0, s * long / 2, 0), (0, s, 0))


def cap(f):
    f.part(f.box(2 * CAP, 2 * CAP, .185, at=(0, 0, TALL - .115), name="block").bevel(.008), "wood", DARK, photo="wood", wear=.6, dirt=.6, name="block")
    f.part(f.lathe([(0, 0), (.225, 0), (.215, .030), (0, .052)], 4, name="lid").rot(0, 0, 45).move(0, 0, TALL + .069), "steel", "6d6f6c", rust=.6, moss=.3, name="lid", on="block")
    f.hull(f.box(2 * CAP, 2 * CAP, .20, at=(0, 0, TALL - .115)))
    for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
        f.joint("rim end", tuple(v * CAP for v in way), way, wider=True)


def make(f, piece="wall"):
    if piece == "wall":
        clad(f)
        f.hull(f.box(.12, LONG, TALL))
    else:
        globals()[piece](f)
