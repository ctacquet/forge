"""Wooden inn sign on an iron bracket: two short chains hold it, a longer one hangs in a curve."""
SIZE = None
TRIS = 9000
SURFACE = "wood"
DENSITY = 900
VARIANTS = {"garage": dict(text="GARAGE")}


def make(f, text="TAVERN"):
    iron = dict(look="gunmetal", wear=.6, rust=.5)
    f.part(f.box(.02, .10, .34, at=(0, 0, 1.0), name="plate").bevel(.003, 1), **iron, name="plate")
    f.part(f.box(.86, .022, .022, at=(.435, 0, 1.24), name="arm").bevel(.003, 1), **iron, name="arm", on="plate")
    board = f.outline(f.rect2d(.60, .32, r=.03), .03, at=(.47, .015, .86), plane="xz", name="board").bevel(.004, 1)
    f.part(board, "wood", "6b4c30", wear=.7, dirt=.6, name="board", on="ring")
    for x in (.25, .69):
        f.part(f.chain([(x, 0, 1.243), (x, 0, 1.013)], .05, .0045), **iron, name="ring", on="arm")
    swag = f.hang((.25, 0, 1.236), (.69, 0, 1.236), .18)
    f.part(f.chain(swag, .04, .0035), **iron, name="swag", on="arm")
    for side, y in (("left", .016), ("right", -.016)):
        f.mark(text, (.47, y, .86), side, height=.078, colour="d8c48a")
    f.hull(f.box(.62, .04, .34, at=(.47, 0, .69)), f.box(.88, .03, .03, at=(.43, 0, 1.235)))
