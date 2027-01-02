"""Broadleaf tree, moved by the wind: a young one, a grown oak (oak), a beech (beech), a birch (birch)."""
SIZE = (3.1, 3.1, 6.5)
TRIS = 16000
SURFACE = "wood"
DENSITY = 500
VARIANTS = {"autumn": dict(colour="8a5a1e", tip="d0a03a", SEED=1),
            "oak": dict(leaf="oak", height=11, width=8.5, trunk=.24, seed=7, SIZE=(8.5, 8.5, 11), TRIS=32000, DENSITY=300),
            "beech": dict(height=13, width=7.5, trunk=.21, bark="8a8478", rind="beech", seed=9, SIZE=(7.5, 7.5, 13), TRIS=32000, DENSITY=300),
            "birch": dict(leaf="elm", height=12, width=4.2, trunk=.11, bark="c6c2b6", rind="birch", seed=12, SIZE=(4.2, 4.2, 12), TRIS=26000, DENSITY=300)}


def make(f, leaf="beech", height=6.5, width=3.1, trunk=.085, colour=None, tip=None, bark="6f6557", seed=4, rind=None):
    f.plant(height, width, "tree", leaf=leaf, colour=colour, tip=tip, bark=bark, trunk=trunk, moss=.25, seed=seed, rind=rind)
