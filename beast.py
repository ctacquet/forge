"""A four-legged animal: its bones from a few joints, and its movements worked out from them. No Blender needed.

Feet are put on the ground first and the legs follow: at the speed a gait was made for, a foot that is down does not slide.
"""
import math

import numpy as np

import fall
import rig

SIDES = (("l", 1), ("r", -1))
# when each foot lands, as a part of the cycle, and how long it stays down
GAITS = {"walk": (dict(hind_l=0, front_l=.25, hind_r=.5, front_r=.75), .64), "trot": (dict(hind_l=0, front_r=0, hind_r=.5, front_l=.5), .46),
         "run": (dict(hind_l=0, hind_r=.12, front_l=.46, front_r=.58), .30)}
WAVE = 2 * math.pi


class Said:
    """A pose already known, in the place of a clip."""

    def __init__(self, bones):
        self.bones = bones

    def pose(self, t):
        return self.bones


def along(v):
    """The angle of a direction seen from the side: a turn about y adds to it."""
    return math.atan2(v[0], v[2])


def pitch(a):
    s, c = math.sin(a), math.cos(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def keyed(t, *keys):
    """The value at t of (time, number) pairs, starting and stopping gently at each."""
    return rig.between([(a, (v,)) for a, v in keys], t, "smooth")[0]


class Beast:
    """joints, each (x, y, z): hips, chest (where the spine ends), neck, head (where it turns), nose; tail: two points; hind and front: the
    left leg, (top, middle, ankle, sole), the right one being its mirror; or both, (left, right), for a finished model that stands with one ahead."""

    def __init__(self, bones, hips, chest, neck, head, nose, tail, hind, front, skin=None):
        """skin: gives [(points, their bone or bones, soft)] when asked, for what lands on the ground; without it, the bones alone."""
        self.rig, self.skin, self.tall = bones, skin, hips[2]
        hips, chest = np.array(hips, float), np.array(chest, float)
        middle = (hips + chest) / 2
        back, fore = middle + (hips - middle) * .3, middle + (chest - middle) * .3
        self.middle, self.legs, self.speeds, self.said = middle, {}, {}, {}
        thick = .24 * hips[2]
        bones.bone("body", middle, tip=fore, girth=thick)
        bones.bone("hips", back, "body", tip=hips, girth=thick)
        bones.bone("chest", fore, "body", tip=chest, girth=thick)
        bones.bone("neck", neck, "chest", tip=head, girth=.7 * thick, ahead=(1, 0, 0))
        bones.bone("head", head, "neck", tip=nose, girth=thick, ahead=(1, 0, 0))       # as thick as the trunk: the ears are far above the bone, and go with it
        bones.bone("tail", tail[0], "hips", tip=tail[1])
        for side, s in SIDES:
            for end, parent, names, leg in (("hind", "hips", ("thigh", "shin", "foot"), hind), ("front", "chest", ("arm", "fore", "hand"), front)):
                both = np.ndim(leg) == 3                 # each its own, as they are
                p = [np.array(q, float) * (1, 1 if both else s, 1) for q in (leg[s < 0] if both else leg)]
                up = parent
                for i, n in enumerate(names):
                    bones.bone(f"{n}_{side}", p[i], up, tip=p[i + 1], reach=.8 * abs(p[i][1]))       # short of the middle of the belly
                    up = f"{n}_{side}"
                self.legs[f"{end}_{side}"] = ([f"{n}_{side}" for n in names], parent, p)
        self.even = {leg: float(np.mean([self.legs[f"{leg[:-1]}{s}"][2][3][0] for s, _ in SIDES]) - p[3][0]) for leg, (_, _, p) in self.legs.items()}      # to walk level
        self.bones = [n for n in bones.names if n not in ("root", "tail")]
        self.soft = .12 * hips[2]

    def stand(self, body, feet):
        """The whole pose: that of the body, and the legs that put each sole where it is wanted. feet: {leg: (metres ahead, metres up, degrees of the foot)}."""
        said = {b: v if isinstance(v[0], (tuple, list)) else (v, (0, 0, 0)) for b, v in body.items()}
        places, turns = self.rig.world(Said(said))
        for leg, (names, parent, (top, mid, ankle, sole)) in self.legs.items():
            ahead, up, tilt = feet.get(leg, (0, 0, 0))
            k = self.rig.index(parent)
            foot = math.radians(tilt)
            want = sole + (ahead, 0, up) - pitch(foot) @ (sole - ankle)
            start = places[k] + turns[k] @ (top - self.rig.at[k])
            lean = math.atan2(turns[k][0, 2], turns[k][2, 2])
            a, b = (np.linalg.norm(v * (1, 0, 1)) for v in (mid - top, ankle - mid))      # seen from the side, as `way`: a turn about y keeps what goes sideways
            way = (want - start) * (1, 0, 1)
            far = min(max(np.linalg.norm(way), abs(a - b) + 1e-4), (a + b) * .9995)
            side = math.copysign(1, math.remainder(along(mid - top) - along(ankle - top), WAVE))      # the knee stays on its side
            upper = along(way) + side * math.acos((a * a + far * far - b * b) / (2 * a * far))
            knee = start + pitch(upper) @ (0, 0, a)
            reached = start + way / max(np.linalg.norm(way), 1e-9) * far
            one, two = upper - along(mid - top), along(reached - knee) - along(ankle - mid)
            for n, angle in zip(names, (one - lean, two - one, foot - two)):
                angle = math.degrees(math.remainder(angle, WAVE))
                said[n] = ((0, angle, 0), (0, 0, 0))
        return said

    @staticmethod
    def step(t, lands, down, reach, lift, curl):
        """A foot at t of the cycle: carried back with the ground while it is down, then swung forward."""
        t = (t - lands) % 1
        if t < down:
            return reach * (.5 - t / down), 0, 0
        k, slope = (t - down) / (1 - down), -reach * (1 - down) / down        # leaves and lands at the speed of the ground
        h = (2 * k ** 3 - 3 * k ** 2 + 1) * -reach / 2 + (k ** 3 - 2 * k ** 2 + k) * slope + (3 * k ** 2 - 2 * k ** 3) * reach / 2 + (k ** 3 - k ** 2) * slope
        return h, lift * math.sin(math.pi * k) ** 1.5, curl * math.sin(math.pi * k) ** 2 * (1 - .6 * k)

    def add(self, name, seconds, pose, loop=False, speed=None):
        self.rig.clip(name, seconds, pose, loop)
        self.said[name] = loop
        if speed is not None:
            self.speeds[name] = speed

    def idle(self, seconds=4.0, name="idle"):
        """Breathes, looks about, swings its tail."""
        def pose(t):
            w = WAVE * t
            breath, look = math.sin(2 * w), math.sin(w)
            return self.stand({"body": ((0, .3 * breath, 0), (0, 0, .004 * breath)), "chest": (0, -.8 * breath, 0), "neck": (0, 2 * look, 5 * look),
                               "head": (2 * look, 3 * math.sin(w + 1), 8 * math.sin(w + .3)), "tail": (14 * math.sin(3 * w), 0, 0)}, {})
        self.add(name, seconds, pose, True, 0)

    def gait(self, name, reach, seconds, kind=None, lift=.10, bob=.015, dip=.02, swing=4.0):
        """A way of going. reach: metres that a foot covers on the ground; bob: how much the body goes up and down; dip: how much lower it is
        than at rest, so that the legs reach; swing: degrees of the head and spine."""
        lands, down = GAITS[kind or name]
        gallop = (kind or name) == "run"

        def pose(t):
            w = WAVE * t
            if gallop:                                   # gathered when the hind feet have landed, stretched when they have left
                bend = math.sin(w + .4)
                body = {"body": ((0, -swing * .9 * math.sin(w + 1.3), 0), (0, 0, bob * math.sin(w + 2.6) - dip)), "hips": (0, -swing * 1.6 * bend, 0),
                        "chest": (0, swing * .9 * bend, 0), "neck": (0, swing * 1.4 * math.sin(w + 1.0), 0), "head": (0, -swing * math.sin(w + .9), 0),
                        "tail": (0, 30 + 12 * math.sin(w), 0)}
            else:
                body = {"body": ((0, 0, 0), (0, 0, bob * math.cos(2 * w) - dip)), "hips": (0, 0, swing * .5 * math.sin(w)), "chest": (0, 0, -swing * .5 * math.sin(w)),
                        "neck": (0, swing * math.sin(2 * w + .6), 0), "head": (0, -swing * .5 * math.sin(2 * w), 0), "tail": (8 * math.sin(w), 0, 0)}
            feet = {leg: self.step(t, at, down, reach, lift, 70 if leg[0] == "h" else 85) for leg, at in lands.items()}
            return self.stand(body, {leg: (ahead + self.even[leg], up, tilt) for leg, (ahead, up, tilt) in feet.items()})
        self.add(name, seconds, pose, True, reach / (down * seconds))

    def walk(self, reach, seconds=1.0, **more):
        self.gait("walk", reach, seconds, **more)

    def run(self, reach, seconds=.5, **more):
        self.gait("run", reach, seconds, **{**dict(lift=.16, bob=.035, dip=.055, swing=6), **more})

    def attack(self, seconds=.9, lunge=.16, toss=34, name="attack"):
        """Feet planted: draws back with its head low, then throws its weight forward and its head up."""
        def pose(t):
            go = keyed(t, (0, 0), (.30, -.6), (.48, 1), (.62, .8), (1, 0))
            head = keyed(t, (0, 0), (.30, 1), (.40, .8), (.54, -1), (.66, -.7), (1, 0))
            low = keyed(t, (0, 0), (.30, 1), (.52, .3), (1, 0))
            return self.stand({"body": ((0, 5 * low, 0), (lunge * go, 0, -.05 * low)), "chest": (0, 5 * head, 0), "neck": (0, toss * .55 * head, 0),
                               "head": (8 * head, toss * .6 * head, 0), "tail": (0, -20 * abs(head), 0)}, {})
        self.add(name, seconds, pose)

    def death(self, seconds=None):
        """How it dies, worked out from its weight, its joints and the ground (fall.py), and not drawn: "death" where it stands, and "death_run", at the
        speed of its run, when it has one. Both end on its right side. The bones go forward by themselves: the game stops moving the animal."""
        points, links = self.surface()
        self.tumble("death", fall.STANDING, {}, 0.0, seconds, points, links)
        if "run" in self.speeds:
            self.tumble("death_run", fall.RUNNING, self.rig.clips["run"].pose(.45), self.speeds["run"], seconds, points, links, tuck=(45, 35))

    def surface(self):
        """(points of the skin, their weights), some thousands of them."""
        points, links = [], []
        for p, bone, soft in self.skin() if self.skin else ():
            p = p[::max(1, math.ceil(len(p) / 6000))]
            points.append(p)
            links.append(self.rig.weights(p, np.zeros(len(p), int), [bone], soft=[soft]))
        if not points:
            return None, None
        return np.concatenate(points), tuple(np.concatenate([a[k] for a in links]) for k in (0, 1))

    def tumble(self, name, how, start, speed, seconds, points, links, own=None, tall=None, wrong=None, after=None, tuck=None):
        """own, wrong: see fall.py; after: what is done to each picture at the end; tuck: degrees (hind, front) its legs are folded at the start:
        the game goes there from any moment of the run, and from there no leg has far to go, nor crosses the ground on its way."""
        tall = tall or self.tall
        seconds = seconds or how["seconds"] * math.sqrt(tall / fall.TALL)
        shots = round(seconds * rig.RATE) + 1
        skin = {}
        if points is not None:
            most = links[0][np.arange(len(points)), links[1].argmax(1)]
            skin = {self.rig.names[i]: points[most == i] for i in np.unique(most)}
        one, made = fall.fallen(lambda: fall.Fall(self.rig, skin, Said(start), speed=speed, tall=tall, holds=own), how, shots, wrong)
        poses = one.poses(made)
        if points is not None:                           # a skin that bends goes a little lower than the solid pieces that were dropped
            deep = np.array([max(0.0, -self.rig.posed(points, links, Said(p), 0)[:, 2].min()) for p in poses])
            near = np.arange(-4, 5)
            most = np.array([deep[np.clip(i + near, 0, shots - 1)].max() for i in range(shots)])
            pull = np.exp(-(near / 2.0) ** 2) / np.exp(-(near / 2.0) ** 2).sum()
            for i, p in enumerate(poses):
                turn, (x, y, z) = p["body"]
                p["body"] = (turn, (x, y, z + float(pull @ most[np.clip(i + near, 0, shots - 1)])))
        poses = [after(p) for p in poses] if after else poses
        if tuck:
            poses = [self.tucked(p, i / rig.RATE / math.sqrt(tall / fall.TALL), *tuck) for i, p in enumerate(poses)]
        if speed and tuck:                               # the run stays in place and the fall goes forward: mixed as they are, the body would stop, then leap
            going = [p["body"][1][0] / max(i / rig.RATE, 1e-9) for i, p in enumerate(poses)]
            going[0] = going[1]
            for i in range(math.ceil(fall.JOIN * rig.RATE)):
                turn, (_, y, z) = poses[i]["body"]
                poses[i]["body"] = (turn, (going[i] * fall.JOIN, y, z))
        self.add(name, seconds, lambda t: poses[round(t * (shots - 1))])

    @staticmethod
    def tucked(pose, t, hind, front, over=.25):
        """The pose, its legs starting folded under it, whatever they were doing, and joining it over `over` seconds."""
        k = keyed(t, (0, 1), (over, 0))
        for names, angle in (((("thigh", -1), ("shin", 2), ("foot", -1)), hind), ((("arm", 1), ("fore", -2), ("hand", 1)), front)):
            for side, _ in SIDES if k else ():
                for n, times in names:
                    turn, move = pose[f"{n}_{side}"]
                    turn = turn if np.ndim(turn) == 2 else rig.turned(turn)
                    pose[f"{n}_{side}"] = (fall.degrees(turn @ fall.turning(k * fall.turned_by(turn.T @ rig.turned((0, times * angle, 0))))), move)
        return pose

    def play(self):
        """The graph of an animal: the gaits by `move_groundspeed`, `b_attack` once, `b_dead` for good, or `b_dead_run` when it was running."""
        ways = sorted(((s, n) for n, s in self.speeds.items()))
        self.rig.graph = ("beast", [(n, s) for s, n in ways], *(n if n in self.said else None for n in ("attack", "death", "death_run")))
