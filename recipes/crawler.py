"""Six-legged survey machine: legs that end in points, one arm with a claw, a turning eye. Another skeleton than robot.py, the same movements asked."""
SIZE = (1.26, 1.37, .87)
TRIS = 14000
SURFACE = "metal"
DENSITY = 620
CLOSE = [(.34, 0, .60, .50), (.10, .50, .45, .70)]
VARIANTS = {"sand": dict(colour="a8916c", SEED=1)}


def make(f, colour="59664f", rust=.25, wear=.65):
    paint = dict(look="paint", colour=colour, wear=wear, rust=rust, dirt=.7)
    steel = dict(look="steel", colour="5a5c5e", wear=.6, rust=rust * .6, dirt=.7)
    dark = dict(look="gunmetal", colour="2f3133", wear=.5, dirt=.7)
    rubber = dict(look="rubber", colour="1f1f1e", wear=.4, dirt=.7)

    # its joints: three legs a side, each its own way
    c = f.creature((0, 0, .46), tip=(.25, 0, .46))
    c.bone("head", (.16, 0, .60), tip=(.36, 0, .66))
    legs = {}
    for name, x, way in (("hind", -.27, -.75), ("mid", 0, 0), ("front", .27, .75)):
        out = (1 + way * way) ** .5
        at = lambda r, z: (x + way / out * r, .17 + r / out, z)
        legs[name] = [at(0, .46), at(.07, .46), at(.24, .66), at(.46, .30), at(.50, 0)]
        c.leg(name, legs[name], foot=False)
    c.arm("arm", [(.30, 0, .42), (.38, 0, .56), (.56, 0, .40), (.62, 0, .32)], "body", swing=.3, pair=False)
    for name, s in (("claw_up", 1), ("claw_low", -1)):
        c.bone(name, (.605 + .012 * s, 0, .34 + .012 * s), "arm_3", tip=(.68, 0, .26))
    c.tail("whip", [(-.28, -.09, .60), (-.31, -.09, .72), (-.35, -.09, .87)], sway=7, pair=False)

    # the hull: a long eight-sided box, a deck, louvres, a lamp under the nose
    top = [(-.36, -.13), (-.30, -.19), (.28, -.19), (.36, -.10), (.36, .10), (.28, .19), (-.30, .19), (-.36, .13)]
    hull = f.outline(top, .17, at=(0, 0, .465), plane="xy", name="hull")
    hull.cut([f.box(1, .2, .2, at=(0, s * .245, .52), rot=(s * 32, 0, 0)) for s in (1, -1)]).bevel(.012, 2)
    c.part(hull.cut([f.box(.012, .16, .03, at=(-.30 + .026 * i, 0, .537)) for i in range(5)]), **paint, name="hull")
    c.part(f.outline(f.rect2d(.24, .22, r=.03), .014, at=(-.045, 0, .555), plane="xy", name="deck").bevel(.004, 1), **paint, name="deck", on="hull")
    bolt = f.lathe([(.009, 0), (.009, .004), (.006, .007), (0, .007)], 8, name="bolt")
    c.part(bolt.at(*((x, y, .561, 0) for x in (-.145, .055) for y in (-.09, .09))), **steel, name="bolts", on="deck")
    c.part(f.outline(f.rect2d(.62, .20, r=.04), .05, at=(0, 0, .365), plane="xy", name="belly").bevel(.010, 1), **dark, name="belly", on="hull")
    c.part(f.tube([(-.31, .10, .545), (-.31, .10, .60), (-.16, .10, .60), (-.16, .10, .545)], .010, 10, bend=.025, name="rail"), **steel, both=True, name="rail", on="hull")
    c.part(f.lathe([(.030, 0), (.030, .030), (.025, .034), (0, .034)], 18, name="lamp").rot(0, 90, 0).move(.352, .062, .455), look="light", colour="ffe2b0", glow=2.5, dirt=0, both=True, name="lamp", on="hull")
    f.mark("S-3", (-.045, 0, .569), "top", height=.07, on="deck")
    f.part(f.lathe([(.026, .545), (.026, .572), (.014, .580), (.014, .600), (0, .600)], 14, name="foot").move(-.28, -.09, 0), **rubber, bone="body", name="mast foot", on="hull")
    f.part(f.tube([(-.28, -.09, .59), (-.31, -.09, .72), (-.35, -.09, .87)], [.005, .004, .0025], 6, name="whip"), **dark, bone=("whip_1", "whip_2"), name="whip", on="mast foot")

    # its eye, on a turning neck
    c.part(f.lathe([(.075, .548), (.075, .568), (.045, .578), (.045, .60), (0, .60)], 24, name="turret").move(.16, 0, 0), **dark, name="turret", on="hull")
    side = [(.075, .598), (.255, .598), (.275, .625), (.262, .690), (.200, .712), (.095, .700), (.065, .660)]
    head = f.outline(side, .17, name="head").bevel(.014, 2)
    c.part(head, **paint, bone="head", name="head", on="turret")
    for y, z, r, tint in ((.030, .655, .036, "0d2a30"), (-.048, .668, .018, "0b0c0d"), (-.048, .628, .014, "3a0d08")):
        f.part(f.lathe([(r, 0), (r, .030), (r * .84, .035), (r * .78, .030), (r * .78, .016), (0, .016)], 22, name="ring").rot(0, 90, 0).move(.258, y, z), **dark, bone="head", name="ring", on="head")
        f.part(f.lathe([(r * .77, .012), (r * .77, .018), (r * .5, .024), (0, .027)], 18, name="lens").rot(0, 90, 0).move(.258, y, z), "eye", tint, wear=0, dirt=0, smooth=80, bone="head", name="lens", on="ring")
    c.part(f.cyl(.030, .012, at=(.15, .083, .655), axis="y", segs=18, name="cap").bevel(.003, 1), **steel, bone="head", both=True, name="cap", on="head")

    # legs: a hip that turns, a thigh, a shin, a spike
    for name, p in legs.items():
        c.part(f.cyl(.046, .13, at=(p[0][0], p[0][1], .395), segs=18, name="hip").bevel(.005, 1), **dark, both=True, name="hip", on="hull")
        c.part(f.tube([p[0], p[1]], .032, 14, name="yoke"), **steel, bone=f"{name}_1", name="yoke", on="hip")
        n = c.long(f"{name}_2")
        c.part(c.hang(f.outline([(-.045, .035), (.040, .035), (.050, -.03), (.034, -n + .02), (.012, -n - .02), (-.030, -n - .010), (-.050, -.08)], .062, name="thigh").bevel(.009, 2), f"{name}_2"), **paint, bone=f"{name}_2", name=f"{name} thigh", on="yoke")
        # the axle of the knee lies across the leg
        way = (p[1][1] - p[0][1], -(p[1][0] - p[0][0]))
        k = .042 / (way[0] ** 2 + way[1] ** 2) ** .5
        for q, r in ((p[1], .036), (p[2], .034), (p[3], .027)):
            c.part(f.tube([(q[0] - way[0] * k, q[1] - way[1] * k, q[2]), (q[0] + way[0] * k, q[1] + way[1] * k, q[2])], r, 16, name="joint").bevel(.004, 1), **dark, bone=f"{name}_{2 if q is p[1] else 3 if q is p[2] else 4}", name="joint")
        n = c.long(f"{name}_3")
        c.part(c.hang(f.box(.040, .034, n, at=(0, 0, -n), name="shin").bevel(.006, 1), f"{name}_3"), **steel, bone=f"{name}_3", name=f"{name} shin", on="joint")
        c.part(c.hang(f.outline([(-.016, -.045), (.030, -.05), (.046, -.12), (.034, -n + .06), (-.012, -n + .05)], .058, at=(.004, 0, 0), name="greave").bevel(.007, 1), f"{name}_3"), **paint, bone=f"{name}_3", name=f"{name} greave", on=f"{name} shin")
        n = c.long(f"{name}_4")
        spike = f.lathe([(0, -n), (.010, -n + .004), (.022, -n + .06), (.026, -.10), (.020, -.01), (0, -.01)], 12, name="spike")
        c.part(c.hang(spike, f"{name}_4"), **steel, bone=f"{name}_4", name=f"{name} spike", on=("joint", "ground"))

    # the arm under the eye
    a = [(.30, 0, .42), (.38, 0, .56), (.56, 0, .40), (.62, 0, .32)]
    f.part(f.cyl(.036, .10, at=(.30, -.05, .42), axis="y", segs=18, name="shoulder").bevel(.004, 1), **dark, bone="body", name="shoulder", on="hull")
    for s in (1, -1):
        f.part(f.tube([(q[0], s * .030, q[2]) for q in a[:2]], .013, 12, cap="round", name="link"), **paint, bone="arm_1", name="link", on="shoulder")
    f.part(f.cyl(.026, .084, at=(.38, -.042, .56), axis="y", segs=16, name="elbow").bevel(.004, 1), **dark, bone="arm_1", name="elbow", on="link")
    f.part(f.tube([a[1], a[2]], [.021, .017], 14, name="fore"), **paint, bone="arm_2", name="fore", on="elbow")
    f.part(f.cyl(.024, .060, at=(.56, -.030, .40), axis="y", segs=16, name="wrist").bevel(.004, 1), **dark, bone="arm_2", name="wrist", on="fore")
    f.part(f.tube([(.565, 0, .393), (.605, 0, .34)], .021, 14, name="palm"), **steel, bone="arm_3", name="palm", on="wrist")
    hook = [(0, -.004), (.014, .006), (.060, .016), (.098, .002), (.096, -.004), (.060, .004), (.018, -.008)]
    for name, s in (("claw_up", 1), ("claw_low", -1)):
        jaw = f.outline([(x, s * (z + .012)) for x, z in hook][::s], .026, name=name).bevel(.002, 1).rot(0, 53, 0).move(.600, 0, .347)
        f.part(jaw, **steel, bone=name, name="claw", on="palm")

    c.hull(f.outline(top, .24, at=(0, 0, .46), plane="xy"))
    c.hull(f.box(.22, .18, .13, at=(.17, 0, .59)), bone="head")
    for name in legs:
        for i, r in ((2, .045), (3, .040), (4, .028)):
            c.hull(c.hang(f.box(r * 2, r * 2, c.long(f"{name}_{i}"), at=(0, 0, -c.long(f"{name}_{i}"))), f"{name}_{i}"), bone=f"{name}_{i}")
    c.hull(f.box(.34, .08, .24, at=(.47, 0, .32)), bone="arm_2")

    wide, shut = dict(claw_up=(0, -30, 0), claw_low=(0, 30, 0)), dict(claw_up=(0, 0, 0), claw_low=(0, 0, 0))
    c.act("attack", .8, [(0, {}), (.26, dict(arm=(.47, 0, .60), arm_point=(1, 0, -.2), **wide)), (.40, dict(arm=(.68, 0, .46), arm_point=(1, 0, -.1), **wide)), (.46, dict(arm=(.68, 0, .46), arm_point=(1, 0, -.1), **shut)), (.8, {})], hit=(.40, .46))
    c.act("sample", 3.0, [(0, {}), (.7, dict(arm=(.55, 0, .20), arm_point=(.25, 0, -1), head=(0, 24, 0), **wide)), (1.1, dict(arm=(.55, 0, .165), arm_point=(.25, 0, -1), head=(0, 26, 0), **shut)), (2.0, dict(arm=(.56, 0, .56), arm_point=(.5, 0, 1), head=(0, 6, 0), **shut)), (3.0, {})])
    c.moves(walk=.7, run=1.9)
