"""A character that is not the human of s&box: a robot, a spider, a thing on wheels. Any skeleton, from its joints, and movements worked out from it. No Blender needed.

Feet are put on the ground first and the legs follow, whatever their number and the number of their joints: at the speed a gait was made for, a foot
that is down does not slide. What has a left and a right is said once, on the left (y above 0)."""
import math

import numpy as np

import fall
import rig
from beast import Beast, Said, keyed

WAVE = 2 * math.pi
SIDES = (("l", 1), ("r", -1))
STILL = (0.0, 0.0, 0.0)
ONE = np.eye(3)
WAYS = (("", 0), ("_back", 180), ("_left", 90), ("_right", -90), ("_front_left", 45), ("_front_right", -45), ("_back_left", 135), ("_back_right", -135))      # what a clip is called after, and where it goes, in degrees to the left
LATE = .025                     # seconds between a part and the one that carries it, in a movement of its own
DRAG = .5                       # how far behind its shoulder an elbow swings, in radians of the cycle
TOES = 1.4                      # going sideways on two legs, how much more than the hips the feet turn
STOP = math.radians(168)        # no joint folds further


def spin(z=0.0, y=0.0):
    """A turn about y, then about z, in degrees."""
    return rig.turned((0, y, z))


def about(axis, angle):
    return fall.turning(np.array(axis, float) * angle)


