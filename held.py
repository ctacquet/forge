"""What a hand holds: a weapon, a tool, a flask. Both hands of s&box's own first-person arms are laid on the object, their fingers closed until they
touch it, and its movements are made from there. The arms stay s&box's: their bones are read in the installed game, nothing of them is copied.

The object is drawn as it is held: x forward (the barrel, the edge of an axe), z up (the handle), in metres. In the view, the eye is at (0, 0, 0) and
looks along x."""
import math

import numpy as np

import compiled
import person as P
import rig as R

ARMS = "addons/content/Assets/weapons/shared/first_person/v_first_person_arms_human.vmdl_c"
ARMS_MODEL = "weapons/shared/first_person/v_first_person_arms_human.vmdl"
INCH = R.INCH
FINGERS = ("index", "middle", "ring", "pinky")
MOST = (92, 105, 75)            # degrees a finger closes at its three joints
FIELD = 80                      # degrees across the picture in the first person

# The kinds: how the body of the player carries it (a WeaponHolds of s&box), how the right hand takes it, how the left one does, where the grip is in the view (metres),
# how it is turned there (degrees), how hard it kicks
KINDS = {
    "pistol": dict(hold="pistol_two_handed", right="gun", left="cup", at=(.290, -.100, -.092), tilt=(5, 0, 0), kick=1.0),
    "smg": dict(hold="smg", right="gun", left="under", at=(.17, -.095, -.105), tilt=(4, 0, 0), kick=.55),
    "rifle": dict(hold="rifle", right="gun", left="under", at=(.17, -.095, -.108), tilt=(4, 0, 0), kick=.8),
    "shotgun": dict(hold="shotgun", right="gun", left="under", at=(.17, -.095, -.108), tilt=(4, 0, 0), kick=1.8),
    "melee": dict(hold="melee", right="fist", left=None, at=(.33, -.155, -.165), tilt=(-8, 12, 14), kick=0),
    "melee_two_handed": dict(hold="melee_two_handed", right="fist", left="fist", at=(.34, -.10, -.19), tilt=(-18, 8, 20), kick=0),
    "item": dict(hold="item", right="fist", left=None, at=(.34, -.14, -.165), tilt=(0, 0, 12), kick=0),
}
POSES = "addons/citizen/Assets/models/citizen_human/animations/retargeted/weapons"
STANCES = {"pistol": ("pistol_rh", "pistol_2h"), "pistol_two_handed": ("pistol_2h",), "smg": ("smg_2h",), "rifle": ("smg_2h",), "shotgun": ("shotgun_2h",), "melee": ("melee_weapons_2h",),
           "melee_two_handed": ("melee_weapons_2h",), "item": ("holditem_rh",)}
SHOULDERS = {"R": (-.28, -.177, -.134), "L": (-.224, -.05, -.125)}
ELBOWS = {"R": (-.1, -.55, -.8), "L": (-.1, .45, -.85)}
# the hands before their fingers close: way of the fingers and way from the little finger to the index; a left hand is told as it is, not as a mirror
GUN = dict(fingers=(.99, -.036, .156), up=(-.15, .10, .98), wrist=(-.050, -.029, -.0523))      # wrist: from the web between thumb and index
CUP = dict(fingers=(.980, -.096, -.174), up=(.199, .421, .885), wrist=(-.0633, .0407, -.0672))      # the palm on the left side of the handle, its fingers over the others
FIST = dict(fingers=(1, 0, -.06), up=(.06, 0, 1))
UNDER = dict(fingers=(.80, -.55, .20), up=(.405, .72, .36))
PALM = .070                     # from the wrist to where a bar crosses the palm
# a thumb along the side of a gun: where its tip goes from the grip, the least its last joint is to the left, and angles near the good ones
ALONG = {"gun": ((.048, .025, -.010), .012, (-25, 65, -6, 36, -45)), "cup": ((.060, .034, -.030), .022, (-41, 38, -16, -20, -25))}
LOOSE = {"index": (14, 18, 12), "middle": (18, 24, 16), "ring": (22, 28, 18), "pinky": (26, 30, 20), "thumb": (0, 8, 10)}


class Mover:
    """A pose of the object's own bones, for Rig.world."""

    def __init__(self, said):
        self.said = said

    def pose(self, t):
        return self.said


class View(R.Rig):
    """The bones of the first person: the arms, and the object's own under `weapon_root`."""

    def __init__(self, held):
        super().__init__()
        self.held = held

    def world(self, clip=None, t=0.0):
        if clip is None:
            return np.array(self.at, float), np.tile(np.eye(3), (len(self.names), 1, 1))
        places, turns = self.held.bones(clip.pose(t))
        return places, turns @ self.rest.transpose(0, 2, 1)


class Movement(R.Clip):
    """What a clip says is not turns of bones but where the object is, and what the hands do: see Held.action."""

    def __init__(self, name, seconds, says, loop):
        self.says = says
        super().__init__(name, seconds, None, loop, None)
        if seconds < 1:                                  # a slide goes back in two hundredths of a second
            self.frames = round(seconds * 2 * R.RATE) + 1

    def pose(self, t):
        return self.says(t * self.seconds)


def axes(fingers, up):
    """A hand: its x along the fingers, its y from the little finger to the index."""
    return P.frame(fingers, up)


def angles(turn):
    """The (x, y, z) degrees of a matrix: the other way of rig.turned."""
    return math.degrees(math.atan2(turn[2, 1], turn[2, 2])), math.degrees(-math.asin(max(-1, min(1, turn[2, 0])))), math.degrees(math.atan2(turn[1, 0], turn[0, 0]))


def spun(axis, degrees):
    return P.about(((1, 0, 0), (0, 1, 0), (0, 0, 1))["xyz".index(axis)], degrees)


