"""Woven basket."""
TRIS = 16000
SURFACE = "wood"


def make(f):
    weave, stakes, rim, bottom = f.basket(.17, .24)
    f.part(weave, "wood", "a07c4c", wear=.3, dirt=.5)
    f.part(stakes, "wood", "7c5c36", wear=.3, dirt=.5)
    f.part(rim, "wood", "8a6840", wear=.5, dirt=.3)
    f.part(bottom, "wood", "7c5c36", dirt=.6)
