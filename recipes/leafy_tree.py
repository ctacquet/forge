"""Young broadleaf tree, moved by the wind."""
SIZE = (3.1, 3.1, 6.5)
TRIS = 16000
SURFACE = "wood"
DENSITY = 500
VARIANTS = {"autumn": dict(colour="8a5a1e", tip="d0a03a", SEED=1)}


def make(f, colour=None, tip=None):
    f.plant(6.5, 3.1, "tree", leaf="beech", colour=colour, tip=tip, bark="6f6557", trunk=.085, moss=.25, seed=4)
