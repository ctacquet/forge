"""Cast iron hand pump on a concrete slab: one casting, a lever that has room to swing."""
SIZE = (.755, .50, 1.24)
TRIS = 9000
SURFACE = "metal"
DENSITY = 700
VARIANTS = {"green": dict(colour="3f5a45", rust=.7, SEED=1)}


def make(f, colour="7a2f26", wear=.6, rust=.45):
    iron = dict(look="paint", colour=colour, wear=wear, rust=rust)
    slab = f.box(.50, .50, .12, name="slab").bevel(.012, 2).grid(.06).noise(.003, .12, seed=2)
    f.part(slab, "concrete", dirt=.8, name="slab", on="ground")
    pebble = f.lathe([(0, 0), (.011, .002), (.013, .006), (.008, .011), (0, .012)], 7, name="pebble")
    f.part(f.scatter(pebble, slab, 26, gap=.035, size=(.6, 1.3), sink=.002, seed=4, faces=lambda n: n[2] > .98), "concrete", "6f6a60", name="pebbles", on="slab")

    foot = f.outline(f.rect2d(.28, .28, r=.05), .03, at=(0, 0, .13), plane="xy", name="foot")
    column = f.lathe([(.052, .13), (.052, .80), (.075, .83), (.075, 1.045)], 32, name="column")
    spout = f.tube([(0, 0, .90), (.20, 0, .90), (.262, 0, .80)], .034, 20, bend=.06, name="spout")
    body = column.smooth_add(foot, r=.035, tris=1500).smooth_add(spout, r=.03, tris=2800)
    body.cut(f.tube([(.12, 0, .90), (.20, 0, .90), (.275, 0, .779)], .026, 16, bend=.06, name="bore"))
    f.part(body, **iron, name="body", on="slab")
    nuts = f.outline(f.regpoly2d(6, .017), .016, at=(0, 0, .152), plane="xy", name="nut").bevel(.002, 1, "top")
    f.part(nuts.at(*((x, y, 0, 17 * x / abs(x) + y * 90) for x in (-.105, .105) for y in (-.105, .105))), "steel", "55554f", rust=.8, name="nuts", on="body")

    f.part(f.lathe([(.084, 1.020), (.084, 1.060), (.030, 1.085), (.022, 1.10), (0, 1.10)], 28, name="cap"), **iron, name="cap", on="body")
    f.part(f.cyl(.010, .104, at=(0, 0, 1.09), segs=12, name="rod"), "steel", "8a8a84", wear=.9, rust=.2, name="rod", on="cap")
    fork = f.rect2d(.052, .16, r=.018).cut(f.circle2d(.0085, at=(0, .055), segs=14))
    for y in (-.022, .022):
        f.part(f.outline(fork, .010, at=(-.062, y, 1.12), name="fork").bevel(.002, 1), **iron, name="fork", on="cap")
    pin = (-.062, 0, 1.175)
    f.part(f.cyl(.0088, .066, at=(pin[0], -.033, pin[2]), axis="y", segs=14, name="pin"), "steel", "55554f", rust=.5, name="pin", on="fork")
    lever = f.sweep(f.rect2d(.020, .032, r=.006), [(.016, 0, 1.205), (-.062, 0, 1.175), (-.20, 0, 1.235), (-.36, 0, 1.13), (-.43, 0, .84)], bend=.07, name="lever")
    f.part(lever, **iron, name="lever", on=("pin", "rod"))
    knob = f.tube([(-.425, 0, .86), (-.446, 0, .775)], .019, 14, cap="round", name="grip")
    f.part(knob, "wood", "6b4a2e", wear=.8, name="grip", on="lever")
    assert f.swing_clear([lever, knob], [body, slab], pin, "y", deg=-35) > .02, "the lever hits the pump"
    f.hull(f.box(.5, .5, .12), f.box(.17, .17, .98, at=(0, 0, .12)), f.box(.2, .08, .16, at=(.18, 0, .77)), f.box(.40, .05, .49, at=(-.26, 0, .76)))
