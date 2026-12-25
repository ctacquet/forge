"""Long wooden army crate: boards on battens, steel corners, rope handles."""
SIZE = (1.30, .52, .35)
TRIS = 6000
SURFACE = "wood"
DENSITY = 620
CLOSE = [(-.21, -.243, .165, .36), (.62, 0, .2, .5)]

# written before the shapes: name, how many, size of one, middle of them all, colour, look
PARTS = [
    ("side", 4, (1.199, .022, .125), (.000, -.001, .176), "7d7a52", "wood"),
    ("end", 4, (.022, .440, .125), (.000, .000, .176), "7d7a52", "wood"),
    ("floor", 4, (1.150, .113, .020), (.000, .000, .042), "7d7a52", "wood"),
    ("lid", 4, (1.220, .121, .022), (-.001, -.001, .312), "7d7a52", "wood"),
    ("batten", 3, (.075, .470, .024), (.000, .000, .336), "6d6946", "wood"),
    ("skid", 3, (.075, .500, .034), (-.001, -.001, .017), "6d6946", "wood"),
    ("post", 6, (.075, .022, .262), (.001, .000, .171), "6d6946", "wood"),
    ("corner", 4, (.034, .030, .255), (.000, .000, .178), "4d4f48", "steel"),
    ("eye", 4, (.022, .032, .032), (.005, .000, .215), None, "steel"),
    ("rope", 2, (.049, .221, .076), (.000, .000, .184), "a08c62", "burlap"),
    ("hasp", 4, (.045, .010, .085), (.000, .000, .307), "4d4f48", "steel"),
    ("knuckle", 4, (.050, .016, .015), (.000, .000, .306), "4d4f48", "steel"),
]


def make(f, stencil=("RIFLES", "CAL .30", "LOT 0417", "GROSS 62 KG")):
    wood = dict(look="wood", colour="7d7a52", wear=.7, dirt=.6)
    r = f.random

    def board(name, x, y, z, at, **kw):
        f.part(f.box(x, y, z, at=at, name=name).bevel(.004, 2).move(r.uniform(-.002, .002), r.uniform(-.0015, .0015), 0), **{**wood, **kw})
    for z in (.050, .177):                                                  # sides and ends, two boards high
        for y in (-.232, .232):
            board("side", 1.20, .022, .125, (0, y, z))
        for x in (-.589, .589):
            board("end", .022, .440, .125, (x, 0, z))
    for y in (-.176, -.059, .059, .176):
        board("floor", 1.15, .113, .020, (0, y, .032))
    for y in (-.187, -.062, .062, .187):                                    # lid
        board("lid", 1.22, .121, .022, (0, y, .3015))
    for x in (-.42, 0, .42):
        board("batten", .075, .470, .024, (x, 0, .3235), colour="6d6946")
        board("skid", .075, .500, .034, (x, 0, 0), colour="6d6946")
        for y in (-.248, .248):
            board("post", .075, .022, .262, (x, y, .040), colour="6d6946")
    for x in (-.603, .603):                                                 # steel round the corners
        for y in (-.236, .236):
            s = f.box(.034, .030, .255, at=(x * .995, y, .050), name="corner").bevel(.003, 1)
            f.part(s, "steel", "4d4f48", wear=.6, rust=.6)
    for x in (-1, 1):                                                       # handles
        for y in (-.10, .10):
            f.part(f.cyl(.016, .022, at=(.598 * x, y, .215), axis="x", segs=12, name="eye").move(-.011 if x < 0 else 0), "steel", rust=.5)
        path = [(.612 * x, -.10, .215), (.640 * x, -.085, .18), (.642 * x, 0, .150), (.640 * x, .085, .18), (.612 * x, .10, .215)]
        f.part(f.tube(path, .011, 8, bend=.04, name="rope"), "burlap", "a08c62", wear=.2)
    for y in (-.262, .262):                                                 # two hasps on the front, hinges behind
        for x in (-.21, .21):
            f.part(f.box(.045, .010, .085, at=(x, y - .014 * (1 if y > 0 else -1), .265), name="hasp").bevel(.002, 1), "steel", "4d4f48", rust=.5)
            f.part(f.cyl(.008, .050, at=(x - .025, y - .008 * (1 if y > 0 else -1), .306), axis="x", segs=10, name="knuckle"), "steel", "4d4f48", rust=.5)
    for facing, y in (("right", -.243), ("left", .243)):                     # stencilled between the posts, a line to each board
        for x, z, line, high in ((-.21, .222, stencil[0], .050), (-.21, .113, stencil[1], .050), (.21, .217, stencil[2], .034), (.21, .113, stencil[3], .031)):
            f.mark(line, (x + r.uniform(-.004, .004), y, z), facing, height=high, wear=.6, on="side", rot=r.uniform(-.8, .8))
    f.hull(f.box(1.25, .52, .348))
