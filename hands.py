"""The shapes of a hand: how each finger bends, for the gestures of person.py. No Blender needed.

The angles are measured on the animations of Handcraft (https://github.com/kevintngo/handcraft), copyright (c) 2026 Kevin Ngo, MIT licence, whose text is that of LICENSE."""
import numpy as np

import fall

FINGERS = ("index", "middle", "ring", "pinky", "thumb")
# where the three bones of each finger look on a flat hand: x along the hand, y towards the thumb, z out of the palm
FLAT = {"index": ((.998, .063, 0),) * 3, "middle": ((1, .005, 0),) * 3, "ring": ((.998, -.061, 0),) * 3, "pinky": ((.989, -.150, 0),) * 3,
        "thumb": ((.589, .788, .180), (.619, .745, .249), (.650, .685, .330))}
# degrees about those three axes, for the three joints of each finger in that order, from the flat hand
SHAPES = {
    "relaxed": (((1, -12, 1), (1, -19, 0), (1, -9, 0)), ((0, -17, 0), (0, -24, 0), (0, -12, 0)), ((-2, -21, 0), (-2, -28, 0), (-1, -13, 0)), ((-6, -24, -1), (-5, -31, 0), (-2, -14, 0)), ((14, 8, -9), (9, -5, -7), (5, -3, -4))),
    "open": (((0, 6, 1), (0, 2, 0), (0, 2, 0)), ((0, 4, 1), (0, 1, 0), (0, 1, 0)), ((0, 2, 1), (0, 0, 0), (0, 1, 0)), ((0, 0, 1), (0, -3, 0), (0, -1, 0)), ((3, 7, -6), (3, -2, -3), (-1, 1, 1))),
    "fist": (((7, -70, 0), (6, -91, 0), (3, -55, 0)), ((1, -70, 0), (0, -93, 0), (0, -59, 0)), ((-7, -72, 1), (-6, -90, 0), (-4, -60, 0)), ((-18, -72, 1), (-13, -87, 0), (-9, -60, 0)), ((59, 14, 16), (25, -14, -20), (17, -10, -14))),
    "point": (((0, 3, 0), (0, -5, 0), (0, -3, 0)), ((1, -70, 0), (0, -93, 0), (0, -59, 0)), ((-7, -72, 1), (-6, -90, 0), (-4, -60, 0)), ((-18, -72, 1), (-13, -87, 0), (-9, -60, 0)), ((47, 11, 1), (16, -9, -13), (11, -6, -9))),
    "thumbs_up": (((6, -64, 0), (5, -83, 0), (3, -49, 0)), ((1, -67, 0), (0, -82, 0), (0, -50, 0)), ((-7, -69, 1), (-5, -84, 0), (-3, -52, 0)), ((-17, -70, 2), (-12, -82, 0), (-8, -51, 0)), ((-1, 13, 16), (0, 0, 0), (-5, 3, 4))),
    "two": (((-1, 7, 15), (0, -3, 0), (0, -2, 0)), ((0, 0, -1), (0, -11, 0), (0, -5, 0)), ((-7, -72, 1), (-6, -90, 0), (-4, -60, 0)), ((-18, -72, 1), (-13, -87, 0), (-9, -60, 0)), ((55, 14, 2), (14, -8, -11), (9, -5, -7))),
    "three": (((0, 2, 11), (0, -3, 0), (0, -1, 0)), ((0, 0, 2), (0, -4, 0), (0, -2, 0)), ((0, -1, -2), (0, -5, 0), (0, -1, 0)), ((-18, -72, 1), (-13, -87, 0), (-9, -60, 0)), ((42, 18, -11), (15, -8, -12), (7, -4, -6))),
    "four": (((0, 2, 8), (0, -3, 0), (0, -1, 0)), ((0, 0, 2), (0, -4, 0), (0, -2, 0)), ((0, -1, -2), (0, -4, 0), (0, -1, 0)), ((-1, -3, -5), (-1, -7, 0), (-1, -3, 0)), ((42, 18, -11), (15, -8, -12), (7, -4, -6))),
    "ok": (((2, -22, 2), (5, -72, 0), (3, -41, 0)), ((0, -2, 0), (0, -11, 0), (0, -5, 0)), ((0, 1, -1), (-1, -9, 0), (0, -3, 0)), ((0, 2, -3), (-1, -8, 0), (0, -2, 0)), ((67, 31, 0), (11, -6, -8), (6, -3, -5))),
    "pinch": (((1, -12, 2), (5, -75, 0), (3, -42, 0)), ((0, -21, 0), (0, -34, 0), (0, -16, 0)), ((-3, -29, -1), (-2, -38, 0), (-1, -17, 0)), ((-8, -32, -3), (-6, -42, 0), (-3, -21, 0)), ((74, 22, 4), (13, -7, -10), (5, -3, -4))),
    "grip": (((3, -28, 1), (4, -70, 0), (3, -43, 0)), ((1, -37, 1), (0, -73, 0), (0, -45, 0)), ((-3, -30, 0), (-4, -70, 0), (-3, -44, 0)), ((-2, -7, -3), (-9, -60, 0), (-7, -45, 0)), ((85, 20, 25), (15, -9, -12), (16, -9, -13))),
    "hook": (((2, -21, 1), (5, -81, 0), (3, -44, 0)), ((1, -32, 1), (0, -85, 0), (0, -50, 0)), ((-2, -23, 0), (-5, -82, 0), (-3, -48, 0)), ((-3, -10, -2), (-9, -60, 0), (-7, -49, 0)), ((82, 23, 22), (27, -15, -21), (17, -10, -14))),
}
# the folded finger that the thumb comes to hold: from one hand to another it is not as long nor as far, so its angles alone would leave it in the air
HELD = {"fist": "middle", "point": "middle", "two": "ring", "three": "pinky"}
THICK = .019                    # metres between the middle of a thumb and of the finger it presses


