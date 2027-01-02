"""Split firewood stacked between two stakes, its ends to the front; also a length of split-rail fence, in the same wood."""
import math

WOOD = "b3916a"
BARK = "5b4b3d"
HEART = "c9a878"
SIZE = (.48, 1.66, 1.07)
TRIS = 9000
SURFACE = "wood"
DENSITY = 420
VARIANTS = {"fence": dict(piece="fence", SIZE=(.21, 2.72, 1.20), TRIS=1500), "loose": dict(piece="loose", SIZE=None, TRIS=1200)}


def tone(f, colour, much=.14):
    k = 1 + f.random.uniform(-much, much)
    return "".join(f"{min(255, round(int(colour[i:i + 2], 16) * k)):02x}" for i in (0, 2, 4))


def split(f, r, long, at, turn, half):
    """A log split in quarters or in two: round on its bark side, flat where the axe went."""
    way = math.radians(half)
    round_ = lambda r, way: [(r * math.cos(-way / 2 + way * i / 5), r * math.sin(-way / 2 + way * i / 5)) for i in range(6)]
    arc = round_(r, way)
    skew, rind = f.random.uniform(-2.5, 2.5), round_(r + .006, way * .97) + round_(r - .004, way * .95)[::-1]           # a little less than the split face, or the two would flicker
    place = lambda outline, deep, name: f.outline(outline, deep, plane="yz", name=name).move(0, -r * .5, 0).rot(turn, 0, skew).move(at[0], at[1], at[2])
    return place([(0, 0), *arc], long, "log"), place(rind, long - .011, "bark")


def stack(f):
    r = f.random
    for y in (-.45, .45):
        f.part(f.box(.40, .09, .08, at=(0, y, 0), name="bearer").bevel(.01, 1), "wood", BARK, photo="wood", dirt=.8, name="bearer", on="ground")
    for y in (-.80, .80):
        for x in (-.12, .12):
            f.part(f.cyl(.030, 1.07, at=(x, y, 0), r2=.024, segs=9, name="stake"), "wood", BARK, photo="wood", wear=.6, dirt=.6, name="stake", on="ground")
    row, z = 0, .125
    while z < .93:
        y = -.68 + (row % 2) * .035
        while y < .70:
            big, turn = r.uniform(.082, .100), r.uniform(0, 360)
            s, bark = split(f, big, r.uniform(.37, .44), (r.uniform(-.035, .035), y, z + r.uniform(-.008, .008)), turn, r.choice((88, 111, 176)))
            f.part(s, "wood", tone(f, r.choice((WOOD, WOOD, HEART, "96805f", "857560")), .22), photo="wood", wear=.5, dirt=.5, moss=.15, name="log")
            f.part(bark, "wood", tone(f, BARK, .25), photo="wood", wear=.2, dirt=.8, name="bark", on="log")
            y += r.uniform(.088, .106)
        z += .093
        row += 1
    f.hull(f.box(.42, 1.66, 1.0))


def fence(f):
    """From the middle of one post to the next, 2.5 m: put them end to end."""
    r = f.random
    for y in (-1.25, 1.25):
        s = f.cyl(.075, 1.20, at=(0, y, 0), r2=.062, segs=9, name="post").bevel(.008, 1)
        f.part(s, "wood", tone(f, "7d7366"), photo="wood", wear=.7, dirt=.7, moss=.45, chips=.2, name="post", on="ground")
    for z in (.42, .84):
        s = f.cyl(.052, 2.72, at=(.085, -1.36, z), axis="y", segs=7, r2=.040, name="rail").grid(.3)
        a, b = r.uniform(0, 6), r.uniform(.008, .02)
        s.warp(lambda x, y, h: (x, y, h + b * math.sin(2.2 * y + a) + .02 * y * (1 if z < .6 else -1)))
        f.part(s, "wood", tone(f, "8a8072"), photo="wood", wear=.7, dirt=.6, moss=.3, name="rail", on="post")
    for y in (-1.25, 1.25):
        f.hull(f.box(.14, .14, 1.2, at=(0, y, 0)))
    for z in (.42, .84):                              # one per rail: shots go between them, nobody does
        f.hull(f.box(.10, 2.5, .13, at=(.085, 0, z - .065)))


def loose(f):
    """What was split a moment ago and not stacked yet: thrown down round the block, which stands in the middle (not made here)."""
    r, block, logs = f.random, f.cyl(.30, .45, segs=16, name="block"), []
    for i in range(11):
        a = 2.4 * i + r.uniform(-.4, .4)
        s, bark = split(f, r.uniform(.082, .100), r.uniform(.36, .42), (0, 0, 0), r.uniform(0, 360), r.choice((88, 111, 176)))
        way = math.degrees(a) + r.uniform(30, 150)
        for piece in (s, bark):
            piece.rot(0, 0, way).move(math.cos(a) * (.52 + .03 * i), math.sin(a) * (.52 + .03 * i), .25 + .16 * i)
        s.throw(carries=bark)
        logs.append((s, bark))
    f.drop([s for s, _ in logs], on=block, friction=.9, bounce=.1, density=650)
    for s, bark in logs:
        f.part(s, "wood", tone(f, r.choice((WOOD, HEART)), .2), photo="wood", wear=.5, dirt=.5, name="log")
        f.part(bark, "wood", tone(f, BARK, .25), photo="wood", wear=.2, dirt=.8, name="bark", on="log")
        f.hull(s.copy())


def make(f, piece="stack"):
    dict(stack=stack, fence=fence, loose=loose)[piece](f)
