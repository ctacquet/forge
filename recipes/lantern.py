"""Old paraffin storm lantern: a flame behind dirty glass, that lights what is around it."""
SIZE = (.16, .181, .345)
TRIS = 6500
SURFACE = "metal"
DENSITY = 1400
CLOSE = [(.05, -.03, .13, .15), (-.04, .07, .06, .13)]
VARIANTS = {"mossy": dict(moss=.75, rust=.8, lit=False, SEED=3)}


def make(f, colour="3d4a45", rust=.35, moss=0.0, lit=True):
    pi, sin, cos = f.math.pi, f.math.sin, f.math.cos
    tin = dict(look="paint", colour=colour, wear=.7, rust=rust, moss=moss)
    wire = dict(look="steel", colour="5a5a56", rust=rust, wear=.5)
    # the tank and its cap
    f.part(f.lathe([(0, 0), (.076, 0), (.080, .004), (.080, .040), (.074, .048), (.040, .056), (.036, .064), (0, .064)], 32, name="tank"), **tin, name="tank", on="ground")
    f.part(f.cyl(.011, .012, at=(.056, 0, .050), segs=14, name="cap").bevel(.002, 1, "top"), "steel", "6f6a5c", rust=rust, name="cap", on="tank")
    # the burner and the wick
    f.part(f.lathe([(0, .062), (.034, .062), (.036, .066), (.036, .078), (.026, .086), (.012, .096), (0, .096)], 24, name="burner"), "steel", "8a7440", wear=.4, rust=rust * .5, name="burner", on="tank")
    f.part(f.box(.014, .005, .010, at=(0, 0, .094), name="wick"), "cloth", "2a2520", name="wick", on="burner")
    if lit:
        flame = f.lathe([(0, .102), (.006, .106), (.0085, .114), (.006, .128), (.002, .141), (0, .146)], 14, name="flame").scale(1, .6, 1)
        f.part(flame, "light", "ffb04a", glow=6, dirt=0, name="flame", on="wick")
        f.light((0, 0, .125), "ffb060", radius=5)
    # the glass, a little barrel between two rims
    globe = f.lathe([(0, .0795), (.037, .0795), (.047, .100), (.051, .125), (.047, .152), (.037, .176), (0, .176)], 36, name="globe")
    f.part(globe, "glass", dirt=.55 if lit else .9, name="globe", on="burner")
    # the hood and its chimney
    hood = [(0, .175), (.041, .175), (.046, .180), (.060, .186), (.062, .190), (.044, .204), (.034, .210), (.032, .238), (.047, .243), (.048, .247), (.030, .258), (0, .262)]
    f.part(f.lathe(hood, 32, name="hood"), **tin, name="hood", on="globe")
    # two side tubes that hold it all, a guard of wire, the handle
    for y in (-1, 1):
        side = f.tube([(0, y * .066, .040), (0, y * .083, .070), (0, y * .083, .190), (0, y * .043, .228), (0, y * .028, .228)], .0065, 12, bend=.03, name="tube")
        f.part(side, **tin, name="tube", on=("tank", "hood"))
    for z in (.105, .147):
        ring = [(.0575 * cos(a), .0575 * sin(a), z) for a in (2 * pi * k / 28 for k in range(28))]
        f.part(f.sweep(f.circle2d(.0014, segs=6), ring, closed=True, name="ring"), **wire, name="ring", on="guard")
    for k in range(4):
        c, s = cos(pi * (k / 2 + .25)), sin(pi * (k / 2 + .25))
        f.part(f.tube([(.044 * c, .044 * s, .050), (.0575 * c, .0575 * s, .095), (.0575 * c, .0575 * s, .160), (.050 * c, .050 * s, .186)], .0014, 6, bend=.02, name="guard"),
               **wire, name="guard", on=("tank", "hood"))
    grip = [(0, .0875 * cos(pi * k / 18), .158 + .1845 * sin(pi * k / 18)) for k in range(19)]
    f.part(f.tube(grip, .0022, 8, name="handle"), **wire, name="handle", on="tube")
    f.hull(f.cyl(.083, .26, segs=10))
