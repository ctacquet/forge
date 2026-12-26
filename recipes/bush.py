"""Wild bush, chest high: one walks through it, only its foot is solid."""
SIZE = (1.6, 1.6, 1.25)
TRIS = 5000
SURFACE = "wood"
VARIANTS = {"willow": dict(leaf="long", colour="66763f", tip="a5ad72", SEED=2)}


def make(f, leaf="broad", colour="3f5c27", tip="7f9040"):
    f.plant(1.25, 1.6, "bush", leaf=leaf, colour=colour, tip=tip, seed=3)
