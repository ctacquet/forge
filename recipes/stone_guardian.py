"""Weathered stone guardian: a squat carved head on a plinth, sculpted stroke by stroke."""
SIZE = None
TRIS = 9000
SURFACE = "default"
DENSITY = 600
VARIANTS = {"mossy": dict(moss=.8, colour="77776c")}


def make(f, colour="8b867a", moss=0):
    f.part(f.box(.56, .56, .12, name="plinth").bevel(.012, 2), "concrete", "6f6b62", chips=.4, moss=max(moss, .3), name="plinth", on="ground")
    block = f.outline(f.rect2d(.40, .42, r=.13), .74, at=(0, 0, .48), plane="xy", name="head")
    head = block.smooth_add(f.box(.20, .30, .12, at=(.10, 0, .12)), r=.06, tris=3000)
    head.sculpt(
        ("draw", [(-.02, 0, .85), (.10, 0, .82)], .20, .05),                                     # the skull
        ("dig", (.21, .085, .565), .085, .055),                                                   # sockets
        ("draw", [(.20, .02, .635), (.20, .09, .665), (.16, .17, .64)], [.05, .06, .05], .045),     # brows
        ("pull", [(.20, 0, .60), (.21, 0, .47)], [.045, .07], (.075, 0, -.01)),                   # nose
        ("draw", (.23, .038, .455), .035, .02),                                                   # nostrils
        ("draw", (.17, .115, .46), .08, .03),                                                     # cheeks
        ("crease", [(.22, .05, .50), (.21, .095, .43), (.19, .11, .35)], .04, .018),              # from the nose to the mouth
        ("ridge", [(.21, 0, .375), (.20, .06, .372), (.17, .11, .355)], .035, .024),              # lips
        ("ridge", [(.21, 0, .315), (.20, .055, .315), (.17, .10, .330)], .035, .022),
        ("crease", [(.22, 0, .345), (.20, .06, .345), (.16, .125, .340)], .03, .024),
        ("draw", (.20, 0, .235), .09, .03),                                                       # chin
        ("pull", [(-.01, .20, .62), (-.01, .20, .50)], [.06, .05], (-.03, .06, .01)),             # ears
        ("dig", (.02, .235, .57), .035, .02),
        *(("crease", [(.20, 0, .72 + .035 * i), (.19, .09, .715 + .035 * i), (.11, .18, .70 + .035 * i)], .035, .014) for i in range(3)),     # forehead
        mirror="y", tris=7000)
    f.part(head, "concrete", colour, wear=.7, dirt=.9, moss=moss, name="head", on="plinth")
    for y in (-.085, .085):
        f.part(f.lathe([(0, -.042), (.030, -.030), (.042, 0), (.030, .030), (0, .042)], 16, name="eye").move(.165, y, .565), "concrete", colour, dirt=.4, smooth=60, name="eye", on="head")
    f.hull(f.box(.56, .56, .12), f.box(.48, .46, .78, at=(.02, 0, .12)))
