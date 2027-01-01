"""Fir of the mountains: a straight trunk, branches down to the ground."""
SIZE = (3.4, 3.4, 8.0)
TRIS = 18000
SURFACE = "wood"
DENSITY = 400


def make(f, colour=None, tip=None):
    f.plant(8.0, 3.4, "fir", colour=colour, tip=tip, bark="4f4740", trunk=.11, moss=.4, seed=2)
