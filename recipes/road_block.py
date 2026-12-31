"""Concrete road block, its edges broken by years of bumps, with two lifting loops."""
SIZE = (.60, 1.20, .845)
TRIS = 4000
SURFACE = "default"
DENSITY = 700
VARIANTS = {"new": dict(chips=0), "ruined": dict(chips=1)}

PARTS = [
    ("block", 1, (.60, 1.20, .80), (0, 0, .40), "8b8880", "concrete"),
    ("loop", 2, (.018, .138, .085), (0, 0, .8025), None, "steel"),
]


def make(f, chips=.55):
    side = [(-.30, 0), (.30, 0), (.30, .16), (.17, .34), (.11, .80), (-.11, .80), (-.17, .34), (-.30, .16)]
    block = f.outline(side, 1.20, plane="xz", name="block").bevel(.008, 1)
    f.part(block, "concrete", "8b8880", wear=.5, dirt=.7, chips=chips, name="block", on="ground")
    for y in (-.35, .35):
        path = [(0, y - .06, .76), (0, y - .06, .836), (0, y + .06, .836), (0, y + .06, .76)]
        f.part(f.tube(path, .009, 8, bend=.035, name="loop"), "steel", rust=.9, wear=.3, name="loop", on="block")
    f.hull(f.outline(side[:4] + side[-3:], 1.20, plane="xz"))
