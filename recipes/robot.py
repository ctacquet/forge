"""Mine robot of the seventies, nobody inside: two legs, two arms, grippers, pistons. Stands, walks, runs, jumps, strikes, greets, falls; can be played as."""
SIZE = (.47, .97, 2.02)
TRIS = 16000
SURFACE = "metal"
DENSITY = 620
CLOSE = [(.15, 0, 1.68, .46), (.05, .42, .90, .62)]
VARIANTS = {"grey": dict(colour="6f7674", SEED=1), "rusty": dict(rust=.8, wear=.9, SEED=2)}


def make(f, colour="b5832a", rust=.45, wear=.85):
    paint = dict(look="paint", colour=colour, wear=wear, rust=rust, dirt=.85)
    steel = dict(look="steel", colour="55585a", wear=.6, rust=rust * .6, dirt=.7)
    dark = dict(look="gunmetal", colour="303234", wear=.5, dirt=.6)
    rubber = dict(look="rubber", colour="1f1f1e", wear=.4, dirt=.6)

    # its joints
    c = f.creature((0, 0, 1.02))
    c.bone("chest", (0, 0, 1.15), tip=(0, 0, 1.5))
    c.bone("neck", (0, 0, 1.585), "chest")
    c.bone("head", (.01, 0, 1.66), "neck", tip=(.01, 0, 1.88))
    c.leg("leg", [(0, .155, .97), (.055, .170, .55), (-.045, .175, .135), (.02, .175, 0)], toe=.17, heel=.13)
    c.arm("arm", [(-.01, .335, 1.445), (-.05, .400, 1.150), (.035, .425, .850), (.055, .425, .680)])
    c.bone("grip", (.095, .425, .765), "arm_3", tip=(.10, .425, .66))
    c.bone("thumb", (.000, .425, .765), "arm_3", tip=(.0, .425, .66))
    c.tail("antenna", [(-.06, .125, 1.80), (-.075, .125, 1.92), (-.09, .125, 2.02)], "head", sway=5, pair=False)
    c.piston("calf", ("leg_2", (-.115, .175, .24)), ("leg_1", (-.060, .165, .72)))
    c.piston("lift", ("arm_2", (.020, .405, 1.085)), ("arm_1", (.052, .355, 1.345)))

    # hips: a block, its axle, a plate in front, the bellows of the waist
    c.part(f.outline([(-.10, .915), (.10, .915), (.125, .97), (.125, 1.055), (-.125, 1.055), (-.125, .97)], .21, name="hips").bevel(.010, 2), **paint, name="hips")
    c.part(f.cyl(.052, .30, at=(0, -.15, .97), axis="y", segs=20, name="axle"), **steel, name="axle", on="hips")
    c.part(f.outline(f.rect2d(.13, .085, r=.015), .012, at=(.128, 0, 1.012), plane="yz", name="plate").bevel(.003, 1), **dark, name="plate", on="hips")
    rings = [(.098, 1.045)] + [(r, 1.052 + i * .0125) for i, r in enumerate((.118, .098) * 4 + (.118,))] + [(.098, 1.165)]
    f.part(f.lathe(rings, 24, name="bellows").scale(1, 1.12, 1), **rubber, bone=("body", "chest"), name="bellows", on="hips")

    # trunk: wide at the shoulders, a door in front, louvres, two bottles and an exhaust behind
    front = [(-.165, 1.155), (.165, 1.155), (.255, 1.30), (.255, 1.52), (.205, 1.575), (-.205, 1.575), (-.255, 1.52), (-.255, 1.30)]
    trunk = f.outline(front, .30, plane="yz", name="trunk")
    trunk.cut([f.box(.10, .8, .2, at=(.165, 0, 1.10), rot=(0, 24, 0)), f.box(.12, .8, .2, at=(.17, 0, 1.545), rot=(0, 28, 0))])
    trunk.bevel(.014, 2)
    slots = [f.box(.05, .12, .010, at=(.150, -.125, 1.300 + .024 * i), rot=(0, -20, 0)) for i in range(5)]
    c.part(trunk.cut(slots), **paint, bone="chest", name="trunk", on="bellows")
    door = f.outline(f.rect2d(.19, .20, r=.022), .016, at=(.154, .085, 1.40), plane="yz", name="door").bevel(.004, 2)
    c.part(door, **paint, bone="chest", name="door", on="trunk")
    for z in (1.335, 1.465):
        f.part(f.cyl(.008, .034, at=(.161, .184, z - .017), segs=10, name="hinge"), **steel, bone="chest", name="hinge", on="door")
    f.part(f.tube([(.160, .012, 1.375), (.182, .012, 1.375), (.182, .012, 1.425), (.160, .012, 1.425)], .006, 8, bend=.008, name="handle"), **steel, bone="chest", name="handle", on="door")
    f.part(f.lathe([(.034, 0), (.034, .012), (.027, .016), (.026, .010), (0, .010)], 20, name="gauge").rot(0, 90, 0).move(.147, -.125, 1.475), **steel, bone="chest", name="gauge", on="trunk")
    f.part(f.lathe([(.040, 1.555), (.092, 1.558), (.092, 1.590), (.070, 1.600), (.040, 1.600)], 24, name="collar"), **dark, bone="chest", name="collar", on="trunk")
    for y in (.085, -.085):
        f.part(f.tube([(-.200, y, 1.235), (-.200, y, 1.500)], .062, 20, cap="round", name="bottle"), **steel, bone="chest", name="bottle", on="trunk")
        for z in (1.275, 1.455):
            f.part(f.lathe([(.0635, 0), (.0665, .002), (.0665, .020), (.0635, .022)], 20, name="strap").move(-.200, y, z), **dark, bone="chest", name="strap", on="bottle")
    pipe = f.tube([(-.13, -.185, 1.36), (-.185, -.185, 1.36), (-.185, -.185, 1.70)], .022, 14, bend=.035, name="exhaust")
    f.part(pipe.cut(f.cyl(.017, .05, at=(-.185, -.185, 1.665), segs=14)), look="steel", colour="4a3d33", wear=.3, rust=.7, bone="chest", name="exhaust", on="trunk")
    f.mark("07", (.162, .085, 1.44), "front", height=.055, on="door")

    # neck and head: a wide helmet, one big lens, a small lamp
    f.part(f.lathe([(.050, 1.585), (.066, 1.592), (.052, 1.600), (.066, 1.610), (.052, 1.620), (.066, 1.630), (.052, 1.640), (.050, 1.665)], 20, name="neck"), **rubber, bone="neck", name="neck", on="collar")
    side = [(-.125, 1.665), (.115, 1.655), (.135, 1.70), (.128, 1.785), (.085, 1.845), (-.03, 1.862), (-.115, 1.825), (-.135, 1.75)]
    head = f.outline(side, .27, name="head").bevel(.022, 3)
    head.cut(f.box(.05, .225, .085, at=(.137, 0, 1.692)).bevel(.010, 1))
    f.part(head, **paint, bone="head", name="head", on="neck")
    f.part(f.outline(f.rect2d(.236, .012, r=.004), .07, at=(.120, 0, 1.787), plane="yz", name="brow"), **steel, bone="head", name="brow", on="head")
    def eye(solid, y, z):
        return solid.rot(0, 90, 0).move(.108, y, z)
    f.part(eye(f.lathe([(.040, 0), (.040, .046), (.034, .052), (.031, .046), (.031, .030), (0, .030)], 44, name="ring"), .040, 1.735), **dark, bone="head", name="ring", on="head")
    f.part(eye(f.lathe([(.0305, .026), (.0305, .034), (.024, .041), (.012, .0445), (0, .0455)], 44, name="lens"), .040, 1.735), "eye", "c22a0c", glow=1.6, wear=0, dirt=0, smooth=80, bone="head", name="lens", on="ring")
    f.part(eye(f.lathe([(.020, 0), (.020, .034), (.016, .037), (0, .037)], 32, name="lamp"), -.052, 1.722), look="light", colour="ffe2b0", glow=2.5, dirt=0, bone="head", name="lamp", on="head")
    c.part(f.lathe([(.058, 0), (.058, .014), (.050, .022), (.022, .022), (.020, .032), (0, .032)], 20, name="ear").rot(-90, 0, 0).move(-.02, .133, 1.755), **steel, bone="head", both=True, name="ear", on="head")
    f.part(f.tube([(-.060, .125, 1.79), (-.075, .125, 1.92), (-.09, .125, 2.02)], [.006, .004, .003], 6, name="antenna"), **dark, bone=("antenna_1", "antenna_2"), name="antenna", on="head")

    # arms: a ball under a shoulder guard, a thin upper arm, a thick forearm, three fingers
    axis = f.tube([(-.01, .23, 1.445), (-.01, .30, 1.445)], .050, 18, name="shoulder")
    c.part(axis, **dark, bone="chest", both=True, name="shoulder", on="trunk")
    ball = [(0, -.078), (.040, -.067), (.067, -.040), (.078, 0), (.067, .040), (.040, .067), (0, .078)]
    c.part(f.lathe(ball, 20, name="ball").move(-.01, .335, 1.445), **steel, bone="arm_1", name="ball", on="shoulder")
    guard = f.outline([(-.115, -.045), (-.095, .065), (-.045, .112), (.045, .112), (.095, .065), (.115, -.045)], .135, plane="xz", name="guard")
    guard.cut(f.outline([(-.095, -.06), (-.080, .055), (-.036, .094), (.036, .094), (.080, .055), (.095, -.06)], .135, at=(0, -.018, 0), plane="xz")).bevel(.006, 2)
    c.part(guard.rot(8, 0, 0).move(-.01, .372, 1.452), **paint, bone="arm_1", name="guard", on="bracket")
    c.part(f.cyl(.030, .040, at=(-.01, .405, 1.445), axis="y", segs=16, name="bracket"), **dark, bone="arm_1", name="bracket", on="ball")
    n = c.long("arm_1")
    c.part(c.hang(f.box(.074, .066, n - .10, at=(0, 0, -n + .045), name="upper arm").bevel(.012, 2), "arm_1"), **paint, bone="arm_1", name="upper arm", on="ball")
    c.part(f.cyl(.050, .100, at=(-.05, .350, 1.150), axis="y", segs=20, name="elbow").bevel(.006, 1), **dark, bone="arm_1", name="elbow", on="upper arm")
    n = c.long("arm_2")
    fore = f.outline([(-.052, -.035), (.050, -.035), (.074, -.10), (.074, -.215), (.052, -n + .030), (-.046, -n + .030), (-.062, -.18)], .122, plane="xz", name="forearm").bevel(.014, 2)
    c.part(c.hang(fore, "arm_2"), **paint, bone="arm_2", name="forearm", on="elbow")
    band = f.outline(f.rect2d(.160, .034, r=.006), .134, at=(.004, 0, -.215), plane="xz", name="band").bevel(.004, 1)
    c.part(c.hang(band, "arm_2"), **dark, bone="arm_2", name="band", on="forearm")
    c.part(c.hang(f.lathe([(.036, -n - .006), (.036, -n + .012), (.030, -n + .018), (.030, -n + .06)], 18, name="wrist"), "arm_2"), **steel, bone="arm_2", name="wrist", on="forearm")
    c.part(f.box(.112, .090, .080, at=(.045, .425, .765), name="palm").bevel(.012, 2), **dark, bone="arm_3", name="palm", on="wrist")
    # a finger seen from the side: two straight lengths and a hooked end
    hook = [(-.012, .012), (.012, .012), (.026, -.045), (.020, -.105), (-.004, -.122), (-.014, -.116), (.004, -.092), (.006, -.048)]
    for y in (-.028, .028):
        c.part(f.outline(hook, .026, at=(.095, .425 + y, .770), name="finger").bevel(.003, 1), **steel, bone="grip", name="finger", on="palm")
    c.part(f.outline([(-x, z) for x, z in hook][::-1], .034, at=(-.002, .425, .770), name="thumb").bevel(.003, 1), **steel, bone="thumb", name="thumb", on="palm")

    # legs
    n = c.long("leg_1")
    thigh = f.outline([(-.070, .045), (.070, .045), (.092, -.03), (.084, -.21), (.056, -n + .055), (-.050, -n + .055), (-.074, -.20)], .130, plane="xz", name="thigh").bevel(.014, 2)
    c.part(c.hang(thigh, "leg_1"), **paint, bone="leg_1", name="thigh", on="axle")
    c.part(f.cyl(.060, .022, at=(0, .210, .97), axis="y", segs=20, name="hub").bevel(.005, 1), **steel, bone="leg_1", name="hub", on="thigh")
    c.part(f.cyl(.058, .134, at=(.055, .103, .55), axis="y", segs=22, name="knee").bevel(.007, 1), **dark, bone="leg_1", name="knee", on="thigh")
    n = c.long("leg_2")
    c.part(c.hang(f.box(.066, .070, n - .02, at=(-.004, 0, -n), name="shin").bevel(.008, 1), "leg_2"), **steel, bone="leg_2", name="shin", on="knee")
    guard = f.outline([(.030, .050), (.082, .058), (.104, .010), (.098, -.17), (.070, -n + .075), (.026, -n + .075), (-.040, -.20), (-.040, -.075)], .148, plane="xz", name="greave").bevel(.014, 2)
    c.part(c.hang(guard, "leg_2"), **paint, bone="leg_2", name="greave", on="shin")
    c.part(f.cyl(.044, .130, at=(-.045, .110, .135), axis="y", segs=20, name="ankle").bevel(.005, 1), **dark, bone="leg_2", name="ankle", on="shin")
    foot = f.outline([(-.125, .028), (.200, .028), (.196, .060), (.110, .098), (.035, .120), (-.075, .120), (-.125, .085)], .168, at=(0, .175, 0), name="foot").bevel(.011, 2)
    c.part(foot, **steel, bone="leg_3", name="foot", on="ankle")
    sole = f.outline([(-.120, 0), (.190, 0), (.208, .014), (.208, .034), (-.132, .034), (-.132, .012)], .180, at=(0, .175, 0), name="sole")
    c.part(sole.cut([f.box(.014, .3, .016, at=(x, .175, -.008)) for x in (-.07, -.01, .05, .11)]).bevel(.003, 1), **rubber, bone="leg_3", name="sole", on=("foot", "ground"))

    # pistons: a lug, the tube on one bone, the rod on the other
    c.part(f.box(.070, .026, .030, at=(-.083, .175, .225), name="bracket").bevel(.003, 1), **dark, bone="leg_2", name="calf bracket", on="shin")
    c.part(f.box(.050, .020, .024, at=(.028, .355, 1.333), name="bracket").bevel(.003, 1), **dark, bone="arm_1", name="lift bracket", on="upper arm")
    for name, r, low, high in (("calf", .023, (-.115, .175, .24), (-.060, .165, .72)), ("lift", .015, (.020, .405, 1.085), (.052, .355, 1.345))):
        d = [b - a for a, b in zip(low, high)]
        at = lambda k: tuple(a + v * k for a, v in zip(low, d))
        c.part(f.tube([at(0), at(.62)], r, 14, name=name).bevel(.002, 1), **steel, bone=f"{name}_a", name=name)
        for k, of, on in ((0, "leg_2" if name == "calf" else "arm_2", "calf bracket" if name == "calf" else "forearm"), (1, "leg_1" if name == "calf" else "arm_1", "thigh" if name == "calf" else "lift bracket")):
            c.part(f.cyl(r * 1.05, r * 2.6, at=(at(k)[0], at(k)[1] - r * 1.3, at(k)[2]), axis="y", segs=14, name="lug"), **dark, bone=of, name="lug", on=on)
        c.part(f.tube([at(.40), at(1)], r * .52, 12, name=f"{name} rod"), look="steel", colour="b8bbbd", wear=.2, dirt=.2, rust=0, bone=f"{name}_b", name=f"{name} rod", on=name)

    # what shots hit
    c.hull(f.box(.24, .22, .16, at=(0, 0, .91)))
    c.hull(f.outline(front, .34, at=(-.03, 0, 0), plane="yz"), bone="chest")
    c.hull(f.box(.27, .28, .21, at=(0, 0, 1.655)), bone="head")
    c.hull(f.box(.16, .16, .36, at=(-.03, .375, 1.15)), bone="arm_1")
    c.hull(f.box(.16, .14, .34, at=(-.005, .415, .83)), bone="arm_2")
    c.hull(f.box(.17, .15, .46, at=(.025, .165, .54)), bone="leg_1")
    c.hull(f.box(.18, .15, .42, at=(.01, .175, .12)), bone="leg_2")
    c.hull(f.box(.33, .17, .12, at=(.038, .175, 0)), bone="leg_3")

    wide = (0, -28, 0)
    free = {"arm_l": (.05, .55, .88)}                       # the other arm balances, the chest leans away from the one that waves and follows it
    c.act("greet", 2.5, [(0, {}), (.3, {"chest": (0, 7, 8), "head": (0, 5, 4), "arm_r": (.3, -.48, 1.25), "arm_r_point": (.8, -.1, .6)}), (.65, {**free, "chest": (-7, -5, -9), "arm_r": (.16, -.52, 1.72), "arm_r_point": (.1, -.1, 1), "head": (0, 0, -8), "grip_r": wide, "thumb_r": (0, 28, 0)})]
          + [(.65 + .3 * k, {"arm_r": (.16, -.52 + .13 * (k % 2), 1.72), "arm_r_point": (.1, -.45 + .7 * (k % 2), 1), **free, "chest": (-8 + 7 * (k % 2), -5, -9 + 5 * (k % 2)), "head": (6 - 9 * (k % 2), 0, 0), "grip_r": wide, "thumb_r": (0, 28, 0)}) for k in range(1, 5)] + [(2.5, {})])
    c.moves(walk=1.25, run=3.4)
