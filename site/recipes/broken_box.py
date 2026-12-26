"""Ammo box with three deliberate mistakes."""
SIZE = (.30, .15, .19)


def make(f):
    f.part(f.box(.30, .15, .17).bevel(.006, 2), "paint", "4a5238", name="body", on="ground")
    f.part(f.box(.30, .15, .03, at=(0, 0, .175)).bevel(.004), "paint", "4a5238", name="lid", on="body")
    f.part(f.tube([(-.05, 0, .26), (.05, 0, .26)], .006), "steel", name="handle", on="lid")
    f.hull(f.box(.30, .15, .19))
