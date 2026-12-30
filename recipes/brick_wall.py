"""Low brick wall that an iron ball breaks through."""
SIZE = (1.41, 1.52, .72)
TRIS = 9000
SURFACE = "default"
DENSITY = 500
VARIANTS = {"rubble": dict(standing=False, SIZE=None)}      # where the bricks end is not known to the millimetre

BRICK = (.105, .215, .065)
ROWS = 11
LONG = 7


def make(f, brick="8a4a36", standing=True):
    r = f.random
    x, y, z = BRICK
    wall = []
    for row in range(ROWS):
        for i in range(LONG + row % 2):
            half = row % 2 and i in (0, LONG)                # the ends of every other row are half a brick
            wide = y / 2 - .001 if half else y
            at = (i - LONG / 2 + (.5 if row % 2 == 0 else 0)) * (y + .002)
            at += (y / 4 + .0005) * (1 if i == 0 else -1) if half else 0
            wall.append(f.box(x, wide, z, at=(r.uniform(-.002, .002), at, row * (z + .0005)), name="brick"))
    ball = f.lathe([(.16 * f.math.sin(f.math.pi * i / 10), .16 - .16 * f.math.cos(f.math.pi * i / 10)) for i in range(11)], 20, at=(-1.2, 0, 0), name="ball")
    ball.throw(speed=(4.5, .2, 1.5), mass=130, friction=.9)     # from the ground, a little upwards
    fallen = f.drop(wall, ball, density=1900, friction=.7, bounce=.05, seconds=4, clip="fall" if standing else None)
    for one in fallen:
        solid, bone = one if standing else (one, "root")
        if solid is ball:
            f.hull(solid, bone=bone)
            f.part(solid, "steel", "3b3c3d", rust=.5, wear=.6, name="ball", on="ground", bone=bone)
            continue
        f.hull(solid.copy(), bone=bone)                      # a plain box to bump into, before its edges are rounded
        light = r.uniform(.82, 1.18)
        tone = "".join(f"{min(255, int(int(brick[k:k + 2], 16) * light)):02x}" for k in (0, 2, 4))
        f.part(solid.bevel(.004, 1), "concrete", tone, wear=.3, dirt=.5, name="brick", bone=bone)
