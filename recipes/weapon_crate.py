"""Long wooden army crate: boards on battens, steel corners, rope handles."""
SIZE = (1.30, .52, .35)
TRIS = 6000
SURFACE = "wood"
DENSITY = 620


def make(f):
    wood = dict(look="wood", colour="7d7a52", wear=.7, dirt=.6)
    r = f.random

    def board(x, y, z, at, **kw):
        f.part(f.box(x, y, z, at=at, rot=(0, 0, 0)).bevel(.004, 2).move(r.uniform(-.002, .002), r.uniform(-.0015, .0015), 0), **{**wood, **kw})
    for z in (.050, .177):                                                  # sides and ends, two boards high
        for y in (-.232, .232):
            board(1.20, .022, .125, (0, y, z))
        for x in (-.589, .589):
            board(.022, .440, .125, (x, 0, z))
    for y in (-.176, -.059, .059, .176):
        board(1.15, .113, .020, (0, y, .032))
    for y in (-.187, -.062, .062, .187):                                    # lid
        board(1.22, .121, .022, (0, y, .3015))
    for x in (-.42, 0, .42):
        board(.075, .470, .024, (x, 0, .3235), colour="6d6946")
        board(.075, .500, .034, (x, 0, 0), colour="6d6946")
        for y in (-.248, .248):
            board(.075, .022, .262, (x, y, .040), colour="6d6946")
    for x in (-.603, .603):                                                 # steel round the corners
        for y in (-.236, .236):
            s = f.box(.034, .030, .255, at=(x * .995, y, .050)).bevel(.003, 1)
            f.part(s, "steel", "4d4f48", wear=.6, rust=.6)
    for x in (-1, 1):                                                       # handles
        for y in (-.10, .10):
            f.part(f.cyl(.016, .022, at=(.598 * x, y, .215), axis="x", segs=12).move(-.011 if x < 0 else 0), "steel", rust=.5)
        path = [(.612 * x, -.10, .215), (.640 * x, -.085, .18), (.642 * x, 0, .150), (.640 * x, .085, .18), (.612 * x, .10, .215)]
        f.part(f.tube(path, .011, 8, bend=.04, name="rope"), "cloth", "a08c62", wear=.2)
    for y in (-.262, .262):                                                 # two hasps on the front, hinges behind
        for x in (-.21, .21):
            f.part(f.box(.045, .010, .085, at=(x, y - .014 * (1 if y > 0 else -1), .265)).bevel(.002, 1), "steel", "4d4f48", rust=.5)
            f.part(f.cyl(.008, .050, at=(x - .025, y - .008 * (1 if y > 0 else -1), .306), axis="x", segs=10), "steel", "4d4f48", rust=.5)
    f.hull(f.box(1.25, .52, .348))
