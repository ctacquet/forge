"""Three crates under a canvas tarp that really fell on them."""
SIZE = None
TRIS = 7000
SURFACE = "wood"
DENSITY = 450
VARIANTS = {"green": dict(colour="4d5840")}


def make(f, colour="8a7c5e"):
    crates = [f.box(.70, .55, .45, name="crate").bevel(.006, 1),
              f.box(.50, .60, .38, at=(.05, .62, 0), rot=(0, 0, 8), name="crate").bevel(.006, 1),
              f.box(.45, .40, .32, at=(-.04, .10, .45), rot=(0, 0, -12), name="crate").bevel(.006, 1)]
    tarp = f.drape(1.9, 2.1, (0, .28, .84), on=crates, stiff=.7, thick=.004, tris=5000, name="tarp")
    for i, c in enumerate(crates):
        f.part(c, "wood", "7d6446", wear=.7, dirt=.6, name=f"crate {i + 1}", on="crate 1" if i == 2 else "ground")
    f.part(tarp, "cloth", colour, wear=.6, dirt=.8, smooth=60, name="tarp", on=("crate 1", "crate 2", "crate 3"))
    f.hull(f.box(.9, 1.3, .47, at=(0, .3, 0)), f.box(.5, .5, .33, at=(-.04, .10, .47)))
