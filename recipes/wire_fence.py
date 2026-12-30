"""Chain-link fence panel on two posts, old galvanised steel."""
SIZE = (.056, 2.056, 1.85)
TRIS = 900
SURFACE = "metal"
DENSITY = 900
VARIANTS = {"rusty": dict(rust=.8, zinc="7d6a58")}

WIDE = 2.0
HIGH = 1.85
POST = .025


def make(f, zinc="9a9d9c", rust=.15):
    metal = dict(colour=zinc, wear=.4, rust=rust)
    for y in (-WIDE / 2, WIDE / 2):
        f.part(f.cyl(POST, HIGH - .012, at=(0, y, 0), segs=16), "steel", name="post", on="ground", **metal)
        f.part(f.lathe([(POST + .003, 0), (POST + .003, .012), (.012, .024), (0, .026)], 16, at=(0, y, HIGH - .026)), "steel", name="cap", on="post", **metal)
    for z in (.10, HIGH - .06):
        f.part(f.tube([(0, -WIDE / 2, z), (0, WIDE / 2, z)], .015, 10), "steel", name="rail", on="post", **metal)
    # the wire is a picture with holes: one diamond, 6 cm wide, repeated
    high = HIGH - .06 - .10
    f.part(f.plane(WIDE - .02, high, at=(.0148, 0, .10 + high / 2), repeat=(round(WIDE / .06), round(high / .06))), "steel", photo="chain_link.png", wear=0, dirt=.4, rust=rust, name="wire", on="rail")
    f.hull(f.box(.04, WIDE + .05, HIGH))
