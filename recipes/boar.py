"""Wild boar: stands, walks, runs, charges, dies."""
SIZE = (1.66, .41, 1.00)
TRIS = 7000
SURFACE = "flesh"
DENSITY = 900
CLOSE = [(.72, 0, .62, .55), (.30, .1, .15, .5)]


def make(f, fur="54402f", dark="2b2119"):
    b = f.quadruped(hips=(-.44, 0, .60), chest=(.26, 0, .60), neck=(.36, 0, .66), head=(.56, 0, .63), nose=(.91, 0, .44), tail=((-.62, 0, .64), (-.70, 0, .40)),
                    hind=((-.44, .11, .54), (-.36, .125, .35), (-.52, .125, .20), (-.47, .125, 0)), front=((.28, .115, .48), (.23, .125, .33), (.28, .125, .17), (.29, .125, 0)))
    skin = f.flesh(
        [(-.52, 0, .60, .14, .17), (-.30, 0, .60, .18, .21), (0, 0, .57, .20, .24), (.24, 0, .62, .19, .27), (.40, 0, .64, .15, .22)],       # trunk, highest at the shoulders
        [(.40, 0, .64, .15, .20), (.56, 0, .62, .125, .165), (.66, 0, .57, .10, .135), (.77, 0, .51, .064, .088), (.90, 0, .445, .054, .062)],     # neck, head, snout
        [(.60, .05, .53, .055, .075), (.70, .045, .49, .045, .055)],                                                                              # cheeks
        [(-.44, .09, .56, .10, .17), (-.37, .12, .37, .066, .09), (-.51, .125, .205, .036, .044), (-.49, .125, .10, .030, .033), (-.475, .125, .055, .034, .038)],
        [(.27, .10, .50, .08, .13), (.235, .125, .34, .054, .066), (.28, .125, .175, .038, .042), (.287, .125, .10, .030, .033), (.292, .125, .055, .035, .039)],
        round=.10, voxel=.016, tris=4000, name="skin")
    skin.cut(f.box(.2, .3, .3, at=(1.01, 0, .24)).rot(0, 22, 0, about=(.91, 0, .43)))              # the snout ends flat

    def hair(x, y, z):                                  # long on the back, short on the legs and the head, none on the snout
        return min(.012 + .020 * max(0, min(1, (z - .34) / .25)), max(0, (.86 - x) * .06), max(0, (z - .06) * .2))
    f.part(skin, "fur", colour=fur, wear=0, dirt=.35, smooth=80, bone=b.bones, soft=b.soft, hair=hair)

    # snout, eyes, ears, tusks
    def ahead(solid):
        return solid.rot(0, 22, 0, about=(.91, 0, .43))
    f.part(ahead(f.cyl(.062, .024, at=(.900, 0, .432), axis="x", r2=.056, segs=18, name="nose").scale(1, .95, 1).bevel(.007)), "hide", colour="6d5347", wear=0, dirt=.3, bone="head")
    for s, side in ((1, "l"), (-1, "r")):
        f.part(ahead(f.cyl(.012, .004, at=(.9215, s * .023, .436), axis="x", segs=10, name="nostril")), "rubber", colour="0e0b0a", wear=0, dirt=0, bone="head")
        x, y, z = f.onto(skin, (.70, s * .4, .600), (0, -s, 0))
        f.part(f.lathe([(.0, -.019), (.013, -.013), (.019, 0), (.013, .013), (.0, .019)], 12, at=(x, y - s * .006, z), name="eye"), "plastic", colour="140d08", wear=0, dirt=0, smooth=80, bone="head")
        brow = f.tube([(x - .035, y - s * .012, z + .020), (x + .002, y - s * .004, z + .030), (x + .038, y - s * .012, z + .012)], [.006, .013, .005], 7, name="brow")
        f.part(brow, "fur", colour=dark, wear=0, dirt=.2, smooth=80, bone="head")
        ear = f.flesh([(.555, .080, .735, .034, .036), (.535, .108, .80, .024, .040), (.505, .125, .865, .007, .011)], round=.02, voxel=.008, tris=700, name="ear")
        f.part(ear.cut(f.box(2, 1, 2, at=(0, -s * .5, 0))), "fur", colour=dark, wear=0, dirt=.2, smooth=80, follow="skin")
        tusk = [(.800, s * .048, .445), (.818, s * .078, .450), (.826, s * .092, .482), (.815, s * .094, .525)]
        f.part(f.tube(tusk, [.013, .012, .009, .002], 8, name="tusk"), "horn", wear=.2, dirt=.2, smooth=80, bone="head")
        # two toes on each foot
        for x, last in ((-.475, "foot"), (.292, "hand")):
            for y in (-.018, .018):
                toe = f.lathe([(.020, 0), (.022, .02), (.018, .064)], 10, at=(0, 0, 0), name="hoof").scale(1.5, .9, 1).move(x + .012, s * .125 + y, 0)
                f.part(toe, "horn", colour="2a211b", wear=.2, dirt=.6, bone=f"{last}_{side}")

    # bristles from the brow to the rump, and a tail
    r = f.random
    for i in range(64):
        x = -.50 + 1.12 * i / 63
        x, y, z = f.onto(skin, (x, r.uniform(-.03, .03), 2), (0, 0, -1))
        tall = (.045 + .070 * max(0, 1 - abs(x - .24) / .55)) * r.uniform(.8, 1.25)
        lock = f.tube([(x + .02, y, z - .02), (x - tall * .4, y * 1.4, z + tall * .45), (x - tall * 1.1, y * 2, z + tall * .8)], [.016, .012, .001], 5, name="bristle")
        f.part(lock, "fur", colour=dark, wear=0, dirt=.1, smooth=80, follow="skin")
    f.part(f.tube([(-.60, 0, .66), (-.655, 0, .62), (-.69, 0, .52), (-.70, 0, .43)], [.018, .013, .010, .009], 8, name="tail"), "fur", colour=dark, wear=0, smooth=80, bone=("hips", "tail"))
    f.part(f.tube([(-.70, 0, .445), (-.705, 0, .40), (-.70, 0, .33)], [.010, .024, .002], 7, name="tuft"), "fur", colour=dark, wear=0, smooth=80, bone="tail")

    # what shots hit: trunk, head, legs
    f.hull(f.box(.50, .36, .42, at=(-.32, 0, .38)).bevel(.08, 1), bone="hips")
    f.hull(f.box(.50, .38, .50, at=(.16, 0, .36)).bevel(.08, 1), bone="chest")
    f.hull(f.box(.50, .20, .26, at=(.68, 0, .42)).rot(0, 24, 0, about=(.68, 0, .55)).bevel(.05, 1), bone="head")
    for leg, (names, _, (top_, mid, ankle, sole)) in b.legs.items():
        f.hull(f.tube([mid, ankle], .045, 6), bone=names[1])
        f.hull(f.tube([ankle, sole], .038, 6), bone=names[2])

    b.idle()
    b.walk(.40, 1.0)
    b.run(.60, .50)
    b.attack(toss=26)
    b.death(half=.21)
    b.play()
