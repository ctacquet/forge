"""Dented steel canteen in a leather sleeve, with a cap on a hinge: drunk from in one hand."""
SIZE = (.0895, .0795, .2275)
TRIS = 9000
SURFACE = "metal"
DENSITY = 3200
WEAR_WIDTH = .0016
CLOSE = [(.0, .0, .200, .11), (.02, -.02, .080, .15)]
R = .0360


def make(f, metal="8f9496", leather="5a3a22"):
    steel = dict(look="steel", colour=metal, photo="brushed", wear=.35, dirt=.08)
    skin = dict(look="leather", colour=leather, wear=.7, dirt=.5)
    m = f.math
    f.bone("cap", (-.0222, 0, .2026), apart=True)

    body = f.lathe([(0, .0030), (R * .80, .0025), (R * .93, .0040), (R, .0110), (R, .1500), (R * .985, .1580), (R * .90, .1690), (R * .72, .1785), (.0215, .1840), (.0190, .1880), (.0185, .2010),
                    (.0150, .2015), (.0145, .1880), (0, .1870)], 36, name="body")
    f.part(body.dent((R + .004, -.012, .146, .020, .0050)), **steel)
    for z in (.1900, .1945):                             # the thread, and the lip
        f.part(f.sweep(f.circle2d(.0011, segs=6), [(.0188 * m.cos(2 * m.pi * i / 24), .0188 * m.sin(2 * m.pi * i / 24), z) for i in range(24)], closed=True, name="thread"), **steel)

    # the sleeve, sewn on one side, and its two straps with their buckles
    sleeve = f.lathe([(R + .0004, .0100), (R + .0030, .0104), (R + .0034, .0140), (R + .0034, .1130), (R + .0028, .1165), (R + .0004, .1168)], 36, name="sleeve")
    f.part(sleeve, **skin)
    f.part(f.box(.0050, .0100, .1000, at=(-R - .0036, 0, .0125), name="seam").bevel(.0014, 2), **skin)
    for i in range(13):
        f.part(f.box(.0016, .0060, .0014, at=(-R - .0064, 0, .0185 + i * .0072), rot=(18, 0, 0), name="stitch"), "burlap", "c2ad84", wear=.2, dirt=.5)
    for z in (.0280, .0960):
        ring = [((R + .0046) * m.cos(2 * m.pi * i / 36), (R + .0046) * m.sin(2 * m.pi * i / 36), z) for i in range(36)]
        f.part(f.sweep(f.rect2d(.0026, .0130, r=.0008), ring, closed=True, name="strap"), **dict(skin, colour="3c2516"))
        way = f.rect2d(.0190, .0190, r=.0030)
        way.cut(f.rect2d(.0130, .0130, r=.0016))
        f.part(f.outline(way, .0028, at=(R + .0062, 0, z), plane="yz", name="buckle").bevel(.0006, 1), "steel", "b09a5c", wear=.6, dirt=.4)
        f.part(f.box(.0022, .0120, .0022, at=(R + .0070, .0030, z - .0011), name="tongue"), "steel", "b09a5c", wear=.6, dirt=.4)

    # the cap: ribbed, with a ring to hang it by, turning on a hinge behind
    cap = f.lathe([(.0205, .2020), (.0212, .2028), (.0212, .2150), (.0195, .2172), (.0100, .2185), (0, .2187)], 96, name="cap")
    cap.cut([f.cyl(.0008, .0105, at=(.0215 * m.cos(a), .0215 * m.sin(a), .2030), segs=8) for a in (2 * m.pi * (i + .5) / 48 for i in range(48))])
    f.part(cap, bone="cap", **steel)
    ring = [(-.0085 * m.cos(m.pi * i / 10), 0, .2175 + .0085 * m.sin(m.pi * i / 10)) for i in range(11)]
    f.part(f.tube(ring, .0016, 8, name="ring"), bone="cap", **steel)
    f.part(f.box(.0060, .0110, .0120, at=(-.0225, 0, .2030), name="leaf").bevel(.0012, 1), bone="cap", **steel)
    f.part(f.box(.0050, .0100, .0170, at=(-.0215, 0, .1850), name="arm").bevel(.0012, 1), **steel)
    f.part(f.cyl(.0024, .0150, at=(-.0222, -.0075, .2026), axis="y", segs=12, name="axle").bevel(.0005, 1), **steel)

    f.hull(f.cyl(R + .006, .19, segs=12), f.cyl(.022, .04, at=(0, 0, .1850), segs=10))
    h = f.held("item", grip=(0, 0, .072))
    shut, open_ = {"cap": (0, 0, 0)}, {"cap": (0, -140, 0)}
    h.use(mouth=(.006, 0, .2015), seconds=2.8, tip=100, moves=[(0, shut), (.10, shut), (.38, open_), (2.35, open_), (2.55, shut), (2.8, shut)])