class Shape:
    """How far points are from closed solids: less than 0 inside. Each piece apart, so that a face buried in another piece does not mislead."""

    def __init__(self, pieces, reach=.03):
        from mathutils.bvhtree import BVHTree
        self.reach, self.trees = reach, []
        for points, faces in pieces:
            points = np.asarray(points, float)
            self.trees.append((BVHTree.FromPolygons(points.tolist(), [list(map(int, f)) for f in faces]), points.min(0) - reach, points.max(0) + reach))

    def __call__(self, points):
        out = np.full(len(points), self.reach)
        for tree, lo, hi in self.trees:
            for i in np.flatnonzero(((points > lo) & (points < hi)).all(1)):
                at, normal, _, far = tree.find_nearest(points[i])          # without a limit: the middle of a thick object is far from its faces, and still inside
                if at is not None:
                    side = sum((p - q) * n for p, q, n in zip(points[i], at, normal))
                    out[i] = min(out[i], -far if side < 0 and self.within(tree, points[i]) else far)
        return out

    @staticmethod
    def within(tree, point):
        """Nearest to an edge, the side of one face says little: a line out of a closed solid crosses it an odd number of times."""
        way, at, n = (.313, .217, .925), tuple(point), 0
        while n < 40:
            hit = tree.ray_cast(at, way)[0]
            if hit is None:
                break
            n, at = n + 1, tuple(h + w * 1e-5 for h, w in zip(hit, way))
        return n % 2 == 1


