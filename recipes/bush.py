"""Wild bush, chest high: one walks through it, only its foot is solid."""
SIZE = (1.6, 1.6, 1.25)
TRIS = 7000
SURFACE = "wood"
VARIANTS = {"willow": dict(leaf="willow", colour="5b6b3a", tip="93a068", SEED=2)}


def make(f, leaf="elm", colour=None, tip=None):
    f.plant(1.25, 1.6, "bush", leaf=leaf, colour=colour, tip=tip, seed=3)
