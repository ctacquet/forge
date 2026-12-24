"""20 litre jerrycan, green paint chipped to the metal."""
SIZE = (.357, .165, .497)
TRIS = 4500
SURFACE = "metal"
DENSITY = 1100


def make(f):
    side = [(-.172, 0), (.172, 0), (.172, .40), (.10, .445), (-.172, .445)]
    body = f.outline(side, .165).bevel(.035, 4, "y").bevel(.02, 3, lambda e: all(abs(abs(v.co.y) - .0825) < 1e-4 for v in e.verts))
    for s in (-1, 1):                                                       # the cross pressed in both faces
        for a in (47, -47):
            body.cut(f.box(.34, .024, .022, rot=(0, a, 0), name="cross").move(-.011 * (1 if a > 0 else -1) * .73, s * .0825, .215 - .0075).bevel(.007, 2))
    f.part(body, "paint", "4a5238", wear=.55, rust=.35)
    seam = [(-.175, 0), (.175, 0), (.175, .4014), (.1009, .448), (-.175, .448)]
    f.part(f.outline(seam, .006).bevel(.036, 4, "y"), "paint", "4a5238", wear=.8, rust=.4)
    for y in (-.045, 0, .045):
        f.part(f.tube([(-.10, y, .43), (-.10, y, .4895), (.05, y, .4895), (.05, y, .43)], .0075, 8, bend=.025), "paint", "4a5238", wear=.8)
    neck = [f.cyl(.026, .05, name="neck"), f.cyl(.031, .012, at=(0, 0, .046)).bevel(.002, 1)]
    cap = [f.cyl(.029, .014, at=(0, 0, .0585)).bevel(.004, 2, "top"), f.box(.066, .012, .007, at=(.004, 0, .070)).bevel(.002, 1),
           f.box(.018, .022, .02, at=(-.032, 0, .05)).bevel(.002, 1)]
    for s in neck + cap:
        s.rot(y=38).move(.112, 0, .407)
    f.part(neck, "paint", "4a5238", wear=.8)
    f.part(cap, "steel", "4a4a47", wear=.7, rust=.3)
    f.hull(f.outline(side, .165), f.box(.17, .10, .06, at=(-.025, 0, .437)))