class Hand:
    """One of the arms of the first person: its bones at rest, the skin on each, and the angles of its fingers."""

    def __init__(self, side, arms, skin):
        self.side, self.sign, self.arms = side, 1 if side == "R" else -1, arms
        names = arms["names"]
        self.names = [n for n in names if (n.startswith("finger_") or n.startswith("hold_")) and n.endswith("_" + side)]
        self.index = {n: names.index(n) for n in [*self.names, f"hand_{side}"]}
        self.local = {}
        for n in self.names:
            i = self.index[n]
            p = arms["up"][i]
            self.local[n] = names[p], arms["rest"][p].T @ (arms["at"][i] - arms["at"][p]), arms["rest"][p].T @ arms["rest"][i]
        self.skin = {}
        for n in [*self.names, f"hand_{side}"]:
            got = skin.get(n, ())
            if len(got) >= 8:
                self.skin[n] = np.asarray(got)[::max(1, len(got) // 60)]
            elif not n.startswith("hold_"):              # a body without fingers: something round
                far = next((self.local[m][1][0] for m in self.names if self.local[m][0] == n), .022)
                thick = .012 if "meta" in n or "hand" in n else .008
                self.skin[n] = np.array([(x, thick * math.cos(a), thick * math.sin(a)) for x in np.linspace(0, far, 5) for a in np.linspace(0, 2 * math.pi, 9)[:8]])

    def fingers(self, said):
        """{bone: angles}: said: {finger: (first joint, second, third, sideways, the first turned on itself)}."""
        out = {}
        for f, v in said.items():
            for j in range(3):
                out[f"finger_{f}_{j}_{self.side}"] = (v[j], *((*v, 0, 0)[3:5] if j == 0 else (0, 0)))
        return out

    def laid(self, at, turn, said, only=None):
        """{bone: (place, turn)} with the wrist there. only: just these fingers."""
        angles, out = self.fingers(said), {f"hand_{self.side}": (np.asarray(at, float), turn)}
        for n in self.names:
            if only and not n.startswith(tuple(f"finger_{f}_" for f in only)):
                continue
            up, place, rest = self.local[n]
            p, r = out[up]
            r2 = r @ rest
            if n in angles:
                bent, aside, wrung = angles[n]
                r2 = r2 @ spun("x", wrung) @ spun("z", aside) @ spun("y", self.sign * bent)
            out[n] = p + r @ place, r2
        return out

    def points(self, bones, only=lambda n: True):
        return {n: p + self.skin[n] @ r.T for n, (p, r) in bones.items() if n in self.skin and only(n)}

    # ---- closing
    def settled(self, at, turn, way, shape, far=.05, press=.002, roots=False):
        """The wrist moved along `way` until the palm touches, under the three last fingers: the rest of it is soft. It starts `far` before the place it is given.
        roots: the first joints touch too, for what lies across the open hand."""
        way = P.unit(way)
        rest = self.laid((0, 0, 0), turn, dict.fromkeys(FINGERS, (0, 0, 0)) if roots else LOOSE)
        palm = np.concatenate(list(self.points(rest, lambda n: "meta" in n and "index" not in n or roots and "_0_" in n and "thumb" not in n).values()))
        was = None
        for d in np.arange(-far, far * 2, .0015):
            if shape(palm + at + way * d).min() < -press:
                break
            was = d
        return None if was is None else np.asarray(at, float) + way * was

    def closed(self, at, turn, shape, only=FINGERS, press=.0008, start=-12):
        """Each finger closes at its three joints together; a joint stops when closing more would push what it carries into something."""
        said = {}

        def deep(f, angles):
            laid = self.points(self.laid(at, turn, {f: angles}, (f,)))
            return [max(0, -shape(laid[f"finger_{f}_{m}_{self.side}"]).min() - press) for m in range(3)]
        for f in only:
            now, moving = [start, 0, 0], [True] * 3
            was = deep(f, now)
            while any(moving):
                for j in range(3):
                    if not moving[j]:
                        continue
                    step = [*now]
                    step[j] += 3
                    if step[j] > MOST[j]:
                        moving[j] = False
                        continue
                    then = deep(f, step)
                    hits = [m for m in range(j, 3) if then[m] > was[m] + 2e-4]
                    if hits:
                        moving[:min(hits) + 1] = [False] * (min(hits) + 1)
                    else:
                        now, was = step, then
            said[f] = tuple(now)
        return said

    def reaching(self, at, turn, shape, finger, target, start, limits, spot=None, near=6.0):
        """Angles of a finger that bring its tip to a place, without going through anything."""
        tip = f"finger_{finger}_2_{self.side}"
        if spot is None:                                 # the pad: the palm side of its last bone, two thirds of the way along
            skin = self.skin[tip]
            some = skin[(skin[:, 0] > np.quantile(skin[:, 0], .5)) & (-skin[:, 2] * self.sign > np.quantile(-skin[:, 2] * self.sign, .7))]
            spot = some.mean(0) if len(some) else skin.mean(0)
        target = np.asarray(target, float)

        def cost(v):
            laid = self.laid(at, turn, {finger: v}, (finger,))
            p, r = laid[tip]
            deep = sum(np.clip(-shape(q) - .0008, 0, None).max() for n, q in self.points(laid, lambda n: n.startswith(f"finger_{finger}_") and "meta" not in n).items())
            return np.linalg.norm(p + r @ spot - target) + near * deep + 1e-5 * sum(abs(a - b) for a, b in zip(v, start))
        best = min((tuple(float(c) for c in v) for v in np.stack(np.meshgrid(*[np.linspace(a, b, 5) for a, b in limits]), -1).reshape(-1, 4)), key=cost)
        least, step = cost(best), 12.0
        while step > .4:
            better = False
            for i in range(4):
                for s in (step, -step):
                    v = list(best)
                    v[i] = min(limits[i][1], max(limits[i][0], v[i] + s))
                    c = cost(v)
                    if c < least:
                        best, least, better = tuple(v), c, True
            if not better:
                step /= 2
        return best

    def along(self, at, turn, shape, target, left, near):
        """Angles of a thumb that lies along the side of a gun: its tip at a place, its two last bones on what is under them."""
        target, tip, limits = np.array(target), f"finger_thumb_2_{self.side}", ((-50, 60), (-25, 70), (-25, 80), (-60, 60), (-45, 45))

        def cost(v):
            laid = self.laid(at, turn, {"thumb": v}, ("thumb",))
            p, r = laid[tip]
            gaps = {n: shape(q).min() for n, q in self.points(laid, lambda n: n.startswith("finger_thumb_")).items()}
            return (np.linalg.norm(p + r @ (.018, 0, 0) - target) + 6 * sum(max(0, -d - .0008) for d in gaps.values()) + sum(max(0, d - .0005) for n, d in gaps.items() if "_0_" not in n)
                    + 10 * max(0, left - p[1]))
        rng = np.random.default_rng(0)
        held = lambda v: np.clip(v, *np.array(limits, float).T)
        starts = sorted((held(near + rng.normal(0, 14, 5)) for _ in range(150)), key=cost)[:2] + [held(near)]
        ends = []
        for v in starts:
            least, step = cost(v), 10.0
            while step > .5:
                tries = [held(v + rng.normal(0, step, 5)) for _ in range(14)]
                costs = [cost(w) for w in tries]
                if min(costs) < least:
                    least, v = min(costs), tries[int(np.argmin(costs))]
                else:
                    step *= .6
            ends.append((least, tuple(float(a) for a in v)))
        return min(ends)[1]


class Held:
    def __init__(self, rig, kind, grip, game, parts, left, left_way, right_way, trigger, muzzle, eject, sight, view, tilt, hold, kick):
        if kind not in KINDS:
            raise R.RigError(f"held: no kind {kind}: {', '.join(KINDS)}")
        k = KINDS[kind]
        self.kind, self.own, self.said = kind, rig, k
        self.grip = np.array(grip, float)
        self.hold = hold or (k["hold"] if left is not False or k["left"] != "cup" else "pistol")
        self.muzzle, self.eject, self.sight, self.trigger = (None if v is None else np.array(v, float) for v in (muzzle, eject, sight, trigger))
        self.base = np.array(k["at"] if view is None else view, float), R.turned(k["tilt"] if tilt is None else tilt)
        self.kick = k["kick"] if kick is None else kick
        file = game / ARMS
        if not file.exists():
            raise R.RigError(f"held: the arms of the first person are not where they were in s&box: {file}")
        arms = compiled.skeleton(file)
        arms["at"] = arms["at"] / INCH
        self.human = P.Person(R.Rig(), game / P.BODY)
        self.game = game
        self.hands = {s: Hand(s, arms, self.skins(s)) for s in "RL"}
        self.arms = arms
        # the bones: the arms, and the object's own in the place of weapon_root's children
        self.view = View(self)
        # `root` is the arms' own; a bone of the object may not be called as one of theirs
        clash = [n for n in rig.names[1:] if n in arms["names"]]
        if clash:
            raise R.RigError(f"held: the bone {clash[0]} is called as one of the arms: give it another name")
        last = len(arms["names"])
        root = arms["names"].index("weapon_root")
        names = [*arms["names"], *rig.names[1:]]
        up = [*arms["up"], *(root if p == 0 else last + p - 1 for p in rig.up[1:])]
        at = np.concatenate([arms["at"], np.array(rig.at[1:]).reshape(-1, 3)])
        rest = np.concatenate([arms["rest"], np.tile(np.eye(3), (len(rig.names) - 1, 1, 1))])
        moved = [i for i, n in enumerate(names[:last]) if n.startswith("weapon_")]          # the object lies at rest where the recipe draws it
        at[moved] -= arms["at"][root]
        self.view.adopt(names, up, at, rest, None, INCH)
        self.root = root
        self.parts, pieces = parts, [q for _, p in parts for q in p]
        self.shape = Shape(pieces)
        self.take(left, left_way, right_way, pieces)
        self.actions, self.lasts = {}, {}
        self.always()

    def skins(self, side):
        h, out = self.human, {}
        for i, n in enumerate(h.names):
            if n.endswith("_" + side) and n.startswith(("finger_", "hand_")):
                mine = h.index[np.arange(len(h.index)), h.weight.argmax(1)] == i
                out[n] = (h.points[mine] - h.rig.at[i]) @ h.rig.rest[i]
        return out

    # ---- the hands on the object, in its own axes
    def take(self, left, left_way, right_way, pieces):
        """Lays the hands, and closes their fingers."""
        r, k = self.hands["R"], self.said
        self.on, self.closed, self.second = {}, {}, LOOSE
        if k["right"] == "gun":
            at, turn, said = self.gripped(r, right_way)
        else:
            turn = axes(*(right_way or (FIST["fingers"], FIST["up"])))
            out = -turn[:, 2]
            at = r.settled(self.grip - turn[:, 0] * PALM - out * .02, turn, out, self.shape, .06)
        if at is None:
            raise R.RigError(f"held: the right hand cannot come to grip={tuple(float(v) for v in self.grip)}: something of the object is in its way")
        if k["right"] != "gun":
            said = r.closed(at, turn, self.shape)
        if self.trigger is not None:
            said["index"] = r.reaching(at, turn, self.shape, "index", self.trigger + (.002, 0, 0), (10, 30, 20, 0), ((-20, 60), (0, 90), (0, 60), (-14, 14)))
        said["thumb"] = self.thumb(r, at, turn, k["right"], self.shape)
        self.on["R"], self.closed["R"] = (at, turn), said
        way = left if isinstance(left, str) else k["left"]
        if left is False or left is None and way is None:
            return
        l = self.hands["L"]
        point = None if left is None or isinstance(left, str) else np.array(left, float)
        if point is not None and way in (None, "cup"):
            way = "fist"
        if way == "under" and point is None:
            raise R.RigError(f"held: say where the left hand holds the {self.kind}: left=(x, y, z), under its fore-end (or left=False for none)")
        hand = self.skin_of("R", self.on["R"], said)
        shape = Shape([*pieces, hand])
        if way == "cup":
            turn = axes(CUP["fingers"], CUP["up"])
            at = l.settled(self.grip + CUP["wrist"], turn, (0, -1, 0), shape, .03)
        else:
            said = {"under": UNDER, "fist": FIST}[way]
            turn = axes(*(left_way or (said["fingers"], said["up"])))
            out = turn[:, 2]
            point = self.grip - (0, 0, .12) if point is None else point
            at = l.settled(point - turn[:, 0] * PALM - out * .02, turn, out, shape, .06, roots=way == "under")
        if at is None:
            raise R.RigError("held: the left hand cannot come to its place: something of the object, or the right hand, is in its way")
        said = l.closed(at, turn, shape)
        said["thumb"] = self.thumb(l, at, turn, way, shape)
        self.on["L"], self.closed["L"] = (at, turn), said

    def gripped(self, r, way):
        """(wrist, turn, fingers) of the right hand on the handle of a gun: upright for a pistol grip, and leaning forward as far as a sloping stock asks."""
        first, best = axes(GUN["fingers"], GUN["up"]), None
        for lean in (0,) if way else range(0, 61, 10):
            turn = axes(*way) if way else R.turned((0, lean, 0)) @ first
            at = r.settled(self.grip + turn @ first.T @ GUN["wrist"], turn, (0, 1, 0), self.shape, .03)
            if at is None:
                continue
            said = r.closed(at, turn, self.shape)
            touch = [self.shape(q).min() for q in r.points(r.laid(at, turn, said), lambda n: "_1_" in n or "_2_" in n if "index" not in n and "thumb" not in n else False).values()]
            bad = max(0, -min(touch) - .004) + max(0, max(touch[1::2]) - .004) * .3 + lean * 4e-5             # fingers in the handle, then fingers in the air
            if best is None or bad < best[0] - 1e-6:
                best = bad, at, turn, said
            if bad < .001:
                break
        return best[1:] if best else (None, first, None)

    def thumb(self, h, at, turn, how, shape):
        """Along the side of a gun, round a handle."""
        out = turn[:, 2] * -h.sign                       # from the palm to the object
        spot = (0.018, 0, 0)
        if how in ALONG:                                 # along its left side, pointing ahead
            tip, left, near = ALONG[how]
            return h.along(at, turn, shape, self.grip + tip, self.grip[1] + left, near)
        where = self.grip if h.side == "R" else at + turn[:, 0] * PALM + out * .03
        line = shape(where + out * np.linspace(0, .08, 81)[:, None])
        r = np.linspace(0, .08, 81)[int(np.argmax(line > 0)) if (line > 0).any() else -1]          # how thick it is on that side, 8 cm at most
        round_ = min(math.radians(205), .100 / (r + .009))             # as far round as a thumb is long
        tip = where + (r + .009) * (-out * math.cos(round_) - turn[:, 0] * math.sin(round_)) + turn[:, 1] * .028
        return h.reaching(at, turn, shape, "thumb", tip, (0, 10, 10, 0), ((-30, 45), (-5, 55), (-5, 60), (-35, 35)), spot, 8.0)

    def skin_of(self, side, on, said):
        """(points, faces) of a hand of the human where it is."""
        bones = self.hands[side].laid(*on, said)
        return self.flesh(bones, tuple(f"finger_{f}" for f in (*FINGERS, "thumb")) + ("hand_",), side)

    def flesh(self, bones, starts, side=None, rim=False):
        """The human's skin on bones that are placed: {bone: (place, turn)}. rim: with the faces that are only partly of them."""
        h = self.human
        wanted = [i for i, n in enumerate(h.names) if n.startswith(starts) and (side is None or n.endswith("_" + side) or f"_{side}_" in n)]
        main = h.index[np.arange(len(h.index)), h.weight.argmax(1)]
        keep = np.isin(main, wanted)
        faces = h.faces[keep[h.faces].any(1) if rim else keep[h.faces].all(1)]
        used, faces = np.unique(faces, return_inverse=True)
        out, total = np.zeros((len(used), 3)), np.zeros(len(used))
        for c in range(h.index.shape[1]):
            for b in np.unique(h.index[used, c]):
                got = bones.get(h.names[b]) or bones.get(h.names[h.rig.up[b]])
                if got is None:
                    continue
                rows = h.index[used, c] == b
                w = h.weight[used[rows], c]
                p = (h.points[used[rows]] - h.rig.at[b]) @ h.rig.rest[b]
                out[rows] += w[:, None] * (got[0] + p @ got[1].T)
                total[rows] += w
        return out / np.maximum(total, 1e-6)[:, None], faces.reshape(-1, 3)

    # ---- a moment: where everything is
    def moment(self, move=(0, 0, 0), rot=(0, 0, 0), left=(0, 0, 0), left_rot=(0, 0, 0), left_open=0.0, left_on=0.0, squeeze=0.0, right=(0, 0, 0), right_open=0.0, parts=None):
        """The object: moved by `move` in the view and turned by `rot` about its grip; a hand: moved off its place by `left`, in the object's axes."""
        turn = R.turned(rot) @ self.base[1]
        at = self.base[0] + move - turn @ self.grip
        return dict(at=at, turn=turn, left=np.array(left, float), left_rot=left_rot, left_open=left_open, left_on=left_on, squeeze=squeeze, right=np.array(right, float), right_open=right_open, parts=parts or {})

    def bones(self, m):
        """(places, turns) in the view of every bone, from what `moment` gives."""
        v = self.view
        at, rest = np.array(v.at, float), v.rest
        turns = rest.copy()
        n = len(self.arms["names"])
        places, own = self.own.world(Mover(m["parts"]))
        for i in range(len(v.names)):
            if i >= n:
                at[i], turns[i] = m["at"] + m["turn"] @ places[i - n + 1], m["turn"] @ own[i - n + 1]
            elif v.names[i].startswith("weapon_"):
                at[i], turns[i] = m["at"] + m["turn"] @ at[i], m["turn"] @ rest[i]
        for s, gone, spread, spin in (("R", m["right"], m["right_open"], (0, 0, 0)), ("L", m["left"], m["left_open"], m["left_rot"])):
            h = self.hands[s]
            if s in self.on:
                (p, r), said = self.on[s], self.closed[s]
                if s == "L" and m["left_on"]:
                    said = {f: tuple(a + (b - a) * m["left_on"] for a, b in zip((*q, 0, 0)[:5], (*self.second[f], 0, 0))) for f, q in said.items()}
                said = {f: tuple(a + (b - a) * spread for a, b in zip((*q, 0, 0)[:5], (*LOOSE[f], 0, 0))) for f, q in said.items()}
                if s == "R" and self.trigger is not None and m["squeeze"]:
                    q = said["index"]
                    said["index"] = (q[0] + 2 * m["squeeze"], q[1] + 7 * m["squeeze"], q[2] + 5 * m["squeeze"], *q[3:])
                r = R.turned(spin) @ r
                p, r = m["at"] + m["turn"] @ (p + gone), m["turn"] @ r
            else:                                        # out of sight, beside the body
                p, r, said = np.array((.10, .22, -.55)), axes((.8, -.2, -.5), (.3, .2, .9)), LOOSE
            for b, (q, w) in {**self.arm(s, p, r), **h.laid(p, r, said)}.items():
                i = v.names.index(b)
                at[i], turns[i] = q, w
        return at, turns

    def arm(self, s, wrist, turn):
        """{bone: (place, turn)} from the shoulder to the wrist."""
        a = self.arms
        i, j, k = (a["names"].index(f"{n}_{s}") for n in ("arm_upper", "arm_lower", "hand"))
        A, B, C = a["at"][i], a["at"][j], a["at"][k]
        upper, lower = np.linalg.norm(B - A), np.linalg.norm(C - B)
        shoulder = np.array(SHOULDERS[s])
        to = wrist - shoulder
        far = np.linalg.norm(to)
        most, least = (upper + lower) * .985, abs(upper - lower) + .06
        if not least < far < most:                       # the shoulder is out of sight: it comes along
            shoulder = wrist - to / far * min(most, max(least, far))
            to = wrist - shoulder
            far = np.linalg.norm(to)
        f = P.frame(to, ELBOWS[s])
        along = (upper ** 2 - lower ** 2 + far ** 2) / (2 * far)
        elbow = shoulder + f[:, 0] * along + f[:, 1] * math.sqrt(max(upper ** 2 - along ** 2, 0))
        was = B - (A + P.unit(C - A) * ((B - A) @ P.unit(C - A)))
        side, now = np.cross(C - A, was), np.cross(to, f[:, 1])
        one = P.frame(elbow - shoulder, now) @ P.frame(B - A, side).T @ a["rest"][i]
        two = P.frame(wrist - elbow, now) @ P.frame(C - B, side).T @ a["rest"][j]
        c = a["names"].index(f"clavicle_{s}")
        out = {f"clavicle_{s}": (shoulder - one @ a["rest"][i].T @ (A - a["at"][c]), one @ a["rest"][i].T @ a["rest"][c]), f"arm_upper_{s}": (shoulder, one), f"arm_lower_{s}": (elbow, two)}
        # the forearm turns with the hand, more and more towards the wrist
        wrung = (a["rest"][j].T @ a["rest"][k]).T @ two.T @ turn
        angle = math.degrees(2 * math.atan2(wrung[2, 1] - wrung[1, 2], 2 * (1 + np.trace(wrung)) / 2))
        for n, share in (("twistctrl0", .2), ("twist0", .2), ("twistctrl1", .65), ("twist1", .65), ("twistctrl2", 1), ("twist2", 1)):
            name = f"arm_lower_{s}_{n}"
            if name in a["names"]:
                t = a["names"].index(name)
                out[name] = elbow + two @ a["rest"][j].T @ (a["at"][t] - B), two @ a["rest"][j].T @ a["rest"][t] @ spun("x", angle * share)
        return out

    # ---- movements
    def action(self, name, seconds, keys, loop=False, over=0.0):
        """A movement of the first person. keys: [(second, {what differs from holding it still})], and it may say
        move, rot: the object, in metres in the view (x away from the eye, y left, z up) and degrees about its grip;
        left, left_rot, left_open: the left hand off its place, in the object's axes, and how open it is, 0 to 1; right, right_open; squeeze: the trigger, 0 to 1;
        parts: {bone of the object: (degrees, metres)}. The game plays it when `b_<name>` is triggered."""
        self.moves(name, seconds, keys, loop)
        self.actions[name] = f"b_{name}"

    def moves(self, name, seconds, keys, loop=False, base=None):
        rest = dict(move=(0, 0, 0), rot=(0, 0, 0), left=(0, 0, 0), left_rot=(0, 0, 0), left_open=(0,), left_on=(0,), squeeze=(0,), right=(0, 0, 0), right_open=(0,))
        keys = sorted(keys, key=lambda k: k[0])
        if not keys or keys[-1][0] > seconds + 1e-6:
            raise R.RigError(f"{name}: its keys must end by {seconds} s")
        tracks, parts = {}, {}
        for t, said in keys:
            for what, v in said.items():
                if what == "parts":
                    for bone, w in v.items():
                        self.own.index(bone)
                        turn, shift = w if isinstance(w[0], (tuple, list)) else (w, (0, 0, 0))
                        parts.setdefault(bone, []).append((t, (*turn, *shift)))
                elif what in rest:
                    tracks.setdefault(what, []).append((t, np.atleast_1d(np.array(v, float))))
                else:
                    raise R.RigError(f"{name}: a key knows no {what}: {', '.join(rest)}, parts")

        def says(t):
            m = {k: R.glide(v, t) for k, v in tracks.items()}
            m = {k: (float(v[0]) if len(rest[k]) == 1 else v) for k, v in m.items()}
            if base:
                first = base(t)
                m = {**first, **{k: first.get(k, 0) + v if k in ("move", "rot") else v for k, v in m.items()}}
            return self.moment(**m, parts={b: (tuple(q[:3]), tuple(q[3:])) for b, q in ((b, R.glide(k, t)) for b, k in parts.items())})
        if name in self.view.clips:
            raise R.RigError(f"two movements are called {name}")
        self.view.clips[name] = Movement(name, seconds, says, loop)

    def aimed(self):
        """(move, rot) that bring the sight before the eye."""
        turn = self.base[1].T                            # straight ahead
        far = max(.27, .27 + self.grip[0] - self.sight[0]) if self.said["left"] != "under" else .20
        want = np.array((far, 0, 0)) + (self.grip - self.sight)
        rot = turn                                       # R.turned(rot) @ base = straight
        return want - self.base[0], np.array(angles(rot))

    def always(self):
        """What everything held can do."""
        s = 2 * math.pi

        def breath(t, much=1.0):
            a = s * t / 4
            return dict(move=np.array((0, .0006 * math.sin(a), .0016 * math.sin(a - .6))) * much, rot=np.array((.25 * math.sin(a + 1), .35 * math.sin(a), .2 * math.sin(a))) * much)
        self.breath = breath
        self.moves("idle", 4, [(0, {}), (4, {})], True, breath)
        low = dict(move=(-.05, .02, -.24), rot=(12, 42, 14))
        self.moves("deploy", .6, [(0, low), (.32, dict(move=(.004, 0, .008), rot=(-2, -4, -1))), (.6, dict(move=(0, 0, 0), rot=(0, 0, 0)))])
        self.moves("holster", .35, [(0, dict(move=(0, 0, 0), rot=(0, 0, 0))), (.35, low)])
        gun = self.said["right"] == "gun"
        long = self.said["left"] == "under"

        def stride(t):
            a = s * t / .7
            put, turned = ((.03, .05, .035), (-8, -4, 42)) if long else ((-.02, .05, .012), (-8, 14, 32)) if gun else ((-.03, -.01, -.05), (-6, 14, 8))
            return dict(move=np.array(put) + (0, .014 * math.sin(a), .010 * math.sin(2 * a)), rot=np.array(turned) + (3 * math.sin(a), 2 * math.sin(2 * a), 4 * math.sin(a)))
        self.moves("sprint", .7, [(0, {}), (.7, {})], True, stride)
        if self.sight is not None:
            move, rot = self.aimed()
            self.moves("aim", 4, [(0, {}), (4, {})], True, lambda t: {k: v * .15 + w for (k, v), w in zip(breath(t).items(), (move, rot))})

    def shot(self, name, seconds, extra=()):
        """A clip, and the same one aimed: the kick is felt less there."""
        def add(keys):
            for t, said in extra:
                keys.append((t, said))
            return keys
        k = self.kick
        kick = lambda m: add([(0, dict(move=(0, 0, 0), rot=(0, 0, 0))), (.045, dict(move=(-.026 * k * m, 0, .004 * k * m), rot=(1.2 * k * m, -6.5 * k * m, .8 * k * m))),
                              (.13, dict(move=(-.012 * k * m, 0, .005 * k * m), rot=(-.6 * k * m, -4 * k * m, -.4 * k * m))), (seconds, dict(move=(0, 0, 0), rot=(0, 0, 0)))])
        self.moves(name, seconds, kick(1))
        if self.sight is not None:
            move, rot = self.aimed()
            self.moves(f"aim_{name}", seconds, kick(.35), base=lambda t: dict(move=move, rot=rot))

    def fire(self, slide=None, back=.03, hammer=None, trigger=None, pump=None, seconds=.35, moves=None):
        """A shot. slide: the bone that goes back by `back` metres and returns; hammer: a bone, or (bone, degrees), that falls; trigger: a bone, or (bone, degrees).
        pump: (bone, metres), the fore-end that the left hand draws back and pushes home after the shot; seconds=.9 leaves it the time.
        moves: [(second, {bone: (degrees, metres)})] for anything else."""
        extra = [(0, dict(squeeze=1)), (.09, dict(squeeze=1)), (.2, dict(squeeze=0))]
        dry = [(0, dict(squeeze=0)), (.05, dict(squeeze=1)), (.12, dict(squeeze=1)), (.22, dict(squeeze=0))]
        if slide:
            extra += [(t, dict(parts={slide: ((0, 0, 0), (-back * x, 0, 0))})) for t, x in ((0, 0), (.034, 1), (.06, 1), (.11, 0))]
        for said, degrees in ((hammer, -45), (trigger, 14)):
            if said:
                bone, degrees = said if isinstance(said, tuple) else (said, degrees)
                if said is hammer:                       # it has fallen, and the slide cocks it again
                    extra += [(t, dict(parts={bone: (0, degrees * x, 0)})) for t, x in ((0, 1), (.034, 0), (.11, 0))]
                    dry += [(t, dict(parts={bone: (0, degrees * x, 0)})) for t, x in ((0, 0), (.05, 0), (.06, 1), (.10, 1), (.2, 0))]
                else:
                    extra += [(t, dict(parts={bone: (0, degrees * x, 0)})) for t, x in ((0, 1), (.09, 1), (.2, 0))]
                    dry += [(t, dict(parts={bone: (0, degrees * x, 0)})) for t, x in ((0, 0), (.05, 1), (.12, 1), (.22, 0))]
        if pump:
            bone, back = pump
            extra += [(share * seconds, dict(left=(-back * x, 0, 0), parts={bone: ((0, 0, 0), (-back * x, 0, 0))})) for share, x in ((0, 0), (.32, 0), (.52, 1), (.6, 1), (.8, 0))]
        for t, said in moves or ():
            extra.append((t, dict(parts=said)))
        self.shot("fire", seconds, extra)
        self.moves("dry", .3, [(0, dict(rot=(0, 0, 0))), (.06, dict(rot=(.4, .8, 0))), (.3, dict(rot=(0, 0, 0))), *dry])
        self.lasts["attack"] = seconds

    def reload(self, magazine, way=(0, 0, -1), out=.16, seconds=1.9, tilt=None):
        """The left hand takes out the magazine, a bone of the object, along `way`, and brings another one."""
        if "L" not in self.on:
            raise R.RigError("reload: no left hand holds this object")
        i = self.own.index(magazine)
        way, end = P.unit(way), self.own.tip[i] if self.own.tip[i] is not None else self.own.at[i]
        t = lambda share: round(share * seconds, 4)
        # the hand round its foot, from the left
        l, shape = self.hands["L"], Shape([q for b, p in self.parts if b == magazine for q in p])
        if not shape.trees:
            raise R.RigError(f"reload: no part has the bone {magazine}")
        turn = axes((.85, -.35, .30), -way)
        at = l.settled(end - way * .026 - turn[:, 0] * PALM - turn[:, 2] * .02, turn, turn[:, 2], shape, .06)
        if at is None:
            raise R.RigError(f"reload: the left hand cannot take {magazine}: is its tip= at its foot?")
        self.second = l.closed(at, turn, shape)
        self.second["thumb"] = l.reaching(at, turn, shape, "thumb", end - way * .045 + (0, .014, 0), (0, 10, 10, 0), ((-30, 45), (-5, 55), (-5, 60), (-35, 35)), (.018, 0, 0), 8.0)
        hand, spin = at - self.on["L"][0], angles(turn @ self.on["L"][1].T)
        off, away = way * out, way * (out + .16) + np.array((-.08, .05, 0))
        long = self.said["left"] == "under"
        lean = tilt or ((14, -10, 12) if long else (24, -16, 14))
        up = np.array((-.012, .018, .022) if long else (.02, .045, .082))
        keys = [(0, dict(move=(0, 0, 0), rot=(0, 0, 0))), (t(.18), dict(move=up, rot=lean)), (t(.42), dict(move=up + (-.002, .003, -.005), rot=np.array(lean) + (3, 2, 0))),
                (t(.62), dict(move=up + (0, 0, -.004), rot=np.array(lean) + (-2, -1, 0))), (t(.665), dict(move=up + (0, 0, .012), rot=np.array(lean) + (-1, -5, 0))),
                (t(.76), dict(move=up * .85, rot=np.array(lean) * .85)), (seconds, dict(move=(0, 0, 0), rot=(0, 0, 0)))]
        still, gone = (0, 0, 0), (0, 0, 0)
        for share, where in ((0, still), (.17, still), (.32, off), (.40, away), (.46, away), (.56, off), (.655, still), (1, still)):
            keys.append((t(share), dict(parts={magazine: (gone, tuple(np.array(where, float)))})))
        under = hand + way * .05                         # the magazine is in: the palm pushes its foot
        for share, where, turn, on, spread in ((0, still, still, 0, 0), (.06, (-.02, .035, -.02), np.array(spin) * .3, 0, .6), (.17, under, spin, .6, .5), (.25, hand + off * .55 + way * .01, spin, 1, 0), (.32, hand + off, spin, 1, 0),
                                               (.40, hand + away, spin, 1, 0), (.46, hand + away, spin, 1, 0), (.56, hand + off, spin, 1, 0), (.62, hand + off * .4 + way * .03, spin, .8, .3), (.655, under, spin, .6, .5),
                                               (.70, under + way * .02, spin, .5, .7), (.86, (-.02, .035, -.02), np.array(spin) * .3, 0, .5), (.95, still, still, 0, 0)):
            keys.append((t(share), dict(left=tuple(np.array(where, float)), left_rot=tuple(turn), left_on=on, left_open=spread)))
        self.moves("reload", seconds, keys)
        self.lasts["reload"] = seconds

    def swing(self, seconds=.65, hit=.22):
        """Two blows, one from each side; the second one follows the first."""
        rest, h = dict(move=(0, 0, 0), rot=(0, 0, 0)), hit
        self.moves("swing", seconds, [(0, rest), (h * .5, dict(move=(-.05, -.05, .10), rot=(24, -38, -22))), (h, dict(move=(.13, .09, -.01), rot=(-28, 62, 30))),
                                      (h * 1.45, dict(move=(.10, .17, -.05), rot=(-40, 80, 46))), (seconds * .78, dict(move=(-.02, .04, -.03), rot=(-10, 20, 12))), (seconds, rest)])
        self.moves("swing_back", seconds, [(0, rest), (h * .5, dict(move=(-.04, .13, .05), rot=(-50, -14, 48))), (h, dict(move=(.12, .06, .02), rot=(-58, 58, 4))),
                                           (h * 1.45, dict(move=(.08, -.04, .0), rot=(-50, 66, -38))), (seconds * .78, dict(move=(-.02, -.02, -.02), rot=(-12, 18, -10))), (seconds, rest)])
        self.lasts["attack"] = seconds
        self.lasts["hit"] = hit

    def use(self, mouth, seconds=2.6, tip=98, moves=None):
        """Brought to the mouth and tipped: a drink. mouth: the opening, on the object; moves: [(second, {bone: ...})], for a cap."""
        lips, turn = np.array((.105, 0, -.070)), self.base[1]
        keys = [(0, dict(move=(0, 0, 0), rot=(0, 0, 0)))]
        for share, much, near, off in ((.22, .40, 1, (.13, -.03, .05)), (.36, .78, 1, (0, 0, 0)), (.52, .92, 1, (0, 0, 0)), (.68, 1, 1, (0, 0, 0)), (.82, .45, 1, (.14, -.04, .05))):       # on its way it stays before the eye
            rot = np.array((6 * near, -tip * much, 14 * near))
            keys.append((seconds * share, dict(rot=rot, move=(lips + off - (R.turned(rot) @ turn @ (np.array(mouth, float) - self.grip)) - self.base[0]) * near)))
        keys.append((seconds, dict(move=(0, 0, 0), rot=(0, 0, 0))))
        for t, said in moves or ():
            keys.append((t, dict(parts=said)))
        self.moves("use", seconds, keys)
        self.lasts["attack"] = seconds

    # ---- what is written, and what is shown
    def links(self, index, weight):
        """The bones of each point, from the object's own numbers to those of the view."""
        last = len(self.arms["names"])
        return np.where(index == 0, self.root, index + last - 1), weight

    def weapon(self):
        """What the prefab of the object says: graph.weapon_prefab."""
        action = "Shoot" if "fire" in self.view.clips else "Use" if "use" in self.view.clips else "Swing"
        delay = self.lasts.get("attack", .5)
        return dict(action=action, hold=self.hold, both="L" in self.on, delay=round(delay * (.4 if action == "Shoot" else .92), 3), automatic=self.kind in ("smg", "rifle"),
                    clip={"pistol": 8, "shotgun": 6}.get(self.kind, 30), reload=self.lasts.get("reload", 2), hit=self.lasts.get("hit", delay * .5), aims=self.sight is not None)

    def problems(self):
        """(errors, warnings) of the movements."""
        errors, warnings = [], []
        for c in self.view.clips.values():
            if c.loop:
                (a, r), (b, q) = (self.bones(c.pose(t)) for t in (0, 1))
                gap = max(np.linalg.norm(a - b, axis=1).max(), np.abs(r - q).max() * .1)
                if gap > .001:
                    errors.append(f"clip {c.name} loops, but its end is {gap * 1000:.0f} mm away from its start: it will jump")
        if not set(self.view.clips) & {"fire", "swing", "use"}:
            warnings.append("nothing happens when the player attacks: fire, swing or use")
        if "aim" in self.view.clips:                     # what is between the eye and the sight
            move, rot = self.aimed()
            m = self.moment(move, rot)
            seen = [q for s, (at, turn) in self.on.items() for q in self.hands[s].points(self.hands[s].laid(at, turn, self.closed[s])).values()]
            seen = np.concatenate(seen) @ m["turn"].T + m["at"]
            front = (seen[:, 0] > .01) & (seen[:, 0] < (m["at"] + m["turn"] @ self.sight)[0]) & (np.abs(seen[:, 1]) < .012)
            if front.any() and (seen[front, 2] / seen[front, 0]).max() > .02:
                warnings.append(f"aiming: a hand hides the sight, it is {seen[front, 2].max() * 1000:.0f} mm above it: lower the grip or raise the sight")
        if "L" in self.on or "R" in self.on:
            for s, (at, turn) in self.on.items():
                deep = min((self.shape(q).min(), n) for n, q in self.hands[s].points(self.hands[s].laid(at, turn, self.closed[s]), lambda n: "_1_" in n or "_2_" in n).items())
                if deep[0] < -.005:
                    warnings.append(f"{deep[1]} goes {-deep[0] * 1000:.0f} mm into the object")
        return errors, warnings

    def stance(self):
        """{bone: (place, turn)} of the body of s&box as it stands with this, from the pose s&box ships for it; None when it is not there. Runs in Blender."""
        import bpy
        for name in STANCES.get(self.hold, ()):
            file = self.game / POSES / f"human@{name}_pose_standing_01.fbx"
            if file.exists():
                break
        else:
            return None
        had = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(file))
        rig = next(o for o in bpy.data.objects if o not in had and o.type == "ARMATURE")
        bpy.context.scene.frame_set(2)
        ours, out = np.array(((0, -1, 0), (1, 0, 0), (0, 0, 1.0))), {}
        for b in rig.pose.bones:
            m = np.array(rig.matrix_world @ b.matrix)
            out[b.name] = ours @ m[:3, 3], ours @ (m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0))
        for o in set(bpy.data.objects) - had:
            bpy.data.objects.remove(o)
        return out
