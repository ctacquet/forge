"""Fir of the mountains: a straight trunk, branches down to the ground."""
SIZE = (3.4, 3.4, 8.0)
TRIS = 12000
SURFACE = "wood"
DENSITY = 400


def make(f, colour="24402a", tip="55733f"):
    f.plant(8.0, 3.4, "fir", colour=colour, tip=tip, bark="54443a", trunk=.15, moss=.4, seed=2)
