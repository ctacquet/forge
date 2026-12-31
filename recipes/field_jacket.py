"""Field jacket for the s&box human, cut on its own body, with three gestures: wave, salute, point. Needs the game installed (it holds the body)."""
import math

import numpy as np

WEAR_WIDTH = .006
TRIS = 14000
SURFACE = "fabric"
DENSITY = 900
WEARS = dict(title="Field Jacket", category="Tops")
HEM = .872


def folds(x, y, z):
    """Cloth is never smooth: rings where the elbow bends, slack that falls from the chest to the hem."""
    side = abs(y)
    if side > .21:                                          # a sleeve, measured from the shoulder down
        down = (side - .19) * .6 + (1.37 - z) * .8
        near = math.exp(-((down - .27) / .09) ** 2)
        return .003 + .017 * near * (.5 + .5 * math.sin(down * 95 + 2.2 * math.atan2(x + .04, .06)))
    low = max(0, min(1, (1.28 - z) / .2))
    turn = math.atan2(y, x)
    waist = math.exp(-((z - 1.05) / .09) ** 2)
    return low * .014 + .013 * waist * (.5 + .5 * math.sin(z * 85 + 5 * math.sin(turn * 2))) + low * .002 * math.sin(turn * 7 + 1)


def make(f, colour="50543f", dark="3d4032"):
    b = f.person()
    hem = ((0, 0, .84), (0, 0, -1))
    sleeves = [b.across(f"arm_lower_{s}", f"hand_{s}", .92) for s in "LR"]
    neck = ((-.01, 0, 1.482), (.25, 0, 1))
    jacket = f.cloth("torso", "arms", "legs", cuts=[hem, neck, *sleeves], gap=.012, smooth=6, tris=9000, loose=folds, name="jacket")
    jacket.cut(f.box(2, 2, .4, at=(0, 0, HEM - .4)))        # one straight hem, whatever the body does under it
    cloth = dict(wear=.3, dirt=.45, bone=b.bones, soft=.02)
    f.part(jacket, "cloth", colour, smooth=70, **cloth)
    for s in "LR":
        (at, way), end = b.across(f"arm_lower_{s}", f"hand_{s}", .74), b.across(f"arm_lower_{s}", f"hand_{s}", .94)
        cuff = f.cloth("arms", cuts=[(at, tuple(-v for v in way)), end], gap=.022, thick=.004, smooth=6, tris=500, name="cuff")
        f.part(cuff, "cloth", colour, smooth=70, **cloth)

    # the collar: a strip that stands round the neck, folds over and lies on the shoulders
    skin = f.cloth("torso", "neck", cuts=[((0, 0, 1.30), (0, 0, -1))], gap=.002, smooth=3, tris=5000, name="skin")
    slant = lambda x: 1.468 - .25 * x                       # the jacket's own neck line
    turns = np.radians(np.arange(5, 356, 5))

    def reach(a, up):
        """How far the neck goes that way, evened out."""
        out = []
        for d in (-.12, 0, .12):
            r = .07
            for _ in range(3):
                x, y, _ = f.onto(skin, (0, 0, slant(r * math.cos(a + d)) + up), (math.cos(a + d), math.sin(a + d), 0))
                r = math.hypot(x, y)
            out.append(r)
        return sum(out) / 3
    foot, top = ([reach(a, up) for a in turns] for up in (-.012, .034))
    foot = np.minimum(foot, np.array(top) + .010)

    def over(x, y):
        """The height the collar must keep there: a little over the jacket, or over the rim of its neck when inside it."""
        for out in np.arange(0, .09, .004):
            k = 1 + out / math.hypot(x, y)
            try:
                return f.onto(jacket, (x * k, y * k, 1.62), (0, 0, -1))[2] + .008
            except Exception:                               # the opening of the neck
                pass
        return -1

    # the leaf goes down from the fold, and where it meets the shoulder it follows it: the same length of cloth everywhere
    fold = np.array([max([slant(r * math.cos(a)) + .034] + [over(q * math.cos(a), q * math.sin(a)) + .004 for q in np.arange(r, r + .034, .006)]) for a, r in zip(turns, top)])
    for _ in range(4):                                      # high enough to clear the shoulders, and even
        fold[1:-1] = np.maximum(fold[1:-1], (fold[:-2] + 2 * fold[1:-1] + fold[2:]) / 4)
    leaf = np.zeros((len(turns), 9, 2))
    for i, a in enumerate(turns):
        c, s = math.cos(a), math.sin(a)
        front = max(0, abs(a - math.pi) / math.pi - .62) / .38
        r, z, step = top[i] + .016, fold[i] + .002, (.071 + .021 * front) / 8
        leaf[i, 0] = r, z
        for k in range(1, 9):
            for down in range(80, -61, -4):
                dr, dz = step * math.cos(math.radians(down)), -step * math.sin(math.radians(down))
                if z + dz >= over((r + dr) * c, (r + dr) * s):
                    break
            r, z = r + dr, z + dz
            leaf[i, k] = r, z
    for _ in range(3):
        leaf[1:-1] = (leaf[:-2] + 2 * leaf[1:-1] + leaf[2:]) / 4

    def strip(u, v):
        """u: -1 to 1, from one front edge round the back to the other; v: 0 at the foot, 1 at the edge of the leaf."""
        a = math.pi + u * (math.pi - .10)
        front = max(0, abs(u) - .62) / .38
        r0, r1 = np.interp(a, turns, foot) + .004, np.interp(a, turns, top) + .010
        c, s = math.cos(a), math.sin(a)
        if v < .32:
            k = v / .32
            r = r0 + (r1 - r0) * k
            return np.array((r * c, r * s, slant(r0 * c) - .012 + (np.interp(a, turns, fold) - slant(r0 * c) + .012) * k))
        k = (v - .32) / .68
        r, z = (np.interp(k * 8, range(9), [np.interp(a, turns, leaf[:, j, m]) for j in range(9)]) for m in (0, 1))
        a += (-.30 if u > 0 else .30) * front * k           # the two points lean away from the middle
        x, y = r * math.cos(a), r * math.sin(a)
        return np.array((x, y, max(z, over(x, y) - .002)))

    def roll(x, y, z):
        u, v = x / .25, z / .12
        p = strip(u, v)
        du, dv = strip(min(1, u + .02), v) - strip(max(-1, u - .02), v), strip(u, min(1, v + .04)) - strip(u, max(0, v - .04))
        n = np.cross(du, dv)
        return tuple(p - n / (np.linalg.norm(n) + 1e-9) * y)
    f.part(f.box(.5, .004, .12).grid(.0145).warp(roll), "cloth", dark, smooth=70, name="collar", **cloth)

    # what is sewn on the front follows it
    def sewn(thick, wide, tall, y, z, out=0.0, colour=colour, name="pocket"):
        s = f.box(thick, wide, tall, at=(0, y, z - tall / 2)).bevel(min(thick, .006) * .45, 2).grid(.02)
        s.warp(lambda px, py, pz: (f.onto(jacket, (1, py, pz), (-1, 0, 0))[0] + px + out, py, pz))
        f.part(s, "cloth", colour, smooth=50, name=name, **cloth)

    def button(r, thick, y, z, out):
        x = f.onto(jacket, (1, y, z), (-1, 0, 0))[0]
        f.part(f.cyl(r, thick, at=(x + out, y, z), axis="x", segs=12).bevel(.0012, 1), "plastic", "2b2a24", wear=.2, dirt=.2, bone=b.bones, soft=.02, name="button")
    sewn(.008, .044, 1.42 - HEM, 0, (1.43 + HEM) / 2, name="placket")
    for y in (-.086, .086):
        for z, tall in ((1.235, .125), (1.045, .15)):
            sewn(.012, .108, tall, y, z - tall / 2 + .02)
            sewn(.010, .114, .040, y, z + .004, out=.006, name="flap")
            button(.006, .005, y, z - .006, .009)
    for i in range(5):
        button(.0085, .006, 0, 1.375 - i * .108, .002)

    up = dict(right=(.22, -.36, 1.62), right_elbow=(-.2, -1, -.5), right_fingers=(0, 0, 1), right_palm=(1, 0, 0), right_hand="open")
    left, right = ({**up, "right": (.20, y, 1.64), "right_fingers": (0, k, 1)} for y, k in ((-.28, .35), (-.44, -.35)))
    b.gesture("wave", 2.4, [(0, {}), (.45, left), (.75, right), (1.05, left), (1.35, right), (1.65, left), (2.3, {})])
    brow = dict(right=(.055, -.25, 1.585), right_elbow=(-.1, -1, -.35), right_fingers=(.05, .82, .57), right_palm=(.3, .45, -.8), right_hand="open")
    way = dict(right=(.24, -.36, 1.22), right_elbow=(-.4, -1, -.4), right_fingers=(.6, .3, .7), right_palm=(-.2, .9, -.3), right_hand="open")      # past its shoulder, in front
    b.gesture("salute", 2.2, [(0, {}), (.2, way), (.42, brow), (1.55, brow), (1.8, way), (2.1, {})])
    far = dict(right=(.45, -.16, 1.40), right_elbow=(-.1, -.6, -1), right_fingers=(1, .1, .22), right_palm=(0, .35, -1), right_hand="point", head=(0, 0, 8))
    b.gesture("point", 1.8, [(0, {}), (.4, far), (1.2, far), (1.75, {})])
    good = dict(right=(.32, -.24, 1.30), right_elbow=(-.3, -.8, -1), right_fingers=(1, .35, .1), right_palm=(-.35, 1, 0), right_hand="thumbs_up", head=(0, 6, 0))
    b.gesture("approve", 1.9, [(0, {}), (.4, good), (.6, {**good, "right": (.35, -.24, 1.27)}), (1.3, good), (1.9, {})])
