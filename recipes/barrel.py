"""Wooden barrel: oak staves, iron hoops, a rope round its belly."""
SIZE = (.64, .64, .88)
TRIS = 9000
SURFACE = "wood"
DENSITY = 620
VARIANTS = {"plain": dict(rope=False, SIZE=(.612, .612, .88)), "old": dict(colour="6b6153", wear=.9, rust=.9, SEED=1)}


def make(f, colour="80593a", wear=.6, rust=.5, rope=True):
    r, h, belly = .26, .88, 1.16
    staves, hoops, heads = f.barrel(r, h, belly)
    f.part(staves, "wood", colour, wear=wear, name="staves", on="ground")
    f.part(heads, "wood", colour, wear=wear * .6, dirt=.8, name="heads", on="staves")
    f.part(hoops, "steel", "4d4e4c", wear=.5, rust=rust, name="hoops", on="staves")
    if rope:
        for z in (.425, .447):
            n = 36
            turn = [((r * belly + .0065) * f.math.cos(2 * f.math.pi * i / n), (r * belly + .0065) * f.math.sin(2 * f.math.pi * i / n), z) for i in range(n + 1)]
            f.part(f.rope(turn, .010, segs=5, step=.024), "burlap", "a08c62", wear=.2, name="rope", on="staves")
    f.hull(f.lathe([(r, 0), (r * 1.11, h * .22), (r * belly, h * .5), (r * 1.11, h * .78), (r, h)], 16))
