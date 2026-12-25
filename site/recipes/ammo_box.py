"""Small ammo box."""
SIZE = (.30, .15, .19)
TRIS = 1500
SURFACE = "metal"
DENSITY = 900


def make(f):
    body = f.box(.30, .15, .17).bevel(.006, 2)
    body.cut(f.box(.2, .02, .05, at=(0, .075, .06)))
    f.part(body, "paint", "4a5238", wear=.6, rust=.3)
    f.part(f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004), "paint", "4a5238", wear=.8)
    f.hull(f.box(.30, .15, .19))
