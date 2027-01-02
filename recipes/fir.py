"""Fir of the mountains: a straight trunk, branches down to the ground."""
SIZE = (3.4, 3.4, 8.0)
TRIS = 18000
SURFACE = "wood"
DENSITY = 400
VARIANTS = {"young": dict(height=3.6, width=2.0, trunk=.05, SIZE=(2.0, 2.0, 3.6), SEED=4)}


def make(f, colour=None, tip=None, height=8.0, width=3.4, trunk=.11):
    f.plant(height, width, "fir", colour=colour, tip=tip, bark="4f4740", trunk=trunk, moss=.4, seed=2)
