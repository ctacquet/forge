"""Service pistol, a matte grey slide on a blued frame, with walnut grips: fires, aims and reloads in both hands."""
SIZE = (.2165, .0385, .1455)
TRIS = 9000
SURFACE = "metal"
DENSITY = 5200              # it is seen thirty centimetres from the eye
WEAR_WIDTH = .0011
CLOSE = [(.03, -.02, .115, .13), (-.03, .02, .05, .12)]

WEB = (-.0395, 0, .0985)     # where the hollow of the hand is
SLIDE = .1095                # the foot of the slide


def make(f, metal="35383d", wood="5b3620", slide="8b8d8a"):
    steel = dict(look="gunmetal", colour=metal, wear=.85, dirt=.25)
    bare = dict(look="paint", colour=slide, wear=.55, dirt=.45)            # a matte grey finish: bare metal under trees mirrors them, and is black
    bright = dict(look="steel", colour="8d8f92", wear=.5, dirt=.3)
    grip = dict(look="wood", colour=wood, wear=.45, dirt=.4)
    f.bone("slide", (0, 0, SLIDE), apart=True)
    f.bone("hammer", (-.0400, 0, .1085), apart=True)
    f.bone("trigger", (.0330, 0, .1010), apart=True)
    f.bone("magazine", (-.012, 0, .05), tip=(-.0300, 0, .001), apart=True)

    # the frame: rails, dust cover and handle in one outline, hollow for the magazine
    side = f.poly2d((-.0440, SLIDE), (.1420, SLIDE), (.1420, .0975), (.1360, .0940), (.0600, .0920), (.0265, .0900), (.0170, .0820), (.0020, .0060), (-.0530, .0060),
                    (-.0535, .0110), (-.0370, .0790), (-.0385, .0900), (-.0500, .1020), (-.0500, .1055)).fillet(.0022)
    frame = f.outline(side, .0225, name="frame").bevel(.0022, 2)
    frame.cut(f.outline([(-.0420, -.01), (-.0065, -.01), (.0125, .0790), (-.0225, .0790)], .0145))
    f.part(frame, name="frame", **steel)
    # the bow round the trigger
    bow = [(.0230, 0, .0905), (.0215, 0, .0790), (.0290, 0, .0695), (.0480, 0, .0675), (.0590, 0, .0740), (.0610, 0, .0935)]
    f.part(f.sweep(f.rect2d(.0100, .0032, r=.0010), bow, bend=.007, up=(1, 0, 0), name="guard"), **steel)
    f.part(f.outline(f.poly2d((.0310, .1000), (.0375, .1000), (.0395, .0880), (.0430, .0770), (.0405, .0755), (.0355, .0850)).fillet(.0014), .0068, name="trigger").bevel(.0012), bone="trigger", **bright)

    # grips: two walnut plates with a screw at each end and fine grooves
    plate = f.poly2d((-.0330, .0840), (.0125, .0790), (-.0020, .0130), (-.0475, .0130), (-.0350, .0660)).fillet(.004)
    for y in (-1, 1):
        w = f.outline(plate, .0060, at=(0, y * .0136, 0), name="grip").bevel(.0022, 3)
        w.cut([f.box(.0600, .0012, .0011, at=(-.018, y * .0168, .0255 + i * .0048), rot=(0, 24, 0)) for i in range(10)])
        f.part(w, **grip)
        for x, z in ((-.0120, .0735), (-.0290, .0195)):
            screw = f.cyl(.0033, .0024, at=(x, y * .0148, z), axis="y", segs=16, name="screw").bevel(.0005, 1)
            if y < 0:
                screw.move(0, -.0024, 0)
            screw.cut(f.box(.0080, .0012, .0009, at=(x, y * .0172, z - .00045), rot=(0, 30, 0)))
            f.part(screw, **bright)

    # the slide: a rounded top, a window on the right, grooves for the fingers
    end, tip = -.0480, .1600
    section = f.poly2d((-.0118, 0), (.0118, 0), (.0118, .0170), (.0085, .0235), (.0045, .0258), (-.0045, .0258), (-.0085, .0235), (-.0118, .0170)).fillet(.0016)
    top = f.outline(section, tip - end, at=((tip + end) / 2, 0, SLIDE + .0004), plane="yz", name="slide").bevel(.0011, 1)
    cuts = [f.box(.0420, .0120, .0110, at=(.0560, -.0098, SLIDE + .0125)), f.box(.0420, .0200, .0060, at=(.0560, -.0058, SLIDE + .0190)),
            f.cyl(.0083, .03, at=(tip - .02, 0, SLIDE + .0125), axis="x", segs=28), f.cyl(.0060, .024, at=(tip - .020, 0, SLIDE + .0035), axis="x", segs=20),
            f.box(.0130, .0080, .0150, at=(end + .003, 0, SLIDE - .002))]
    cuts += [f.box(.0014, .0030, .0170, at=(end + .0075 + i * .0032, y * .0124, SLIDE + .0025), rot=(0, 8, 0)) for i in range(9) for y in (-1, 1)]
    cuts += [f.box(.0014, .0030, .0120, at=(.1180 + i * .0032, y * .0124, SLIDE + .0025), rot=(0, 8, 0)) for i in range(6) for y in (-1, 1)]
    cuts += [f.box(.2, .0012, .0011, at=(.056, y * .0121, SLIDE + .0163)) for y in (-1, 1)]                    # a line along each flank, and five on top, so that it does not shine in the eye
    cuts += [f.box(.1560, .0009, .0016, at=(.0570, -.0032 + i * .0016, SLIDE + .0252)) for i in range(5)]
    f.part(top.cut(cuts), bone="slide", name="slide", **bare)
    f.mark("FORGE ARMS  .45 CAL", (.0560, .0120, SLIDE + .0098), "left", height=.0042, colour="2b2c2e", wear=.25, stencil=False, on="slide")
    f.mark("N 20417", (.0980, -.0115, .0995), "right", height=.0032, colour="9a9c9e", wear=.25, stencil=False, on="frame")
    barrel = f.cyl(.0074, .1900, at=(tip - .1870, 0, SLIDE + .0125), axis="x", segs=28, name="barrel").bevel(.0008, 1)
    barrel.cut(f.cyl(.0047, .06, at=(tip - .05, 0, SLIDE + .0125), axis="x", segs=20))
    f.part(barrel, **bright)
    f.part(f.box(.0360, .0130, .0100, at=(.0545, 0, SLIDE + .0098), name="chamber").bevel(.0018, 2), **bright)
    f.part(f.cyl(.0052, .0300, at=(tip - .0290, 0, SLIDE + .0035), axis="x", segs=20, name="plug").bevel(.0008, 1), bone="slide", **steel)
    # sights: a blade in front, a notch behind
    f.part(f.outline(f.poly2d((.1440, 0), (.1545, 0), (.1525, .0052), (.1490, .0052)), .0030, at=(0, 0, SLIDE + .0252), name="blade").bevel(.0004, 1), bone="slide", **steel)
    rear = f.outline(f.poly2d((-.0420, 0), (-.0290, 0), (-.0330, .0058), (-.0420, .0058)), .0150, at=(0, 0, SLIDE + .0252), name="notch").bevel(.0006, 1)
    f.part(rear.cut(f.box(.03, .0034, .01, at=(-.036, 0, SLIDE + .0252 + .0024))), bone="slide", **steel)

    for x, y, z in ((-.0424, -.0048, .0024), (-.0424, .0048, .0024), (.1446, 0, .0032)):                       # three white dots to aim by
        f.part(f.cyl(.0011, .0006, at=(x, y, SLIDE + .0252 + z), axis="x", segs=14, name="dot"), "plastic", "e4e1d2", wear=.1, dirt=.2, bone="slide", name="dot")
    f.part(f.box(.0300, .0016, .0034, at=(.0180, -.0118, SLIDE + .0120), name="extractor").bevel(.0004, 1), bone="slide", **bright)

    # hammer, tang, levers, pins
    spur = f.poly2d((-.0425, .1040), (-.0360, .1045), (-.0375, .1140), (-.0465, .1245), (-.0545, .1270), (-.0560, .1240), (-.0490, .1190), (-.0455, .1120)).fillet(.0012)
    f.part(f.outline(spur, .0066, name="hammer").bevel(.0009, 2), bone="hammer", **steel)
    tang = f.poly2d((-.0360, .1050), (-.0360, .0960), (-.0440, .0965), (-.0560, .1015), (-.0565, .1040), (-.0470, .1050)).fillet(.0012)
    f.part(f.outline(tang, .0165, name="tang").bevel(.0024, 3), **steel)
    f.part(f.outline(f.poly2d((-.0390, .1010), (-.0230, .1035), (-.0135, .1040), (-.0135, .1075), (-.0400, .1075)).fillet(.0012), .0036, at=(0, .0127, 0), name="safety").bevel(.0007, 1), **steel)
    f.part(f.outline(f.poly2d((.0140, .1015), (.0440, .1035), (.0440, .1080), (.0260, .1080), (.0140, .1060)).fillet(.0012), .0034, at=(0, .0126, 0), name="catch").bevel(.0007, 1), **steel)
    f.part(f.cyl(.0038, .0040, at=(.0170, .0105, .0885), axis="y", segs=18, name="release").bevel(.0007, 1), **steel)
    for x, z in ((-.0330, .1005), (.0410, .1040)):
        f.part(f.cyl(.0021, .0232, at=(x, -.0116, z), axis="y", segs=12, name="pin").bevel(.0004, 1), **bright)

    # the magazine, its foot plate, and the round one sees on top of it
    body = f.outline([(-.0408, .0040), (-.0078, .0040), (.0100, .0880), (-.0230, .0880)], .0128, name="magazine").bevel(.0016, 1)
    f.part(body, bone="magazine", **bright)
    f.part(f.outline(f.poly2d((-.0500, 0), (-.0020, 0), (-.0010, .0050), (-.0490, .0050)).fillet(.0012), .0200, name="foot").bevel(.0012, 1), bone="magazine", **steel)
    f.part(f.lathe([(.0048, 0), (.0048, .0190), (.0042, .0215), (.0044, .0220), (.0036, .0270), (.0014, .0300), (0, .0304)], 16, name="round").rot(0, 84, 0).move(-.0170, 0, .0905), "steel", "b08a3c", wear=.3, dirt=.1, bone="magazine")

    f.hull(f.box(.2100, .0240, .0360, at=(.0550, 0, .0990)), f.outline([(-.0530, 0), (.0020, 0), (.0200, .0990), (-.0420, .0990)], .0300))

    h = f.held("pistol", grip=WEB, trigger=(.0412, 0, .0830), muzzle=(tip, 0, SLIDE + .0125), eject=(.050, -.012, SLIDE + .0180), sight=(-.0360, 0, SLIDE + .0308))
    h.fire(slide="slide", back=.034, hammer=("hammer", -38), trigger=("trigger", 12))
    h.reload("magazine", way=(-.21, 0, -1), out=.13, seconds=1.8)
