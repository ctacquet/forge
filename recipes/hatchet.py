"""Hatchet with a forged head and an ash handle bound in leather: struck from one side, then from the other."""
SIZE = (.1645, .0341, .3805)
TRIS = 13500
SURFACE = "wood"
DENSITY = 3200
WEAR_WIDTH = .0018
CLOSE = [(.05, 0, .345, .20), (.0, .0, .09, .17)]


def make(f, wood="7d5a35", metal="3a3b3c", leather="4a2d1b"):
    ash = dict(look="wood", colour=wood, photo="wood", wear=.75, dirt=.9)
    steel = dict(look="steel", colour=metal, wear=.8, dirt=.6, rust=.35)
    m = f.math

    # the handle: an oval that swells at the foot, bends a little, and passes through the head
    def across(z):
        foot = m.exp(-(z / .030) ** 2)
        return .0135 + .0055 * foot, .0098 + .0030 * foot
    shaft = f.outline(f.circle2d(.006, segs=20), .372, at=(0, 0, .186), plane="xy", name="handle").grid(.012)
    shaft.warp(lambda x, y, z: (x / .006 * across(z)[0] - .0060 * m.sin(m.pi * z / .33) + .010 * m.exp(-(z / .035) ** 2), y / .006 * across(z)[1], z))
    f.part(shaft.decimate(1100), name="handle", **ash)

    # leather wound round the grip, one turn over the next
    turns, low, high = 14, .046, .205
    pitch = (high - low) / turns

    def wound(x, y, z):
        rx, ry = across(z)
        a = m.atan2(y, x)
        out = .0012 + .0013 * (((z - low) / pitch - a / (2 * m.pi)) % 1)
        return (rx + out) * m.cos(a) - .0060 * m.sin(m.pi * z / .33) + .010 * m.exp(-(z / .035) ** 2), (ry + out) * m.sin(a), z
    wrap = f.outline(f.circle2d(.004, segs=20), high - low, at=(0, 0, (low + high) / 2), plane="xy", name="binding").grid(pitch / 4)
    f.part(wrap.warp(wound).decimate(2000), "leather", leather, wear=.8, dirt=.7)
    for z in (low - .006, high + .003):
        rx, ry = across(z)
        bend = -.0060 * m.sin(m.pi * z / .33) + .010 * m.exp(-(z / .035) ** 2)
        ring = [((rx + .0012) * m.cos(2 * m.pi * i / 20) + bend, (ry + .0012) * m.sin(2 * m.pi * i / 20), z) for i in range(20)]
        f.part(f.sweep(f.rect2d(.0032, .0046, r=.0010), ring, closed=True, name="cord"), "burlap", "8d7a57", wear=.3, dirt=.7)

    # the head: an outline seen from the side, thick at the eye and thin at the edge
    head = f.poly2d((-.0420, .3300), (-.0180, .3260), (.0200, .3270), (.0450, .3170), (.0780, .2860), (.1010, .2760), (.1120, .3080), (.1130, .3420), (.1060, .3720),
                    (.0820, .3660), (.0500, .3640), (.0180, .3660), (-.0180, .3665), (-.0420, .3650)).fillet(.004)

    def thick(x):
        if x < -.018:
            return .0128
        if x < .022:
            return .0168
        k = min(1, (x - .022) / .086)
        return .0168 * (1 - k) ** 1.25 + .0011
    blade = f.outline(head, .02, name="head").bevel(.0016, 2).grid(.008).warp(lambda x, y, z: (x, y / .01 * thick(x), z))
    blade.cut(f.outline(f.ellipse2d(.0150, .0112, segs=20), .1, at=(-.0060 * m.sin(m.pi * .345 / .33), 0, .345), plane="xy"))
    blade.noise(.0007, .016)                                 # the marks of the hammer
    edge = blade.copy().cut(f.box(.4, .08, .4, at=(.0, 0, .12)).cut(f.cyl(.11, .1, at=(.214, -.05, .326), axis="y", segs=48))).scale(1, 1.06, 1)
    f.part(blade.decimate(1900), name="head", **steel)
    f.part(edge.decimate(500), "steel", "a9acae", wear=.3, dirt=.15, name="edge", on="head")                   # ground bright, where the stone went
    f.mark("2 LB", (.030, .0160, .3460), "left", height=.0085, colour="191919", wear=.3, stencil=False, on="head")
    f.mark("2 LB", (.030, -.0160, .3460), "right", height=.0085, colour="191919", wear=.3, stencil=False, on="head")
    # a collar of leather under the head, where a missed blow would break the wood
    for k in range(7):
        z = .2860 + .0054 * k
        rx, ry = across(z)
        bend = -.0060 * m.sin(m.pi * z / .33)
        ring = [((rx + .0014) * m.cos(2 * m.pi * i / 20) + bend, (ry + .0014) * m.sin(2 * m.pi * i / 20), z + .0011 * m.cos(2 * m.pi * i / 20)) for i in range(20)]
        f.part(f.sweep(f.rect2d(.0030, .0058, r=.0012), ring, closed=True, name="collar"), "cloth", leather, wear=.7, dirt=.7, name="collar", on="handle")
    f.part(f.box(.0210, .0022, .0100, at=(0, 0, .3655), rot=(0, 0, 12), name="wedge"), "steel", "7b7d80", wear=.4, rust=.3)
    # it starts at minus half its length: the same head of rivet shows on both faces
    f.part(f.cyl(.0032, .0350, at=(-.0290, -.0175, .3470), axis="y", segs=12, name="rivet").bevel(.0008, 1).scale(1, .8, 1), **steel)

    f.hull(f.box(.030, .024, .36, at=(0, 0, 0)), f.box(.155, .030, .09, at=(.035, 0, .280)))
    h = f.held("melee", grip=(.0, 0, .100))
    h.swing(seconds=.62, hit=.20)
