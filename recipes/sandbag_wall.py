"""Low wall of filled sandbags, three courses."""
import math

SIZE = (2.64, .49, .50)
TRIS = 16000
SURFACE = "dirt"
DENSITY = 800
WEAR_WIDTH = .02


def make(f):
    r = f.random
    tones = ("8d7b58", "857554", "94825f", "7f7156")
    for row in range(3):
        bags = [(-.945, .70), (-.315, .70), (.315, .70), (.945, .70)] if row % 2 == 0 else [(-1.09, .40), (-.60, .66), (0, .66), (.60, .66), (1.09, .40)]
        for i, (x, long) in enumerate(bags):
            s = f.sack(long, .43, .19, seed=row * 10 + i)
            s.warp(lambda a, b, c: (a, b, c - .018 * math.cos(a * 9) * (row > 0)))      # sags over the two below
            s.rot(r.uniform(-2, 2), r.uniform(-2, 2), r.uniform(-6, 6)).move(x, r.uniform(-.03, .03), row * .150 + (.012 if row else 0))
            f.part(s, "burlap", tones[(row * 3 + i) % 4], wear=.35, dirt=.9, smooth=60)
    f.hull(f.box(2.55, .42, .30), f.box(2.45, .40, .17, at=(0, 0, .30)))
