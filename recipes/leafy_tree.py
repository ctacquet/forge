"""Young broadleaf tree, moved by the wind."""
SIZE = (3.1, 3.1, 6.5)
TRIS = 9000
SURFACE = "wood"
DENSITY = 500
VARIANTS = {"autumn": dict(colour="8a5a1e", tip="d0a03a", SEED=1)}


def make(f, colour="4f6b2c", tip="93a24a"):
    f.plant(6.5, 3.1, "tree", colour=colour, tip=tip, bark="85796a", trunk=.095, moss=.25, seed=4)
