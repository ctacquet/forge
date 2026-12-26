"""Small ammo box."""
SIZE = (.30, .15, .19)
TRIS = 1500
SURFACE = "metal"
DENSITY = 900
PARTS = [
    ("body", 1, (.30, .15, .17), (0, 0, .085), "4a5238", "paint"),
    ("lid", 1, (.30, .15, .03), (0, 0, .175), "4a5238", "paint"),
]


def make(f):
    body = f.box(.30, .15, .17).bevel(.006, 2)
    body.cut(f.box(.2, .02, .05, at=(0, .075, .06)))
    f.part(body, "paint", "4a5238", wear=.6, rust=.3, name="body")
    f.part(f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004), "paint", "4a5238", wear=.8, name="lid")
    f.mark("CAL .50", (0, .075, .134), "left", height=.024)
    f.hull(f.box(.30, .15, .19))
