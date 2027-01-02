"""Fir of the mountains: a straight trunk, branches down to the ground."""
SIZE = (3.4, 3.4, 8.0)
TRIS = 20000
SURFACE = "wood"
DENSITY = 400
VARIANTS = {"young": dict(height=3.6, width=2.0, trunk=.05, SIZE=(2.0, 2.0, 3.6), SEED=4),
            "old": dict(height=16, width=5.6, trunk=.24, seed=6, SIZE=(5.6, 5.6, 16), TRIS=39000, DENSITY=260)}


def make(f, colour=None, tip=None, height=8.0, width=3.4, trunk=.11, seed=2):
    f.plant(height, width, "fir", colour=colour, tip=tip, bark="4f4740", trunk=trunk, moss=.4, seed=seed)
