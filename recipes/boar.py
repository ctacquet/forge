"""Wild boar, sculpted and painted on its two sheets (ref/boar.*.jpg, see ANIMAUX.md): stands, walks, runs, charges, dies."""
import math

SIZE = (1.54, .46, .96)
TRIS = 20000
SURFACE = "flesh"
DENSITY = 1100
CLOSE = [(.55, .05, .64, .50), (.05, .15, .70, .55)]


def ramp(v, lo, hi):
    return max(0.0, min(1.0, (v - lo) / (hi - lo)))


def make(f):
    b = f.quadruped(hips=(-.56, 0, .64), chest=(.08, 0, .64), neck=(.24, 0, .68), head=(.38, 0, .66), nose=(.74, 0, .47), tail=((-.735, 0, .67), (-.80, 0, .45)),
                    hind=((-.56, .11, .56), (-.55, .115, .37), (-.70, .112, .27), (-.655, .11, 0)), front=((.08, .11, .52), (.045, .112, .33), (.052, .108, .165), (.085, .108, 0)))
    L = f.limb
    skin = f.flesh(
        # rump to snout: x, y, z, half width, up, down, how square
        L((-.715, 0, .60, .105, .12, .12), (-.67, 0, .605, .150, .178, .17), (-.58, 0, .61, .180, .222, .20, 2.2), (-.43, 0, .60, .205, .268, .215, 2.3), (-.25, 0, .60, .215, .283, .25, 2.3),
          (-.13, 0, .605, .220, .287, .260, 2.3), (.03, 0, .61, .215, .290, .262, 2.3), (.18, 0, .61, .195, .282, .235, 2.3), (.30, 0, .60, .170, .280, .162, 2.2), (.39, 0, .582, .146, .283, .135, 2.1),
          (.454, 0, .562, .116, .250, .124, 2.1), (.498, 0, .548, .094, .204, .112, 2.2), (.541, 0, .533, .076, .165, .098, 2.4), (.60, 0, .515, .062, .112, .080, 2.6), (.665, 0, .500, .054, .070, .064, 2.6), end=.03),
        L((-.55, .09, .64, .09, .13, .14), (-.575, .112, .47, .088, .135, .135), (-.61, .117, .36, .062, .098, .098), (-.675, .113, .275, .042, .056, .062), (-.692, .110, .174, .034, .040, .042),
          (-.678, .110, .10, .031, .036, .036), (-.662, .110, .06, .035, .042, .038), toward=(1, 0, 0), round=.09),
        L((.10, .09, .62, .10, .12, .13), (.078, .110, .46, .080, .100, .105), (.060, .113, .33, .054, .076, .080), (.052, .110, .25, .042, .052, .055), (.052, .108, .174, .036, .042, .044),
          (.058, .108, .11, .032, .036, .036), (.072, .108, .06, .035, .042, .038), toward=(1, 0, 0), round=.09),
        L((.50, .060, .735, .012, .020, .018), (.468, .080, .742, .014, .022, .016), (.43, .096, .728, .012, .020, .016), round=.03),                    # brow
        L((.52, .060, .575, .018, .022, .030), (.42, .105, .590, .030, .035, .045), round=.05),                                                          # cheek bone
        L((.62, .046, .505, .018, .020, .018), (.585, .060, .512, .020, .024, .020), round=.025),                                                        # lip lifted by the tusk
        L((.485, .097, .704, .016, .016, .016), (.455, .108, .704, .016, .016, .016), round=.02, cut=True),                                              # eye socket
        L((.675, .058, .452, .004, .004, .004), (.62, .066, .470, .004, .004, .004), (.565, .082, .492, .004, .004, .004), round=.012, cut=True),        # mouth
        round=.06, voxel=.010, tris=9500, name="skin")

    v = f.view
    skins = [v("boar.left.jpg", "left", (900, 1170), (0, 0, 0), 1150, lambda x, y, z: 1 - ramp(x, .24, .34) * ramp(z, .30, .36), power=1.5),
             v("boar.head-left.jpg", "left", (665, 615), (.4696, 0, .7043), 2311, lambda x, y, z: ramp(x, .24, .34) * ramp(z, .30, .36), power=3, clear=[(325, 950, 410, 1125), (640, 575, 705, 640)]),
             v("boar.head-front.jpg", "front", (550, 600), (0, 0, .7043), 2336, lambda x, y, z: ramp(x, .36, .44), power=1.5, clear=[(290, 940, 360, 1060), (740, 940, 810, 1060), (330, 575, 385, 625), (715, 575, 770, 625)]),
             v("boar.front.jpg", "front", (330, 1170), (0, 0, 0), 1150, lambda x, y, z: ramp(x, 0, .03) * ramp(-z, -.36, -.28), power=2),
             v("boar.back.jpg", "back", (330, 1170), (0, 0, 0), 1150, lambda x, y, z: ramp(-x, .54, .62), power=2),
             v("boar.top.jpg", "top", (1020, 337), (0, 0, 0), 1150, lambda x, y, z: ramp(z, .60, .72) * ramp(-x, -.36, -.26), power=2)]
    f.part(skin, "picture", views=skins, wear=0, dirt=0, smooth=80, bone=b.bones, soft=b.soft)

    # the disc of the snout, eyes, ears, tusks
    disc = f.flesh(L((.640, 0, .5190, .050, .058, .052, 2.5), (.672, 0, .4975, .0535, .054, .051, 2.5), (.692, 0, .4840, .057, .048, .046, 2.4), (.706, 0, .4746, .063, .050, .050, 2.4), toward=(.56, 0, .83), end=.010),
                   L((.706, .0285, .470, .008, .008, .008), (.736, .0285, .4497, .012, .0105, .0105), toward=(.56, 0, .83), round=.008, cut=True), round=.01, voxel=.0047, tris=1100, name="disc")
    f.part(disc, "picture", views=[skins[1], skins[2]], wear=0, dirt=0, smooth=80, bone="head")
    for s, side in ((1, "l"), (-1, "r")):
        # the ball, its iris and its pupil are shapes: painted, they would be a dozen pixels
        def seen(part):                                 # looks sideways, a little ahead
            part.rot(-90, 0, 0).rot(0, 0, -18).move(.4680, .0835, .7045)
            return part if s > 0 else part.mirrored("y")
        f.part(seen(f.lathe([(0, -.0165), (.0117, -.0117), (.0165, 0), (.0117, .0117), (0, .0165)], 20, name="eye").copy()), "plastic", colour="120b08", wear=0, dirt=0, smooth=80, bone="head")
        f.part(seen(f.lathe([(0, .008), (.0112, .0122), (.0108, .0129), (0, .0171)], 20, name="iris")), "plastic", colour="2a130a", wear=0, dirt=0, smooth=80, bone="head")
        f.part(seen(f.lathe([(0, .010), (.0066, .0148), (.0064, .0156), (0, .0176)], 16, name="pupil")), "plastic", colour="050404", wear=0, dirt=0, smooth=80, bone="head")
        # the skin round it, with the slit between the lids, finer than the rest and painted with it
        lids = f.flesh(L((.434, .078, .704, .009, .004, .020), (.452, .083, .7045, .018, .0105, .020), (.469, .0845, .7045, .0215, .0135, .020), (.486, .082, .704, .018, .0100, .020), (.504, .076, .703, .009, .004, .020), toward=(0, 1, 0)),
                       L((.4530, .100, .7035, .0012, .02, .024), (.4600, .100, .7050, .0056, .02, .024), (.4690, .100, .7055, .0070, .02, .024), (.4790, .100, .7040, .0053, .02, .024), (.4860, .100, .7010, .0012, .02, .024), toward=(0, 1, 0), round=.003, cut=True),
                       round=.004, voxel=.0028, tris=1600, name="lids")
        f.part(lids.cut(f.box(2, 1, 2, at=(0, -s * .5, 0))), "picture", views=skins[1:3], wear=0, dirt=0, smooth=80, follow="skin")
        out = (.66, .75, .1)
        ear = f.flesh(L((.336, .066, .690, .036, .030, .034), (.340, .090, .735, .042, .030, .034), (.345, .115, .775, .048, .030, .030), (.345, .138, .815, .070, .018, .020), (.350, .163, .858, .073, .013, .015), (.356, .182, .898, .050, .008, .010), (.360, .196, .932, .014, .005, .006), toward=out),
                      L((.361, .156, .810, .030, .014, .014), (.366, .181, .858, .052, .017, .017), (.370, .198, .898, .034, .013, .013), toward=out, round=.01, cut=True), round=.02, voxel=.005, tris=1400, name=f"ear_{side}")
        f.part(ear.cut(f.box(2, 1, 2, at=(0, -s * .5, 0))), "picture", views=skins[1:3], wear=0, dirt=0, smooth=80, follow="skin")
        f.part(f.tube([(.592, s * .060, .492), (.602, s * .074, .499), (.608, s * .086, .514), (.605, s * .093, .532), (.596, s * .097, .549)], [.009, .010, .009, .006, .0015], 16, name="tusk"), "horn", colour="e0d5b6", wear=0, dirt=.2, smooth=80, bone="head")
        for x, last in ((-.655, "foot"), (.085, "hand")):
            toes = f.flesh(*(L((x - .026, .108 + y, .020, .013, .020, .022), (x + .004, .108 + y, .020, .0155, .026, .022), (x + .034, .108 + y * .95, .012, .0125, .017, .014), (x + .056, .108 + y * .8, .005, .006, .006, .007), round=.002, end=.006)
                             for y in (-.0175, .0175)),
                           *(L((x - .024, .108 + y, .078, .010, .010, .010), (x - .040, .108 + y * 1.15, .058, .008, .008, .008), (x - .050, .108 + y * 1.25, .040, .003, .003, .003), round=.004) for y in (-.020, .020)),
                           round=.004, voxel=.0045, tris=1500, name="hooves")
            f.part(toes.cut(f.box(2, 1, 2, at=(0, -s * .5, 0)), f.box(4, 4, 1, at=(0, 0, -1))), "horn", colour="332b25", wear=0, dirt=.5, smooth=60, bone=f"{last}_{side}")
    f.part(f.tube([(-.725, 0, .675), (-.765, 0, .640), (-.795, 0, .55), (-.80, 0, .45)], [.022, .016, .011, .008], 8, name="tail"), "fur", colour="3a2e25", wear=0, dirt=0, smooth=80, bone=("hips", "tail"))

    # bristles: the back, the crest of the spine, the head, fringes under the jaw, the belly and behind the legs, the tail
    def near_eye(x, y, z):
        return ramp(((x - .47) ** 2 + (z - .704) ** 2) ** .5, .045, .07)
    f.hair("skin", 640, lambda x, y, z: .07 + .03 * ramp(x, -.45, .1) * ramp(z, .5, .75), lambda x, y, z: (-1, 0, -.25 - .5 * ramp(-z, -.75, -.5)), wide=.042, lift=.14,
           where=lambda x, y, z: ramp(z, .36, .46) * ramp(-x, -.36, -.28), tone=1.35, steps=2)
    f.hair("skin", 300, lambda x, y, z: .055 + .035 * ramp(-abs(x - .05), -.4, -.1), (-1, 0, .25), wide=.045, lift=.42,
           where=lambda x, y, z: ramp(-abs(y), -.06, -.02) * ramp(z, .75, .80) * ramp(-x, -.40, -.34), tone=.95, steps=2)
    f.hair("skin", 150, lambda x, y, z: .03 + .025 * ramp(-x, -.50, -.36), (-1, 0, .25), wide=.032, lift=.22,
           where=lambda x, y, z: ramp(x, .30, .36) * ramp(-x, -.60, -.52) * near_eye(x, y, z) * max(ramp(z, .74, .78), ramp(-x, -.40, -.36), ramp(-z, -.56, -.53) * ramp(z, .47, .50)), steps=2)
    f.hair("skin", 300, .065, (-.6, 0, -1), wide=.045, lift=.45, where=lambda x, y, z: ramp(-z, -.49, -.44) * ramp(z, .30, .33) * ramp(-x, -.58, -.52) * ramp(x, -.5, -.45), steps=2)
    f.hair("skin", 110, .045, (-.5, 0, -1), wide=.035, lift=.25, where=lambda x, y, z: ramp(-z, -.42, -.34) * ramp(z, .10, .16), steps=2)
    f.hair("tail", 70, .11, (-.25, 0, -1), wide=.035, lift=.22, where=lambda x, y, z: ramp(-z, -.66, -.52), steps=2)
    for side in "lr":
        f.hair(f"ear_{side}", 22, .030, (-.1, .5 if side == "l" else -.5, 1), wide=.025, lift=.12, where=lambda x, y, z: ramp(z, .82, .90), steps=2)

    # what shots hit: trunk, head, legs
    f.hull(f.box(.44, .38, .42, at=(-.48, 0, .42)).bevel(.08, 1), bone="hips")
    f.hull(f.box(.52, .40, .50, at=(0, 0, .37)).bevel(.08, 1), bone="chest")
    f.hull(f.box(.46, .24, .30, at=(.48, 0, .46)).rot(0, 24, 0, about=(.48, 0, .60)).bevel(.05, 1), bone="head")
    for leg, (names, _, (top_, mid, ankle, sole)) in b.legs.items():
        f.hull(f.tube([mid, ankle], .045, 6), bone=names[1])
        f.hull(f.tube([ankle, sole], .038, 6), bone=names[2])

    b.idle()
    b.walk(.40, 1.0)
    b.run(.60, .50)
    b.attack(toss=26)
    b.death(half=.21)
    b.play()
