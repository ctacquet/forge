"""Crate under a tarp."""
TRIS = 8000
SURFACE = "wood"


def make(f):
    f.part(f.box(.9, .6, .55).bevel(.04, 4, "z"), "wood", "8a6a48", wear=.5, name="crate", on="ground")
    f.part(f.cover(.9, .6, .55, hang=.6), "cloth", "5c6148", wear=.3, dirt=.6)
    f.hull(f.box(.92, .62, .56))
