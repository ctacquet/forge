"""20 litre jerrycan, green paint chipped to the metal."""
SIZE = (.345, .165, .470)
TRIS = 7000
SURFACE = "metal"
DENSITY = 1100
CLOSE = [(.02, .0825, .34, .2), (.13, 0, .42, .16)]
VARIANTS = {"sand": dict(colour="a8916c", wear=.6, rust=.45), "rusty": dict(colour="59604a", wear=.8, rust=1.0, SEED=2), "red": dict(colour="8c2a20", wear=.5, rust=.25, SEED=1)}

# written before the shapes: name, how many, size of one, middle of them all, colour, look
PARTS = [
    ("body", 1, (.340, .165, .464), (.000, .000, .235), "4a5238", "paint"),
    ("seam", 1, (.345, .005, .470), (.000, .000, .235), "4a5238", "paint"),
    ("handle", 3, (.207, .017, .071), (-.007, .000, .431), "4a5238", "paint"),
    ("neck", 2, (.052, .050, .041), (.133, .000, .399), "4a5238", "paint"),
    ("cap", 1, (.051, .049, .041), (.146, .000, .423), "55554f", "steel"),
    ("cheek", 2, (.084, .003, .047), (.130, .000, .426), "55554f", "steel"),
    ("lid", 1, (.071, .054, .036), (.135, .000, .432), "55554f", "steel"),
    ("pin", 1, (.008, .064, .008), (.156, .000, .414), "55554f", "steel"),
    ("hinge", 1, (.025, .024, .052), (.095, .000, .423), "55554f", "steel"),
    ("lever", 1, (.058, .022, .038), (.147, .000, .431), "55554f", "steel"),
]


def make(f, colour="4a5238", wear=.55, rust=.35, words="FUEL 20 L"):
    paint = dict(look="paint", colour=colour)
    side = [(-.170, .003), (.170, .003), (.170, .362), (.092, .406), (-.048, .407), (-.0785, .449), (-.100, .467), (-.150, .467), (-.170, .440)]

    def corners(solid):                                                     # wide at the foot in front, tighter elsewhere
        def across(e):
            return abs(e.verts[0].co.x - e.verts[1].co.x) + abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5
        solid.bevel(.045, 6, lambda e: across(e) and e.verts[0].co.z < .01 and e.verts[0].co.x > .1)
        return solid.bevel(.028, 5, lambda e: across(e) and e.calc_face_angle(0) > .3)
    round_ = corners(f.outline(side, .165, name="body"))
    body = round_.bevel(.012, 3, lambda e: all(abs(abs(v.co.y) - .0825) < 1e-4 for v in e.verts))
    for s in (-1, 1):                                                       # the pressed cross and its middle panel
        press = f.box(.123, .012, .153, name="cross").move(.013, 0, .1225).bevel(.018, 3, "y")
        for (x0, z0), (x1, z1) in (((.156, .332), (.060, .268)), ((-.147, .404), (-.050, .262)), ((.142, .040), (.062, .142)), ((-.144, .050), (-.040, .138))):
            dx, dz = x1 - x0, z1 - z0
            n = f.math.hypot(dx, dz)
            ux, uz = -dz / n * .012, dx / n * .012
            xm, zm = x0 + dx * .4, z0 + dz * .4
            arm = f.outline([(x0 + ux * .4, z0 + uz * .4), (xm + ux * .75, zm + uz * .75), (x1 + ux, z1 + uz),
                             (x1 - ux, z1 - uz), (xm - ux * .75, zm - uz * .75), (x0 - ux * .4, z0 - uz * .4)], .012, name="arm")
            arm.warp(lambda x, y, z, a=x0, b=z0: (x, y * (.12 if f.math.hypot(x - a, z - b) < .008 else 1), z))      # it fades into the sheet
            press.add(arm)
        press.cut(f.box(.083, .03, .107, name="panel").move(.013, 0, .1455).bevel(.012, 3, "y"))
        press.bevel(.005, 1, lambda e: all(abs(v.co.y) > .0059 for v in e.verts) and e.calc_face_angle(0) > .8)      # sloping sides
        body.cut(press.move(0, s * .0825, 0))
    f.part(body, **paint, wear=wear, rust=rust, name="body", smooth=30)
    seam = [(x + (.0025 if x > 0 else -.0025), z + (.003 if z > .37 else 0 if z > .1 else -.003)) for x, z in side]
    ring = corners(f.outline(seam, .005, name="seam"))
    ring.cut(f.outline([(x * .95, .010 + z * .955) for x, z in side], .02).bevel(.04, 5, "y"))      # only its rim shows
    f.part(ring, **paint, wear=wear * 1.4, rust=rust * 1.2, name="seam", on=("body", "ground"))
    for y in (-.056, 0, .056):                                              # three handles, from the slope to the air chamber behind
        f.part(f.tube([(.089, y, .398), (.070, y, .4575), (-.110, y, .4585)], .0085, 12, bend=.022), **paint, wear=wear * 1.4, rust=rust, name="handle", on="body")
    neck = [f.cyl(.024, .028, at=(0, 0, -.006), name="neck"), f.cyl(.0265, .010, at=(0, 0, .0215)).bevel(.003, 2)]
    cap = f.cyl(.0245, .020, at=(0, 0, .0305), name="cap").bevel(.003, 2, "top")
    for s in [*neck, cap]:
        s.rot(y=31).move(.126, 0, .3885)
    f.part(neck, **paint, wear=wear * 1.4, rust=rust, name="neck", on="body")
    clamp = dict(look="steel", colour="55554f", wear=.7, rust=rust)
    f.part(cap, **clamp, name="cap", on="neck")
    cheek = [(.150, .403), (.166, .405), (.1725, .418), (.163, .4305), (.135, .4415), (.096, .450), (.088, .444), (.112, .425)]
    for y in (-.0265, .0265):
        f.part(f.outline(cheek, .003, at=(0, y, 0)).bevel(.0007, 1), **clamp, name="cheek", on="lid")
    lid = [(.1715, .4195), (.1625, .4315), (.135, .4425), (.100, .4502), (.100, .446), (.135, .4335), (.158, .420), (.166, .413)]
    f.part(f.outline(lid, .0535).bevel(.001, 1), **clamp, name="lid", on="cap")
    f.part(f.cyl(.004, .064, at=(.156, -.032, .4145), axis="y", segs=12), **clamp, name="pin", on="cheek")
    f.part(f.outline([(.108, .396), (.090, .402), (.082, .440), (.086, .449), (.103, .4488)], .024).bevel(.002, 1), **clamp, name="hinge", on=("body", "lid"))
    lever = [(.176, .412), (.1735, .4165), (.1665, .433), (.136, .4465), (.118, .4500), (.118, .4465), (.135, .443), (.164, .430), (.171, .414)]
    f.part(f.outline(lever, .022).bevel(.0008, 1), **clamp, name="lever", on="lid")
    for side_, y in (("left", .0825), ("right", -.0825)):
        f.mark(words, (.012, y, .345), side_, height=.023, colour="b9b498", wear=wear, on="body")
    f.hull(f.outline([(-.170, 0), (.170, 0), (.170, .362), (.092, .41), (-.170, .411)], .165), f.box(.27, .135, .06, at=(-.035, 0, .41)))
