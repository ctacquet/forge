"""Field jacket for the s&box human, cut on its own body, with three gestures: wave, salute, point. Needs the game installed (it holds the body)."""
WEAR_WIDTH = .008
TRIS = 9000
SURFACE = "fabric"
DENSITY = 900
WEARS = dict(title="Field Jacket", category="Tops")


def make(f, colour="58603f", dark="3c422c"):
    b = f.person()
    hem = ((0, 0, .84), (0, 0, -1))
    sleeves = [b.across(f"arm_lower_{s}", f"hand_{s}", .92) for s in "LR"]
    neck = ((-.01, 0, 1.475), (.25, 0, 1))
    # straight from the chest down: cloth hangs, it does not follow the waist
    jacket = f.cloth("torso", "arms", "legs", cuts=[hem, neck, *sleeves], gap=.012, smooth=6, tris=6200, loose=lambda x, y, z: .014 * max(0, min(1, (1.25 - z) / .2)) * (abs(y) < .24), name="jacket")
    f.part(jacket, "cloth", colour, wear=.25, dirt=.35, smooth=70, bone=b.bones, soft=.02)
    collar = f.cloth("torso", "neck", cuts=[((-.01, 0, 1.445), (-.25, 0, -1)), ((-.01, 0, 1.50), (.25, 0, 1))], gap=.020, thick=.005, smooth=3, tris=800, name="collar")
    f.part(collar, "cloth", dark, wear=.3, dirt=.3, smooth=70, bone=b.bones, soft=.02)

    # pockets and buttons, laid on the front
    def front(y, z):
        return f.onto(jacket, (1, y, z), (-1, 0, 0))
    for y in (-.085, .085):
        for z, tall in ((1.24, .12), (.95, .15)):
            x, _, _ = front(y, z)
            f.part(f.box(.012, .11, tall, at=(x + .001, y, z - tall / 2)).bevel(.004, 2), "cloth", colour, wear=.4, dirt=.4, bone=b.bones, soft=.02, name="pocket")
            f.part(f.box(.010, .116, .035, at=(x + .007, y, z + tall / 2 - .03)).bevel(.003, 2), "cloth", dark, wear=.4, dirt=.3, bone=b.bones, soft=.02, name="flap")
    for i in range(5):
        x, y, z = front(0, 1.36 - i * .105)
        f.part(f.cyl(.0085, .006, at=(x - .001, y, z), axis="x", segs=12).bevel(.0015, 1), "plastic", "2b2a24", wear=.2, dirt=.2, bone=b.bones, soft=.02, name="button")

    up = dict(right=(.22, -.36, 1.62), right_elbow=(-.2, -1, -.5), right_fingers=(0, 0, 1), right_palm=(1, 0, 0), right_fist=.05)
    left, right = ({**up, "right": (.20, y, 1.64), "right_fingers": (0, k, 1)} for y, k in ((-.28, .35), (-.44, -.35)))
    b.gesture("wave", 2.4, [(0, {}), (.45, left), (.75, right), (1.05, left), (1.35, right), (1.65, left), (2.3, {})])
    brow = dict(right=(.10, -.27, 1.60), right_elbow=(-.1, -1, -.35), right_fingers=(.0, .9, .45), right_palm=(.25, .2, -1), right_fist=0)
    b.gesture("salute", 2.2, [(0, {}), (.4, brow), (1.6, brow), (2.1, {})])
    far = dict(right=(.45, -.16, 1.40), right_elbow=(-.1, -.6, -1), right_fingers=(1, .1, 0), right_palm=(0, 1, -.4), right_fist=.0, head=(0, 0, 8))
    b.gesture("point", 1.8, [(0, {}), (.4, far), (1.2, far), (1.75, {})])
