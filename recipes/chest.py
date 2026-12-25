"""Wooden chest with iron straps; its lid opens."""
SIZE = (.60, .95, .54)
TRIS = 5000
SURFACE = "wood"
DENSITY = 700
CLOSE = [(.30, 0, .38, .30), (.05, -.44, .42, .35)]

W = .90            # along y
D = .56            # along x
WALL = .024
RIM = .36          # where the lid starts
HINGE = (-D / 2 - .006, 0, RIM)


def make(f, wood="7a5634", iron="3b3c3d", rust=.35):
    planks = dict(look="wood", colour=wood, wear=.6, dirt=.5)
    metal = dict(look="steel", colour=iron, wear=.6, rust=rust)
    r = f.random
    f.bone("lid", HINGE, apart=True)

    # the box: planks two high, open on top, on a floor and two skids
    high = (RIM - .034) / 2
    for i in range(2):
        z = .032 + i * high
        for x in (-1, 1):
            f.part(f.box(WALL, W, high - .002, at=(x * (D - WALL) / 2, 0, z), name="side").bevel(.003).move(r.uniform(-.001, .001)), **planks)
        for y in (-1, 1):
            f.part(f.box(D - 2 * WALL + .004, WALL, high - .002, at=(0, y * (W - WALL) / 2, z), name="end").bevel(.003), **planks)
    f.part(f.box(D - WALL, W - WALL, .02, at=(0, 0, .035), name="floor"), **planks)
    for y in (-.33, .33):
        f.part(f.box(D - .02, .07, .034, at=(0, y, 0), name="skid").bevel(.004), **planks)

    # the lid: a curved shell of staves on two round ends, all turning about the hinge
    n, rise = 7, .175
    half = D / 2
    big = (half ** 2 + rise ** 2) / (2 * rise)          # the circle through both edges and the top
    wide = f.math.asin(half / big)
    middle = RIM + .004 + rise - big

    def arc(a, radius):
        return radius * f.math.sin(a), middle + radius * f.math.cos(a)
    for i in range(n):
        a, b = (-wide + 2 * wide * (i + k) / n + s * .003 for k, s in ((0, 1), (1, -1)))
        out, inn = [arc(a + (b - a) * k / 3, big) for k in range(4)], [arc(b - (b - a) * k / 3, big - WALL) for k in range(4)]
        inn = [(x, max(z, RIM + .004)) for x, z in inn]
        f.part(f.outline(out + inn, W, plane="xz", name="stave").bevel(.0025), bone="lid", **planks)
    cap = [arc(-wide * .93 + 2 * wide * .93 * k / 14, big - .012) for k in range(15)]
    cap = [(x, z) for x, z in cap if z > RIM + .006]
    for y in (-1, 1):
        f.part(f.outline([(cap[0][0], RIM + .005), *cap, (cap[-1][0], RIM + .005)], WALL, at=(0, y * (W / 2 - WALL / 2 - .004), 0), plane="xz", name="cap"), bone="lid", **planks)

    # iron: straps over the lid and down the box, corners, a lock, two hinges, two handles
    for y in (-.33, .33):
        over = [arc(-wide + 2 * wide * k / 16, big + .003) for k in range(17)]
        under = [arc(wide - 2 * wide * k / 16, big - .004) for k in range(17)]
        f.part(f.outline(over + under, .05, at=(0, y, 0), plane="xz", name="strap").bevel(.001, 1), bone="lid", **metal)
        for x in (-1, 1):
            f.part(f.box(.006, .05, RIM - .04, at=(x * (D / 2 + .001), y, .036), name="band").bevel(.0015, 1), **metal)
            for z in (.08, .20, .31):
                f.part(f.cyl(.008, .006, at=(x * (D / 2 + .005), y, z), axis="x", r2=.005, segs=10, name="rivet").move(-.003), **metal)
        f.part(f.cyl(.008, .09, at=(HINGE[0] - .006, y - .045, RIM), axis="y", segs=12, name="hinge"), **metal)
        f.part(f.box(.006, .05, .034, at=(HINGE[0] + .002, y, RIM - .030), name="leaf"), **metal)
        f.part(f.box(.007, .046, .034, at=(HINGE[0] + .003, y, RIM + .002), name="leaf"), bone="lid", **metal)
    for x in (-1, 1):
        for y in (-1, 1):
            corner = f.box(.045, .045, RIM - .05, at=(x * (D / 2 - .018), y * (W / 2 - .018), .036), name="corner").cut(
                f.box(.045, .045, RIM, at=(x * (D / 2 - .023), y * (W / 2 - .023), .02)))
            f.part(corner, **metal)
    f.part(f.box(.012, .11, .12, at=(D / 2 + .004, 0, .225), name="lock").bevel(.003), **metal)
    f.part(f.box(.016, .045, .09, at=(D / 2 + .012, 0, .305), name="hasp").bevel(.003), bone="lid", **metal)
    for y in (-1, 1):
        f.part(f.box(.10, .010, .05, at=(0, y * (W / 2 + .003), .22), name="plate").bevel(.002, 1), **metal)
        ring = [(-.04, y * (W / 2 + .006), .245), (-.045, y * (W / 2 + .020), .20), (.045, y * (W / 2 + .020), .20), (.04, y * (W / 2 + .006), .245)]
        f.part(f.tube(ring, .006, 8, bend=.02, name="handle"), **metal)

    # solid: floor and four walls, so that things can lie inside; the lid turns with its bone
    f.hull(f.box(D, W, .055))
    for x in (-1, 1):
        f.hull(f.box(WALL, W, RIM, at=(x * (D - WALL) / 2, 0, 0)))
    for y in (-1, 1):
        f.hull(f.box(D, WALL, RIM, at=(0, y * (W - WALL) / 2, 0)))
    f.hull(f.outline([arc(-wide + 2 * wide * k / 6, big + .003) for k in range(7)], W, plane="xz"), bone="lid")

    # heavy to lift, it falls back on its hinges and rocks once
    f.clip("open", .9, {"lid": [(0, (0, 0, 0)), (.62, (0, -112, 0)), (.76, (0, -104, 0)), (.9, (0, -107, 0))]})
    f.clip("close", .7, {"lid": [(0, (0, -107, 0)), (.5, (0, 0, 0)), (.58, (0, -5, 0)), (.7, (0, 0, 0))]})
    f.toggle("b_open", on="open", off="close")
