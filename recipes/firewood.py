"""Split firewood stacked between two stakes, its ends to the front; also a length of split-rail fence, in the same wood."""
import math

WOOD = "b3916a"
BARK = "5b4b3d"
HEART = "c9a878"
SIZE = (.48, 1.66, 1.07)
TRIS = 10500
SURFACE = "wood"
DENSITY = 420
VARIANTS = {"fence": dict(piece="fence", SIZE=(.21, 2.72, 1.20), TRIS=1500), "loose": dict(piece="loose", SIZE=None, TRIS=1200)}


def tone(f, colour, much=.14):
    k = 1 + f.random.uniform(-much, much)
    return "".join(f"{min(255, round(int(colour[i:i + 2], 16) * k)):02x}" for i in (0, 2, 4))


def split(f, r, long, at, turn, half):
    """A log split in quarters or in two: round on its bark side, flat where the axe went."""
    r_, way = f.random.uniform, math.radians(half)
    steps = 12 if half == 360 else 5
    ring = [r * r_(.93, 1.05) for _ in range(steps + 1)]                        # no trunk is a circle
    ring[-1] = ring[0] if half == 360 else ring[-1]
    round_ = lambda more, way: [((q + more) * math.cos(-way / 2 + way * i / steps), (q + more) * math.sin(-way / 2 + way * i / steps)) for i, q in enumerate(ring)]
    arc = round_(0, way)
    skew, rind = r_(-2.5, 2.5), round_(.006, way * .97) + round_(-.004, way * .95)[::-1]           # a little less than the split face, or the two would flicker
    place = lambda outline, deep, name: f.outline(outline, deep, plane="yz", name=name).move(0, -r * .5 * (half < 360), 0).rot(turn, 0, skew).move(at[0], at[1], at[2])
    if half == 360:
        return place(arc[:-1], long, "log"), place(rind, long - .011, "bark")
    heart = (r * r_(-.05, .22), r * r_(-.12, .12)) if half < 170 else (r * r_(-.05, .03), 0)           # the axe seldom goes through the middle
    return place([heart, *arc], long, "log"), place(rind, long - .011, "bark")


def stack(f):
    r = f.random
    for y in (-.45, .45):
        f.part(f.box(.40, .09, .08, at=(0, y, 0), name="bearer").bevel(.01, 1), "wood", BARK, photo="wood", dirt=.8, name="bearer", on="ground")
    for y in (-.80, .80):
        for x in (-.12, .12):
            f.part(f.cyl(.030, 1.07, at=(x, y, 0), r2=.024, segs=9, name="stake"), "wood", BARK, photo="wood", wear=.6, dirt=.6, name="stake", on="ground")
    # thrown in between boards that are taken away afterwards: no two lie alike, and the top is what the fall made of it
    logs = []
    for i in range(150):
        big, half = r.choice((.052, .062, .074, .086, .098, .112)) * r.uniform(.94, 1.06), r.choice((70, 88, 88, 111, 140, 176, 360))
        big *= .62 if half == 360 else 1                                       # the thin ones are not split
        at = (r.uniform(-.02, .02), -.60 + .24 * (i % 6) + r.uniform(-.004, .004), .30 + .235 * (i // 6))
        s, bark = split(f, big, r.uniform(.35, .43), at, r.uniform(0, 360), half)
        s.throw(carries=bark)
        logs.append((s, bark))
    boards = [f.box(.04, 1.7, 5, at=(x, 0, 0)) for x in (-.262, .262)] + [f.box(.6, .04, 5, at=(0, y, 0)) for y in (-.79, .79)]
    f.drop([s for s, _ in logs], on=boards + [f.box(.40, .09, .08, at=(0, y, 0)) for y in (-.45, .45)], friction=.55, bounce=.02, density=650)
    for s, bark in logs:
        aged = r.choice((WOOD, WOOD, HEART, "96805f", "857560", "7b7064"))      # some were split last year
        f.part(s, "wood", tone(f, aged, .22), photo="wood", wear=.5, dirt=.5, moss=.15, name="log")
        f.part(bark, "wood", tone(f, BARK, .25), photo="wood", wear=.2, dirt=.8, name="bark", on="log")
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