def turn(v):
    return fall.turning(np.radians(np.asarray(v, float))[None])[0]


def apart(a, b, c, d):
    """The distance between two segments, a-b and c-d."""
    k = np.linspace(0, 1, 9)[:, None]
    one, two = a + (b - a) * k, c + (d - c) * k
    return np.linalg.norm(one[:, None] - two[None], axis=2).min()


def shaped(name, rest, joints=None):
    """Degrees (15 x 3: finger by finger, joint by joint, about the axes of the hand) that bring a hand from how its bones are at rest to a shape.
    rest: {finger: where its bones look at rest, in the axes of the hand}: no two skeletons rest the same way. joints: {finger: where its three joints are}, in metres:
    the thumb then comes to touch the finger it holds."""
    import creature
    own = {}                                             # the turn of each bone on the one before
    for f, said in zip(FINGERS, SHAPES[name]):
        bent = whole = np.eye(3)
        own[f] = []
        for j in range(3):
            bent = bent @ turn(said[j])
            now = bent @ creature.toward(np.array(rest[f][j]), np.array(FLAT[f][j]))
            own[f].append(whole.T @ now)
            whole = now
    if joints and name in HELD:
        own["thumb"] = held(own, rest, joints, HELD[name])
    return np.array([np.degrees(fall.turned_by(t[None])[0]) for f in FINGERS for t in own[f]])


def chain(turns, rest, joints):
    """Where the joints of a finger and its tip go."""
    whole, out = np.eye(3), [np.array(joints[0])]
    long = [np.linalg.norm(joints[j + 1] - joints[j]) for j in range(2)]
    for t, way, much in zip(turns, rest, (*long, long[1])):
        whole = whole @ t
        out.append(out[-1] + whole @ np.array(way) * much)
    return out


def held(own, rest, joints, finger):
    """The turns of a thumb that lies on a finger: as near as can be to the ones it had, through no finger."""
    others = {f: chain(own[f], rest[f], joints[f]) for f in FINGERS[:4]}

    def off(v):
        at = chain([t @ turn(d) for t, d in zip(own["thumb"], v.reshape(3, 3))], rest["thumb"], joints["thumb"])
        said = [(apart(at[2], at[3], *others[finger][1:3]) - THICK) * 1000]
        said += [min(0.0, apart(at[k], at[k + 1], o[j], o[j + 1]) - THICK) * 1000 for o in others.values() for k in (1, 2) for j in range(3)]
        return np.r_[said, v * np.repeat((.02, .03, .03), 3)]
    v = np.zeros(9)
    for _ in range(80):
        now = off(v)
        slope = np.stack([(off(v + d) - now) / .5 for d in np.eye(9) * .5], 1)
        step = np.clip(np.linalg.solve(slope.T @ slope + .02 * np.eye(9), slope.T @ now), -8, 8)
        v = v - step
        if np.abs(step).max() < .05:
            break
    return [t @ turn(d) for t, d in zip(own["thumb"], v.reshape(3, 3))]