def toward(a, b):
    """The smallest turn that brings one direction on another."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -.99999:
        v = np.cross(a, (1, 0, 0) if abs(a[0]) < .7 else (0, 1, 0))
        return about(v / np.linalg.norm(v), math.pi)
    k = fall.skew(v)
    return np.eye(3) + k + k @ k / (1 + c)


class Chain:
    """Joints one after the other. It folds and unfolds as it is bent at rest: all its joints together, each about its own hinge."""

    def __init__(self, points, name):
        self.spans = np.diff(np.array(points, float), axis=0)
        long = np.linalg.norm(self.spans, axis=1)
        if long.min() < 1e-4:
            raise rig.RigError(f"{name}: two of its joints are at the same place")
        ways = self.spans / long[:, None]
        turn = np.cross(ways[:-1], ways[1:])
        sine = np.linalg.norm(turn, axis=1)
        self.bend = np.arctan2(sine, (ways[:-1] * ways[1:]).sum(1))
        self.hinge = turn / np.maximum(sine, 1e-9)[:, None]
        if len(self.bend) and self.bend.max() < math.radians(2):
            raise rig.RigError(f"{name}: it is straight: bend it a little at rest, that says which way it folds")
        self.about = [(k, k @ k) for k in map(fall.skew, self.hinge)]
        self.most = STOP / self.bend.max() if len(self.bend) else 1.0
        self.name, self.long = name, long.sum()
        rest = self.spans.sum(0)
        self.wide = math.hypot(rest[0], rest[1]) > .35 * np.linalg.norm(rest)      # a leg held out to the side swings about the vertical

    def joints(self, s):
        """The turn of each joint after the first, folded s times as much as at rest."""
        angles = [(s - 1) * float(b) for b in self.bend]
        return [ONE + math.sin(a) * k + (1 - math.cos(a)) * kk for a, (k, kk) in zip(angles, self.about)]

    def end(self, s):
        at, turn = self.spans[0].copy(), np.eye(3)
        for j, span in zip(self.joints(s), self.spans[1:]):
            turn = turn @ j
            at += turn @ span
        return at

    def fold(self, far):
        """How much to fold for its end to be that far from its start, and by how many metres it cannot."""
        lo, hi = 0.0, self.most
        a, b = np.linalg.norm(self.end(lo)), np.linalg.norm(self.end(hi))
        if not len(self.bend) or far >= a:
            return lo if len(self.bend) else 1.0, max(0.0, far - a)
        if far <= b:
            return hi, b - far
        for _ in range(30):
            mid = (lo + hi) / 2
            if np.linalg.norm(self.end(mid)) > far:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2, 0.0

    def aim(self, to):
        """(turn of the first bone, turns of the next ones, metres missing) for its end to be at `to`, from its start."""
        far = np.linalg.norm(to)
        s, missing = self.fold(far)
        end = self.end(s)
        first = np.eye(3)
        if self.wide and math.hypot(to[0], to[1]) > 1e-6:
            first = spin(math.degrees(math.atan2(to[1], to[0]) - math.atan2(end[1], end[0])))
        return toward(first @ end, to) @ first, self.joints(s), missing


class Limb:
    def __init__(self, name, side, bones, parent, points, held, toe=0.0, heel=0.0, swing=1.0):
        """held: its last bone is a foot or a hand, turned on its own."""
        self.name, self.side, self.bones, self.parent = name, side, bones, parent
        self.points, self.held, self.toe, self.heel, self.swing = [np.array(p, float) for p in points], held, toe, heel, swing
        self.chain = Chain(self.points[:-1] if held else self.points, name)
        self.top, self.last, self.sole = self.points[0], self.points[-2] if held else self.points[-1], self.points[-1]
        self.key = f"{name}_{side}" if side else name
        self.hand = (side == "r") * -2 + 1               # 1 on the left, -1 on the right


class Creature:
    """What `f.creature` gives. The first bone is "body": it carries all the rest. Bones called chest, neck and head are known by the ready-made movements."""

    def __init__(self, kit, body, tip=None, machine=True):
        self.kit, self.rig, self.machine = kit, kit.rig, machine
        self.legs, self.arms, self.tails, self.wheels, self.pistons = [], [], [], [], []
        self.said, self.goes, self.acts, self.short = {}, {}, [], 0.0
        self.middle = np.array(body, float)
        self.rig.bone("body", body, tip=tip or (body[0], body[1], body[2] + .1), apart=machine, girth=0 if machine else .2 * body[2])
        self.loose = {"body"}                            # bones that no limb moves

    # ---- its skeleton
    def named(self, bone, side):
        """The bone of that side, when there is one on each."""
        return f"{bone}_{side}" if side and f"{bone}_{side}" in self.rig.names else bone

    def paired(self, *bones):
        return any(f"{b}_l" in self.rig.names for b in bones)

    def both(self, y, parent, pair):
        """[(side, 1 or -1)] of what is said once."""
        if pair is None:
            pair = abs(y) > 1e-6 or self.paired(parent)
        if pair and y < 0:
            raise rig.RigError("what has two sides is said on the left: y above 0 (or pair=False for one alone)")
        return SIDES if pair else (("", 1),)

    def bone(self, name, at, parent="body", tip=None, pair=None):
        """One more bone, turning about `at`: chest, neck, head, jaw, claw... Off the middle, or on a bone that has two sides, it is made on both,
        `name_l` and `name_r`."""
        for side, k in self.both(at[1], parent, pair):
            own = f"{name}_{side}" if side else name
            self.rig.bone(own, np.array(at, float) * (1, k, 1), self.named(parent, side), None if tip is None else np.array(tip, float) * (1, k, 1), self.machine)
            self.loose.add(own)

    def limb(self, into, name, points, parent, pair, held, **more):
        for side, k in self.both(points[0][1], parent, pair):
            up, bones, p = self.named(parent, side), [], [np.array(q, float) * (1, k, 1) for q in points]
            if up not in self.loose:
                raise rig.RigError(f"{name} grows on {parent}: a leg or an arm grows on the body or on a bone made with `bone`")
            for i in range(len(p) - 1):
                own = f"{name}_{i + 1}" + (f"_{side}" if side else "")
                self.rig.bone(own, p[i], bones[-1] if bones else up, p[i + 1], self.machine)
                bones.append(own)
            into.append(Limb(name, side, bones, up, p, held, **more))
        return [f"{name}_{i + 1}" for i in range(len(points) - 1)]

    def leg(self, name, points, parent="body", foot=None, toe=0.0, heel=0.0, pair=None):
        """A leg on each side, from its joints: hip, knee, as many others as it has, ankle, and the middle of the sole on the ground. Its bones are name_1
        (the thigh), name_2... : give those names to `part`, it finds the side. foot: whether the last bone is a foot that stays flat (yes from four points
        on), or the leg ends in a point. toe, heel: how far the foot goes ahead of the sole and behind it: it rolls on them."""
        if len(points) < 2:
            raise rig.RigError(f"{name}: a leg needs its hip and its sole at least")
        return self.limb(self.legs, name, points, parent, pair, len(points) > 3 if foot is None else foot, toe=toe, heel=heel)

    def arm(self, name, points, parent="chest", hand=None, swing=1.0, pair=None):
        """An arm on each side, from its joints: shoulder, elbow, wrist, end of the hand. Bones name_1, name_2, name_3. hand: whether the last bone is a
        hand that turns on its own (yes from four points on). swing: how much it swings when walking, 0 for a heavy gun."""
        return self.limb(self.arms, name, points, parent, pair, len(points) > 3 if hand is None else hand, swing=swing)

    def tail(self, name, points, parent="body", sway=14.0, pair=None):
        """What waves by itself, each bone after the one before: a tail, an antenna, a tentacle, a cable. sway: degrees."""
        for side, k in self.both(max((p[1] for p in points), key=abs), parent, pair):
            up, bones, p = self.named(parent, side), [], [np.array(q, float) * (1, k, 1) for q in points]
            for i in range(len(p) - 1):
                own = f"{name}_{i + 1}" + (f"_{side}" if side else "")
                self.rig.bone(own, p[i], bones[-1] if bones else up, p[i + 1], self.machine)
                bones.append(own)
            way = p[-1] - p[0]
            self.tails.append((bones, sway, abs(way[2]) > .7 * np.linalg.norm(way)))
        return [f"{name}_{i + 1}" for i in range(len(points) - 1)]

    def wheel(self, name, at, r, parent="body", pair=None):
        """A wheel on each side, turning about y at `at`, its middle; r: its radius."""
        for side, k in self.both(at[1], parent, pair):
            own = f"{name}_{side}" if side else name
            self.rig.bone(own, np.array(at, float) * (1, k, 1), self.named(parent, side), None, self.machine)
            self.wheels.append((own, r))

    def piston(self, name, foot, head):
        """A cylinder between two bones that always points at its other end. foot, head: (bone, place). Bones: name_a at its foot, name_b at its head;
        draw the tube on the first and the rod on the second, long enough to stay in the tube."""
        for side, k in self.both(foot[1][1], foot[0], None):
            ends = []
            for n, (bone, at) in zip("ab", (foot, head)):
                other = np.array((head if n == "a" else foot)[1], float) * (1, k, 1)
                ends.append(f"{name}_{n}" + (f"_{side}" if side else ""))
                self.rig.bone(ends[-1], np.array(at, float) * (1, k, 1), self.named(bone, side), other, self.machine)
            self.pistons.append(tuple(ends))
            self.rig.pistons.append(tuple(ends))
            self.rig.kin.update((self.rig.index(e), self.rig.index(self.named(b, side))) for e in ends for b in (foot[0], head[0]))

    # ---- its shape
    def sides(self, solids, bone, both=False):
        """[(solids, bone)]: as they are, or the left and its mirror."""
        many = [bone] if isinstance(bone, str) else list(bone)
        own = lambda s: self.named(bone, s) if isinstance(bone, str) else tuple(self.named(b, s) for b in many)
        if not both and not self.paired(*many):
            return [(solids, bone)]
        solids = solids if isinstance(solids, (list, tuple)) else [solids]
        other = [s.copy().mirrored("y") for s in solids]
        return [(solids, own("l")), (other, own("r"))]

    def part(self, solids, look, colour=None, bone="body", both=False, **more):
        """As f.part, on a bone of this creature. On a bone that has two sides (leg_1, or leg_1 with leg_2), the solid is the left one and its mirror is made;
        both=True: also on a bone that is alone (an ear, a shoulder on the chest)."""
        for s, b in self.sides(solids, bone, both):
            self.kit.part(s, look, colour, bone=b, **more)

    def hull(self, *solids, bone="body"):
        """What shots hit, on a bone: as f.hull, on both sides."""
        for s, b in self.sides(list(solids), bone):
            self.kit.hull(*s, bone=b)

    def long(self, bone):
        """Metres from the start of a bone to its tip."""
        a, b = self.rig.segment(self.rig.index(self.named(bone, "l")))
        return float(np.linalg.norm(b - a))

    def hang(self, solid, bone, at=0.0):
        """Lays a solid on a bone: drawn as a limb that hangs straight down from (0, 0, 0), x ahead, y outwards, its lower end at z = -long(bone).
        at: how far down the bone it starts, from 0 to 1."""
        a, b = self.rig.segment(self.rig.index(self.named(bone, "l")))
        z = (a - b) / np.linalg.norm(a - b)
        x = np.array([1.0, 0, 0]) if abs(z[0]) < .9 else np.array([0, 0, 1.0]) * -np.sign(z[0])
        x = x - z * (x @ z)
        x /= np.linalg.norm(x)
        a = a + (b - a) * at
        return solid.rot(*fall.degrees(np.stack([x, np.cross(z, x), z], 1))).move(*a)

    # ---- a pose
    def stand(self, body, feet=None, arms=None):
        """The whole pose. body: {bone: degrees, or (degrees, metres)}; feet: {leg: (ahead, left, up, degrees of the foot, heel up above 0, degrees to the left)};
        arms: {arm: ("to", place, way of the hand or None)} with a place that moves along with what carries the arm, or ("swing", degrees, how much it folds),
        or ("swing", degrees, (how much it folds, degrees of the hand))}."""
        feet, arms = feet or {}, arms or {}
        said = {b: v if isinstance(v, tuple) and np.ndim(v[0]) else (v, STILL) for b, v in body.items()}
        places, turns = self.rig.world(Said(said))
        for leg in self.legs:
            ahead, left, up, tilt, yaw = feet.get(leg.key, (0, 0, 0, 0, 0))
            k = self.rig.index(leg.parent)
            want = leg.sole + (ahead, left, up)
            if leg.held:                                 # rolls on its toe when the heel is up, on its heel when the toe is
                on = np.array([leg.toe if tilt > 0 else -leg.heel, 0, 0])
                flat = spin(yaw, tilt)
                want = want + spin(yaw) @ on + flat @ (leg.last - leg.sole - on)
            first, joints, missing = leg.chain.aim(turns[k].T @ (want - places[k]) - (leg.top - self.rig.at[k]))
            self.short = max(self.short, missing)
            whole = turns[k] @ first
            for bone, turn in zip(leg.bones, [first, *joints]):
                said[bone] = (turn, STILL)
            for j in joints:
                whole = whole @ j
            if leg.held:
                said[leg.bones[-1]] = (whole.T @ flat, STILL)
        for arm in self.arms:
            how, what, more = arms.get(arm.key, ("swing", STILL, 1.0))
            wrist = 0.0
            if how == "swing":
                more, wrist = more if isinstance(more, tuple) else (more, 0.0)
                first, joints = rig.turned(what), arm.chain.joints(min(more, arm.chain.most))
            else:
                first, joints, missing = arm.chain.aim(np.array(what, float) - arm.top)
                if missing > .02 * arm.chain.long:
                    raise rig.RigError(f"{arm.key} cannot reach {tuple(round(float(v), 2) for v in what)}: {np.linalg.norm(what - arm.top):.2f} m from its start, "
                                       f"it does {np.linalg.norm(arm.chain.end(arm.chain.most)):.2f} to {np.linalg.norm(arm.chain.end(0)):.2f}")
            for bone, turn in zip(arm.bones, [first, *joints]):
                said[bone] = (turn, STILL)
            if wrist and arm.held:
                said[arm.bones[-1]] = (rig.turned((0, wrist, 0)), STILL)
            if how == "to" and arm.held and more is not None:
                whole = first
                for j in joints:
                    whole = whole @ j
                said[arm.bones[-1]] = (whole.T @ toward(arm.sole - arm.last, np.array(more, float)), STILL)
        return self.pushed(said)

    def pushed(self, said):
        """The same pose, each piston pointing at its other end."""
        if self.pistons:
            places, turns = self.rig.world(Said(said))
            for ends in self.pistons:
                two = [self.rig.index(b) for b in ends]
                for i, j in (two, two[::-1]):
                    p = self.rig.up[i]
                    said[self.rig.names[i]] = (toward(self.rig.at[j] - self.rig.at[i], turns[p].T @ (places[j] - places[i])), STILL)
        return said

    def add(self, name, seconds, pose, loop=False):
        self.rig.clip(name, seconds, pose, loop)
        self.said[name] = loop
        if name != "air" and not name.startswith("death"):
            self.rig.paces[name] = (0.0, 0.0)            # in place, until `loop` says that it goes

    def waves(self, t, much=1.0, droop=0.0):
        """What tails do by themselves, t from 0 to 1 of a loop."""
        out = {}
        for bones, sway, upright in self.tails:
            for i, b in enumerate(bones):
                a = much * sway * math.sin(WAVE * t - .9 * i) * (.5 + .5 * i / max(1, len(bones) - 1))
                out[b] = (0, a, 0) if upright else (0, droop / len(bones), a)
        return out

    def has(self, **said):
        """What a pose says of the chest, the neck and the head, for those that exist; without a neck its share goes to the head."""
        if "neck" not in self.rig.names and "neck" in said:
            neck = said.pop("neck")
            said["head"] = tuple(a + b for a, b in zip(said.get("head", STILL), neck))
        return {b: v for b, v in said.items() if b in self.rig.names}

    # ---- its movements
    @property
    def tall(self):
        """Metres from the hips to the ground."""
        return float(np.mean([leg.top[2] - leg.sole[2] for leg in self.legs])) if self.legs else float(self.middle[2])

    def idle(self, seconds=4.0, name="idle"):
        """Stands: breathes and looks about; a machine holds still, and its head goes from one place to the next."""
        tall = self.tall

        def pose(t):
            w = WAVE * t
            if self.machine:
                look = keyed(t, (0, 0), (.16, 0), (.22, 1), (.46, 1), (.54, -.8), (.80, -.8), (.87, 0), (1, 0))
                nod = keyed(t, (0, 0), (.30, 0), (.34, 1), (.60, 1), (.64, 0), (1, 0))
                hum = math.sin(2 * w)
                body = {"body": (STILL, (0, 0, -.002 * tall * (1 + hum))), **self.has(chest=(0, .3 * hum, 3 * look), neck=(0, 3 * nod, 9 * look), head=(0, 4 * nod, 16 * look))}
                arms = {a.key: ("swing", (0, .6 * a.swing * hum, 0), 1 + .015 * a.swing * hum) for a in self.arms}
            else:
                breath, look = math.sin(2 * w), math.sin(w)
                body = {"body": ((0, .5 * breath, 0), (0, 0, -.006 * tall * (1 - breath))), **self.has(chest=(0, -1.2 * breath, 2 * look), neck=(0, breath, 5 * look), head=(2 * look, 3 * math.sin(w + 1), 9 * math.sin(w + .3)))}
                arms = {a.key: ("swing", (0, 2.5 * a.swing * math.sin(2 * w - .6), 0), 1 + .05 * a.swing * breath) for a in self.arms}
            return self.stand({**body, **self.waves(t)}, {}, arms)
        self.add(name, seconds, pose, True)
        self.goes[name] = (0.0, 0.0)

    def rhythm(self, quick):
        """({leg: when it lands, as a part of the cycle}, how long it stays down)."""
        pairs = {}
        for leg in self.legs:
            pairs.setdefault(leg.name, []).append(leg)
        rows = sorted(pairs.values(), key=lambda p: p[0].sole[0])              # the rear one first
        if any(len(p) == 1 for p in rows):                                     # one alone somewhere: one after the other, round
            around = sorted(self.legs, key=lambda g: math.atan2(g.sole[1] - self.middle[1], g.sole[0] - self.middle[0]))
            n = len(around)
            return {g.key: i / n for i, g in enumerate(around)}, .40 if n == 1 else (.5 if quick else 1 - .8 / n)
        n = len(rows)
        if n == 2 and not quick:                                               # four legs at a walk: one at a time
            return {g.key: (.25 * i + (g.side == "r") * .5) % 1 for i, p in enumerate(rows) for g in p}, .64
        down = {1: (.62, .36), 2: (.64, .46)}.get(n, (.58, .52))[quick]
        late = 0 if self.machine or n < 3 else .05                             # neighbours alternate; alive, they ripple a little
        return {g.key: (.5 * ((i + (g.side == "r")) % 2) + late * i) % 1 for i, p in enumerate(rows) for g in p}, down

    def gait(self, name, speed, way=0, reach=None, quick=False, lift=None, dip=None, lean=None, swing=None):
        """A way of going. speed: metres per second; way: degrees to the left of straight ahead; reach: metres that a foot covers on the ground; lift: how high
        it goes; dip: how much lower the body is than at rest (worked out if not said); lean: degrees; swing: of the arms."""
        n, tall = len(self.legs), self.tall
        two = n == 2
        lands, down = self.rhythm(quick) if n else ({}, .5)
        if abs(way) > 90:                                # backwards: the opposite way, the other way round in time; each foot still lands when it does going ahead
            before = self.gait_pose(speed, way - math.copysign(180, way), reach, quick, lift, dip, 0 if lean is None else lean, swing, {k: -v % 1 for k, v in lands.items()}, down, -1)
            return self.loop(name, before[1], lambda t: before[0]((down - t) % 1), speed, way)
        pose, seconds = self.gait_pose(speed, way, reach, quick, lift, dip, lean, swing, lands, down)
        return self.loop(name, seconds, pose, speed, way)

    def loop(self, name, seconds, pose, speed, way):
        self.add(name, seconds, pose, True)
        a = math.radians(way)
        self.goes[name] = self.rig.paces[name] = (speed * math.cos(a), speed * math.sin(a))

    def gait_pose(self, speed, way, reach, quick, lift, dip, lean, swing, lands, down, after=1):
        """(the pose at a time from 0 to 1, seconds of a cycle). after: -1 when it will be played the other way round in time."""
        n, tall = len(self.legs), self.tall
        two, side = n == 2, abs(math.sin(math.radians(way))) > 1e-6
        soft = .6 if self.machine else 1.0
        heavy = (1.0 if self.machine else .35) * two          # how hard it comes down on each foot, and how much of it goes over that foot
        if n:
            # as long a step whatever the way: s&box mixes the clips of two ways, and feet only stay put when both go at the same pace
            share = (.85 if quick else .66) if two else (.60 if quick else .45)
            reach = reach or share * tall
            seconds = reach / (down * speed)
        elif self.wheels:
            seconds = WAVE * max(r for _, r in self.wheels) / speed
        else:
            seconds = 1.6
        onward = max(0, math.cos(math.radians(way))) ** 4 if two and quick else 0      # straight ahead one leans and throws the knees and the arms; to the side they would knock
        lift = lift if lift is not None else tall * ((.16 + .05 * onward if quick else .09) if two else .16)
        lean = lean if lean is not None else (11 + 5 * heavy * onward if quick else 2) * (1 if two or not n else .5) * (3 if not n and not self.wheels else 1)
        swing = swing if swing is not None else (34 + 4 * onward if quick else 20) * (soft ** .5 + (1 - soft ** .5) * onward)
        ahead, left = math.cos(math.radians(way)), math.sin(math.radians(way))
        # two legs that go sideways would knock each other: the hips turn that way, the feet a little more, and each keeps to its own track beside the other's
        turn = (58 if quick else 40) * left if two else 0        # a run to the side is a run turned that way: with the hips ahead it would be the splits
        middle = np.mean([g.sole for g in self.legs], 0) if n else self.middle
        hips = turn if "chest" in self.rig.names else 0
        wide = np.mean([abs(g.sole[1]) for g in self.legs]) if n else 0
        bob = tall * ((.030 if quick else .016) if two else .012) * ((1 if two else soft) if n else 0)
        rows = max(1, len({g.name for g in self.legs}))
        sway = wide * (.10 if quick else .30) if two else 0
        yaw = turn * TOES
        aside, long = np.array([-left, ahead, 0]), np.mean([g.toe + g.heel for g in self.legs]) if n else 0      # aside: to the left of where it goes
        room = 0.0
        if two and side:
            across = math.radians(way - yaw)
            half = min(wide, .3 * long)
            room = max(0.0, long * abs(math.sin(across)) + 2 * half * abs(math.cos(across)) + .1 * half - 2 * wide * math.cos(math.radians(way - turn))) / 2 + (.05 * tall * abs(left) if quick else 0)

        def foot(leg, t):
            """(ahead, left, up, tilt, yaw) of a foot at t of its own cycle."""
            if t < down:
                h, up = reach * (.5 - t / down), 0
            else:                                        # leaves and lands at the speed of the ground
                k, slope = (t - down) / (1 - down), -reach * (1 - down) / down
                h = (2 * k ** 3 - 3 * k ** 2 + 1) * -reach / 2 + (k ** 3 - 2 * k ** 2 + k) * slope + (3 * k ** 2 - 2 * k ** 3) * reach / 2 + (k ** 3 - k ** 2) * slope
                up = lift * math.sin(math.pi * k) ** 1.5
            tilt = 0
            if leg.held:
                air = 1 - down
                if two:
                    off, high, on = (34 + 2 * onward, 52 + 20 * onward, 0) if quick else (22, 34, -14)
                    tilt = keyed(t, (0, on), (down * .16, 0), (down * .58, 0), (down, off), (down + .28 * air, high), (down + .82 * air, on), (1, on))
                else:
                    tilt = keyed(t, (0, 0), (down, 0), (down + .35 * air, 45), (1, 0))
                tilt *= soft * math.cos(math.radians(way - yaw))
                if t < down and not (leg.toe if tilt > 0 else leg.heel):
                    tilt = 0                             # nothing to roll on: it stays flat
            stand = spin(turn) @ (leg.sole - middle) - (leg.sole - middle) + aside * room * leg.hand
            return h * ahead + stand[0], h * left + stand[1], up, tilt, yaw

        def pose(t, low):
            w = WAVE * t
            mid = WAVE * down / 2                        # the left foot is under the body then
            up = bob * math.cos(2 * (w - mid)) * (-1 if quick else 1) if two or not n else bob * math.cos(2 * rows * w)
            over = sway * math.cos(w - mid)
            twist = (10 if quick else 5) * (1 if two else soft) * math.cos(w) * (two and ahead)
            # a foot lands every half cycle: the legs give way under the weight, then the chest, a little after
            hit, late = (heavy * keyed((2 * t - d) % 1, (0, 0), (.24, 1), (.52, .3), (.80, 0), (1, 0)) for d in (0, .13))
            tip = heavy * (4.5 if quick else 3) * math.cos(w - mid)
            pitch, roll = lean * ahead, -lean * (1.3 if quick else 1) * left
            if not n and not self.wheels:                # it floats
                up = .02 * tall * math.sin(w)
            body = {"body": ((roll - tip, pitch + 2 * hit, hips - twist), (0, over, up - low - (.022 if quick else .012) * tall * hit))}
            back = np.array(rig.turned((1.7 * tip, pitch * (.3 if quick else 0) + (8 if quick else 4) * late, 1.6 * twist - hips)))
            body.update(self.has(chest=back, neck=(0, -pitch * .5, -.3 * twist), head=(-.7 * tip, -pitch * .4 - (6 if quick else 3) * late + .8 * soft * math.sin(2 * w), -.3 * twist)) if "neck" in self.rig.names
                        else self.has(chest=back, head=(-.7 * tip, -pitch * .8 - (6 if quick else 3) * late, -.6 * twist)))
            for bone, r in self.wheels:
                rounds = max(1, round(max(q for _, q in self.wheels) / r)) if not n else 0
                body[bone] = (0, 360 * rounds * t * (1 if ahead >= -.5 else -1), 0)
            arms = {}
            for a in self.arms:
                bend = 1.0 if not len(a.chain.bend) else (max(1.0, math.radians(80) / a.chain.bend.max()) if quick and two else 1.12)
                s = a.swing * swing * math.cos(w) * a.hand * (1 if two else .25)
                along = ahead if abs(ahead) > 1e-6 else .4      # straight to the side the cosine is not quite 0, and the arms still swing a little
                # the elbow comes after the shoulder, and the hand after the elbow: an arm that turns in one piece is a plank
                drag = after * DRAG * soft
                hand = -.35 * soft * a.swing * swing * math.sin(w - drag) * a.hand * (1 if two else .25) * along * after
                arms[a.key] = ("swing", (a.hand * a.swing * ((12 + 15 * heavy * quick) * abs(left) + 12 * quick) * two, s * along - (10 if quick and two else 0) * a.swing, 0), (1 + a.swing * (bend - 1) - .12 * a.swing * math.cos(w - drag) * a.hand * bend, hand))
            return self.stand({**body, **self.waves(t, 1.0, 12 if quick else 0)}, {g.key: foot(g, (t - lands[g.key]) % 1) for g in self.legs}, arms)

        def missing(low):
            self.short = 0.0
            for i in range(24):
                pose(i / 24, low)
            return self.short
        if dip is None:                                  # no lower than its legs ask for
            tries = [tall * k / 100 for k in range(0, 31, 2)]
            made = []
            for low in tries:
                made.append(missing(low))
                if made[-1] < .001 * tall:
                    break
            dip = tries[int(np.argmin(made))]
        if missing(dip) > .01 * tall:
            raise rig.RigError(f"a leg is {self.short * 100:.0f} cm too short at {speed:.1f} m/s: give a smaller reach than {reach:.2f}, or legs more bent at rest")
        self.short = 0.0
        return (lambda t: pose(t % 1, dip)), seconds

    def ways(self, name, speed, ways, more):
        for after, way in WAYS[:max(1, ways)]:
            self.gait(name + after, speed, way, **more)

    def walk(self, speed=None, ways=8, **more):
        """Walks. speed: metres per second, else what its legs suggest; ways=8: also backwards, to the sides and between them, as a player needs; ways=1: straight ahead,
        for what turns towards where it goes. more: reach, lift, dip, lean, swing (see gait)."""
        self.ways("walk", speed or .40 * math.sqrt(9.81 * self.tall), ways, dict(more, quick=False))

    def run(self, speed=None, ways=8, **more):
        """Runs: as `walk`, quicker."""
        self.ways("run", speed or (1.15 if len(self.legs) == 2 else .9) * math.sqrt(9.81 * self.tall), ways, dict(more, quick=True))

    def jump(self, name="air"):
        """Off the ground: its legs push and trail, fold at the top, then reach for the ground and wait for it there."""
        tall = self.tall

        def pose(t):
            two = len(self.legs) == 2
            fold = keyed(t, (0, .12), (.42, 1), (.85, .30), (1, .30))
            back = keyed(t, (0, 1), (.40, .1), (.85, -.5), (1, -.5))          # 1: behind it, as when it left the ground
            reach = keyed(t, (0, -.6), (.30, -.1), (.85, 1), (1, 1))           # the arms go up as it falls
            feet = {g.key: (tall * (.06 * g.hand * two * fold - .09 * back), 0, tall * .17 * fold, (18 * fold + 22 * max(0, back)) if g.held else 0, 0) for g in self.legs}
            arms = {a.key: ("swing", ((20 + 16 * max(0, reach)) * a.swing * a.hand, -20 * a.swing * reach, 0), 1.3 if a.swing else 1) for a in self.arms}
            return self.stand({"body": (0, 7 * back + 3, 0), **self.has(chest=(0, 3 + 8 * fold, 0), head=(0, 9 * reach, 0)), **self.waves(t, 1.6)}, feet, arms)
        self.add(name, .75, pose)

    def land(self, name="land", seconds=.55):
        """What it does when it comes down and stays there: its weight goes into its legs, its arms come down after, and it stands up again."""
        tall = self.tall

        def pose(t):
            down = keyed(t, (0, .25), (.20, 1), (.32, .92), (.80, -.05), (1, 0))
            late = keyed(t, (0, -.3), (.14, -.3), (.36, 1), (.86, -.08), (1, 0))
            arms = {a.key: ("swing", (10 * max(0, down) * a.swing * a.hand, -22 * a.swing * late, 0), 1 + .25 * a.swing * max(0, late)) for a in self.arms}
            return self.stand({"body": ((0, 9 * down, 0), (-.03 * tall * down, 0, -.15 * tall * down)), **self.has(chest=(0, 11 * late, 0), head=(0, -10 * down + 6 * late, 0))}, {}, arms)
        self.add(name, seconds, pose)

    def act(self, name, seconds, keys, whole=None, hit=None, late=1.0):
        """A movement of its own, played once by `b_name`. keys: [(second, {what: value})], and what a key does not say is at rest there:
        a bone: degrees about (x, y, z), or (degrees, metres); an arm, arm_r: the place of its wrist, in metres, on the model at rest: it moves along with
        what carries the arm; arm_r_point: the way its hand looks, (1, 0, 0) is ahead; a leg, leg_l: (ahead, left, up), or with the degrees of the foot.
        Without a side (arm, leg), both do it, as in a mirror. whole: the legs stop for it (yes when it moves the body or a leg); else it plays over the walk.
        It goes through its keys without stopping, except where two in a row say the same. hit: the second, or seconds, of the key where a blow lands: it gets there
        at full speed. late: how much the chest, the head and the hands come after what carries them; 0: all at once."""
        limbs = {g.key: g for g in (*self.legs, *self.arms)}
        pairs = {g.name for g in limbs.values() if g.side}

        def spread(key):
            """{what: numbers}, a side at a time."""
            out = {}
            for what, v in key.items():
                stem = what.removesuffix("_point")
                if stem in pairs or self.paired(stem) and stem not in self.rig.names:
                    v = np.array(v, float)
                    flip = (1, -1, 1) if stem in pairs else (-1, 1, -1)
                    for side, k in SIDES:
                        out[what.replace(stem, f"{stem}_{side}", 1)] = v if k > 0 else np.array([*(v[:3] * flip), *v[3:]]) if v.ndim == 1 else v * (flip, (1, -1, 1))
                else:
                    out[what] = np.array(v, float)
            for what, v in list(out.items()):
                stem = what.removesuffix("_point")
                g = limbs.get(stem)
                if g is None and what not in self.loose and what not in self.rig.names:
                    raise rig.RigError(f"{name}: no {what}: {', '.join(sorted([*limbs, *self.loose]))}")
                if g in self.legs:
                    out[what] = np.r_[v, 0.0] if len(v) == 3 else v
                elif g is None and v.ndim == 1:
                    out[what] = np.array([v, STILL])
            return out
        keys = [(t, spread(k)) for t, k in keys]
        if [t for t, _ in keys] != sorted(t for t, _ in keys) or keys[-1][0] > seconds + 1e-9 or keys[0][0] > 0:
            raise rig.RigError(f"{name}: its keys start at 0, go in order and end by {seconds} s")
        known = {what for _, k in keys for what in k}

        def rest(what):
            g = limbs.get(what.removesuffix("_point"))
            if g is None:
                return np.zeros((2, 3))
            if g in self.legs:
                return np.zeros(4)
            return (g.sole - g.last if g.held else np.array([1.0, 0, 0])) if what.endswith("_point") else g.last if g.held else g.sole
        keys = [(t, {w: k.get(w, rest(w)) for w in known}) for t, k in keys]

        hits = rig.struck(name, hit, keys)
        still = (0.0, seconds, *hits)
        shapes = {w: np.shape(keys[0][1][w]) for w in known}
        tracks = {w: [(t, np.ravel(k[w])) for t, k in keys] for w in known}

        def far(what):
            """How many parts of its own are between it and the body: each comes a little after the one before."""
            if what.endswith("_point"):
                return 2
            n, i = 0, self.rig.names.index(what) if what in self.loose else 0
            while i > 0:
                n, i = n + (self.rig.names[i] in self.loose), self.rig.up[i]
            return max(0, n - 1)
        slow = {w: LATE * late * (.5 if self.machine else 1) * far(w) for w in known}

        def pose(t):
            s = t * seconds
            now = {w: rig.glide(track, rig.behind(s, slow[w], still), hits).reshape(shapes[w]) for w, track in tracks.items()}
            body, feet, arms = {}, {}, {}
            for w, v in now.items():
                g = limbs.get(w)
                if g is None:
                    if not w.endswith("_point"):
                        body[w] = (tuple(v[0]), tuple(v[1]))
                elif g in self.legs:
                    feet[w] = (*v[:3], v[3], 0)
                else:
                    arms[w] = ("to", v, now.get(f"{w}_point"))
            return self.stand(body, feet, arms)
        for t, _ in keys:                                # says at once what cannot be reached
            pose(t / seconds)
        self.short = 0.0
        self.add(name, seconds, pose)
        self.rig.clips[name].hits = hits
        moved = {w for w in known if not w.endswith("_point")}
        if whole is None:
            whole = "body" in moved or any(limbs.get(w) in self.legs for w in moved)
        self.acts.append((f"b_{name}", name, None if whole else self.mask({b for w in moved for b in (limbs[w].bones if w in limbs else [w])})))

    def mask(self, bones):
        """These bones, all that they carry but the legs, and the pistons that hold on them."""
        own, legs = set(), {b for g in self.legs for b in g.bones}
        for i, n in enumerate(self.rig.names):
            up = self.rig.names[self.rig.up[i]] if i else None
            if n in bones or up in own and n not in legs:
                own.add(n)
        return tuple(n for n in self.rig.names if n in own | {b for p in self.pistons if set(p) & own for b in p})

    def attack(self, name="attack", seconds=.9):
        """A blow: its right arm draws back and strikes ahead; without arms, it throws its body forward."""
        arm = next((a for a in self.arms if a.side in ("r", "") and a.swing), None)
        if arm:
            out = np.linalg.norm(arm.chain.end(0))
            keys = [(0, {}), (1, {})]
            for t, yaw, at, way in ((.34, 26, (-.10, .14, -.40), (.8, 0, .3)), (.48, -34, (.93, -.12, .02), (1, 0, 0)), (.60, -30, (.88, -.12, -.04), (1, 0, 0))):
                yaw *= arm.hand                          # the shoulder that strikes goes back, then ahead; the fist goes straight
                k = {arm.key: arm.top + spin(-.7 * yaw * ("chest" in self.rig.names)) @ (np.array(at) * (1, arm.hand, 1)) * out, **self.has(chest=(0, 4, yaw), head=(0, 0, -.8 * yaw))}
                if arm.held:
                    k[f"{arm.key}_point"] = spin(-.7 * yaw) @ way
                keys.insert(-1, (t, k))
        else:
            d = self.tall
            keys = [(0, {}), (.36, {"body": ((0, -8, 0), (-.14 * d, 0, -.10 * d)), **self.has(head=(0, 14, 0))}), (.50, {"body": ((0, 9, 0), (.24 * d, 0, -.02 * d)), **self.has(head=(0, -16, 0))}),
                    (.64, {"body": ((0, 6, 0), (.20 * d, 0, -.03 * d)), **self.has(head=(0, -10, 0))}), (1, {})]
        self.act(name, seconds, [(t * seconds, k) for t, k in keys], hit=(.48 if arm else .50) * seconds)

    def hurt(self, name="hurt", seconds=.5):
        """Flinches when it is hit: its chest and its head are thrown back at once, and come back slowly. Over the walk when it has a chest or a head."""
        d, top = self.tall, self.has(chest=(0, -13, 7), neck=(0, -5, 0), head=(0, -9, -6))
        after = self.has(chest=(0, 4, -2), neck=(0, 3, 0), head=(0, 7, 2))
        if "chest" not in top:                          # the head says it alone
            top, after = ({b: tuple(2 * v for v in turn) for b, turn in said.items()} for said in (top, after))
        if not top:
            top, after = {"body": ((0, -7, 0), (-.05 * d, 0, -.03 * d))}, {"body": ((0, 2, 0), (.01 * d, 0, -.02 * d))}
        self.act(name, seconds, [(0, {}), (.14 * seconds, top), (.55 * seconds, after), (seconds, {})], hit=.14 * seconds)

    # ---- its end
    def solid(self):
        """How its bones fall: what each weighs, and where each joint stops, for fall.py."""
        names = [n for n in self.rig.names if n != "root" and not any(n in p for p in self.pistons)]
        low, high = np.radians(np.full((len(names), 3), -14.0)), np.radians(np.full((len(names), 3), 14.0))
        full, limp, bulk = np.full(len(names), 700.0), np.full(len(names), 60.0), np.full(len(names), .06)
        grip = np.full(len(names), .62)
        where = {n: i for i, n in enumerate(names)}
        bulk[where["body"]] = .30
        for n, b in (("chest", .30), ("head", .07), ("neck", .03)):
            if n in where:
                bulk[where[n]] = b
        for n in ("neck", "head"):
            if n in where:
                i = where[n]
                low[i], high[i], full[i], limp[i] = np.radians((-20, -28, -26)), np.radians((20, 30, 26)), 160, 7
        for g, kind in [(g, "leg") for g in self.legs] + [(a, "arm") for a in self.arms]:
            for j, n in enumerate(g.bones):
                i = where[n]
                bulk[i] = (.045, .022, .014)[min(j, 2)] * (1 if kind == "leg" else .7)
                full[i], limp[i] = (900, 6 / (1 + j)) if kind == "leg" else (90, 4 / (1 + j))
                if j == 0:
                    wide = 48 if g.chain.wide or kind == "arm" else 22
                    low[i], high[i] = np.radians((-wide, -62, -wide * .6)), np.radians((wide, 48, wide * .6))
                elif g.held and j == len(g.bones) - 1:
                    low[i], high[i] = np.radians((-8, -35, -8)), np.radians((8, 35, 8))
                    grip[i] = .95 if kind == "leg" else .62
                else:                                    # a hinge: from straight to folded, about its own axis
                    h, b = g.chain.hinge[j - 1], g.chain.bend[j - 1]
                    ends = np.array([h * -b, h * (math.radians(140) - b)])
                    low[i], high[i] = ends.min(0) - math.radians(4), ends.max(0) + math.radians(4)
        for bones, _, _ in self.tails:
            for n in bones:
                i = where[n]
                low[i], high[i], full[i], limp[i], bulk[i] = np.radians((-40,) * 3), np.radians((40,) * 3), 4, .8, .004
        for n, _ in self.wheels:
            bulk[where[n]] = .05
        if self.machine:                                 # rusty joints rather than flesh
            limp *= 1.6
        return dict(names=names, low=low, high=high, full=full, limp=limp, mass=bulk, grip=grip)

    def death(self, seconds=None):
        """How it goes down, worked out from its weight, its joints and the ground (fall.py): "death" where it stands, and "death_run" at the speed of its run,
        when it has one. After its parts: it lands on them."""
        points, links = Beast.surface(self)
        legs, top = [g.bones for g in self.legs], "chest" if "chest" in self.rig.names else "body"
        lets = {b: (.04 + .16 * i % .3, .34 + .16 * i % .3) for i, bones in enumerate(legs) for b in bones}
        lets.update({b: (0, .35) for a in self.arms for b in a.bones})
        lets.update({b: (.1, .9) for b in self.loose - {"body"}})
        two = len(self.legs) == 2
        folds = []                                       # knees that give way
        for i, g in enumerate(self.legs):
            for j, (h, _) in enumerate(zip(g.chain.hinge, g.chain.bend)):
                folds.append((g.bones[j + 1], .05 + .05 * i, .75, tuple(np.degrees(h * math.radians(60))), 90))
        hit = [(top, 0, .08, (-520 if two else -300, -260, 0))]
        self.down("death", dict(seconds=2.4, lets=lets, aims=folds, pushes=hit), {}, 0.0, seconds, points, links, two)
        flat = [(g.bones[j + 1], .9, 2.0, tuple(np.degrees(h * -.85 * b)), 30) for g in self.legs for j, (h, b) in enumerate(zip(g.chain.hinge, g.chain.bend))] if two else []      # face down: its shins come to rest
        if "run" in self.goes:
            clip = self.rig.clips["run"]
            self.down("death_run", dict(seconds=2.6, lets={b: (a * .4, z * .5) for b, (a, z) in lets.items()}, aims=folds[:1] + flat if two else folds, pushes=[(top, 0, .08, (60, -330, -300))]),
                      clip.pose(.45), math.hypot(*self.goes["run"]), seconds, points, links, two)

    def skin(self):
        return [(np.array([v.co for v in p["solid"].me.vertices]), p["bone"], p["soft"]) for p in self.kit.parts if p["bone"] != "root" and p["follow"] is None]

    def down(self, name, how, start, speed, seconds, points, links, two):
        own = self.solid()
        tall = float(self.middle[2])

        def wrong(made):
            """Two legs: it must lie; more: its body must be on the ground."""
            if self.wheels and not self.legs:
                return 0                                 # on its wheels, it only slumps
            places, turns = made[-1]
            height = places[0][2] / tall
            return max(0, height - (.42 if two else .60)) + (max(0, abs(turns[0][2, 2]) - .5) if two else max(0, .3 - turns[0][2, 2]))
        Beast.tumble(self, name, how, start, speed, seconds, points, links, own=own, tall=tall, wrong=wrong, after=lambda p: self.pushed({b: (rig.turned(r), m) for b, (r, m) in p.items()}))

    def play(self):
        """Its graph. It listens to what the PlayerController of s&box says by itself (move_x, move_y, move_groundspeed, b_grounded, aim_head_yaw,
        aim_head_pitch), and to b_attack or any other `act`, `b_dead` and `b_dead_run`."""
        if "idle" not in self.goes or len(self.goes) < 2:
            raise rig.RigError("a creature plays idle and at least one way of going: walk, run or gait")
        head = [b for b in ("head", "neck", "chest") if b in self.rig.names][:2]
        self.rig.graph = ("creature", dict(goes=[(n, v) for n, v in self.goes.items()], air="air" if "air" in self.said else None, land="land" if "land" in self.said else None, acts=self.acts,
                                           deaths=[(p, n) for p, n in (("b_dead", "death"), ("b_dead_run", "death_run")) if n in self.said], look=head if "head" in head else []))
        speeds = sorted(math.hypot(*v) for v in self.goes.values())
        self.rig.graph[1].update(size=self.size(), speeds=(self.speed("walk", speeds[1]), self.speed("run", speeds[-1])))
        self.rig.masks = {f"only_{n}": bones for _, n, bones in self.acts if bones}

    def speed(self, name, other):
        return math.hypot(*self.goes[name]) if name in self.goes else other

    def size(self):
        """(width, height) of what the player bumps into: its trunk, not its legs held out nor its arms."""
        top = max(float(e[2]) for i in range(1, len(self.rig.names)) for e in self.rig.segment(i))
        tops = [abs(g.top[1]) for g in (*self.legs, *self.arms)] or [.2 * top]
        return max(.3, 2 * max(tops) + .1 * top), top * 1.05

    def moves(self, walk=None, run=None, ways=8):
        """All the ready-made ones: idle, walk, run (metres per second), jump, attack, hurt, death, then play."""
        self.idle()
        self.walk(walk, ways)
        self.run(run, ways)
        if self.legs:
            self.jump()
            self.land()
        if "attack" not in self.said:
            self.attack()
        if "hurt" not in self.said:
            self.hurt()
        self.death()
        self.play()
