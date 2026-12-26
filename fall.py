"""How an animal falls when it is shot: worked out, not drawn. Its bones have a weight, its joints a stop, its muscles let go one after the other, and the
ground holds what lands on it. No Blender needed.

The speeds of all the joints are found together at each small step (joints cannot come apart), pushing back what leans on a stop or on the ground."""
import math

import numpy as np

STEP = 1 / 480
WEIGHT = 9.81
TALL = .64                      # metres up to the hips of the animal these numbers were tuned on: others are worked out at its size, and a small one falls quicker
HOOVES = ("hand_l", "hand_r", "foot_l", "foot_r")
# Shot where it stands: its front legs fold and it kneels, its rear gives way after them, it rolls on its right side. The leg on top stays folded:
# left loose, the roll of the body throws it out like a kick.
STANDING = dict(
    seconds=2.6,
    lets=dict(arm=(.06, .40), fore=(.04, .32), hand=(.02, .26), neck=(.12, .9), head=(.15, 1.0), thigh=(.30, .75), shin=(.28, .70), foot=(.28, .70), hips=(.2, 1), chest=(.2, 1), tail=(0, .5)),
    aims=[("arm", .05, .7, (0, 24, 0), 120), ("fore", .05, .7, (0, -45, 0), 70), ("hand", .05, .7, (0, 95, 0), 50), ("neck", 0, .16, (0, -24, -10), 300), ("head", 0, .16, (0, -15, 0), 200),
          ("thigh", .32, .9, (0, -25, 0), 70), ("shin", .32, .9, (0, 45, 0), 60), ("foot", .32, .9, (0, -30, 0), 30),
          ("thigh_l", .5, 1.7, (-18, -22, 0), 60), ("thigh_l", 1.1, 2.3, (-18, -22, 0), 24), ("shin_l", .5, 1.7, (0, 45, 0), 40), ("shin_l", 1.1, 2.3, (0, 40, 0), 16),
          ("foot_l", .5, 2, (0, -30, 0), 12), ("thigh_r", 1.3, 1.6, (0, 8, 0), 25), ("arm_l", 1.25, 1.7, (0, -25, 0), 25), ("hand_l", 1.25, 1.7, (0, 50, 0), 6), ("neck", 1.2, 1.8, (0, -12, 0), 60)],
    pushes=[("chest", 0, .07, (0, -1500, 0))])
# Shot at a run: its front legs miss the ground, it dives on its shoulder, slides, its rear comes round after it.
RUNNING = dict(
    seconds=2.6,
    lets=dict(arm=(0, .10), fore=(0, .08), hand=(0, .08), neck=(.02, .5), head=(.05, .8), thigh=(.08, .35), shin=(.08, .35), foot=(.08, .35), hips=(.1, .8), chest=(.1, .8), tail=(0, .5)),
    aims=[("arm", 0, .5, (0, 35, 0), 80), ("fore", 0, .5, (0, -50, 0), 50), ("hand", 0, .5, (0, 95, 0), 40), ("neck", 0, .3, (0, 18, -10), 100),
          ("thigh", .2, .6, (0, -45, 0), 90), ("shin", .2, .6, (0, 70, 0), 70), ("foot", .2, .6, (0, -45, 0), 30),
          ("thigh_l", 1.15, 1.5, (0, 4, 0), 22), ("shin_l", 1.15, 1.5, (0, 22, 0), 14), ("thigh_l", 1.45, 1.9, (0, -20, 0), 22), ("shin_l", 1.45, 1.9, (0, 45, 0), 14)],
    pushes=[("chest", 0, .07, (0, -800, -500)), ("hips", .05, .15, (0, -480, 0))] + [(b, .03, .15, (0, 110, 0)) for b in HOOVES])
JOIN = 4 / 30                    # seconds the game takes to go from the run to the fall
EASE = .15                      # the last part of a fall, over which it comes to a stop
# which way each joint bends, in degrees from standing still about x (sideways), y (a leg: back; the head: down) and z; the muscles that hold it, in Nm per radian
STOPS = {"hips": ((-9, 9), (-10, 14), (-12, 12)), "chest": ((-9, 9), (-12, 12), (-12, 12)), "neck": ((-16, 16), (-28, 30), (-26, 26)), "head": ((-16, 16), (-24, 30), (-24, 24)),
         "tail": ((-45, 45), (-20, 70), (-40, 40)), "arm": ((-20, 20), (-48, 42), (-10, 10)), "fore": ((-4, 4), (-95, 8), (-4, 4)), "hand": ((-6, 6), (-12, 105), (-6, 6)),
         "thigh": ((-20, 20), (-55, 40), (-10, 10)), "shin": ((-4, 4), (-14, 85), (-4, 4)), "foot": ((-6, 6), (-70, 22), (-6, 6))}
HOLD = {"hips": 900, "chest": 900, "neck": 260, "head": 140, "tail": 3, "arm": 900, "fore": 900, "hand": 700, "thigh": 1100, "shin": 1000, "foot": 800}
LIMP = {"hips": 90, "chest": 90, "neck": 9, "head": 5, "tail": .6, "arm": 5, "fore": 2.5, "hand": 1.5, "thigh": 7, "shin": 3, "foot": 2}
MASS = {"body": .22, "hips": .20, "chest": .25, "neck": .08, "head": .09, "tail": .003, "arm": .018, "fore": .008, "hand": .005, "thigh": .028, "shin": .011, "foot": .006}


def skew(v):
    """The matrices that make a cross product, v x something, of each of these vectors."""
    out = np.zeros((*v.shape[:-1], 3, 3))
    out[..., 0, 1], out[..., 0, 2], out[..., 1, 0], out[..., 1, 2], out[..., 2, 0], out[..., 2, 1] = -v[..., 2], v[..., 1], v[..., 2], -v[..., 0], -v[..., 1], v[..., 0]
    return out


def turning(v):
    """The turns (n, 3, 3) of vectors whose length is an angle in radians."""
    a = np.linalg.norm(v, axis=-1)[..., None, None]
    k = skew(v / np.maximum(a[..., 0], 1e-12))
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def turned_by(r):
    """The other way: the vectors of these turns, below half a turn."""
    c = np.clip((np.trace(r, axis1=-2, axis2=-1) - 1) / 2, -1, 1)
    a = np.arccos(c)
    v = np.stack([r[..., 2, 1] - r[..., 1, 2], r[..., 0, 2] - r[..., 2, 0], r[..., 1, 0] - r[..., 0, 1]], -1)
    return v * (np.where(a < 1e-5, .5, a / np.maximum(2 * np.sin(a), 1e-9)))[..., None]


def degrees(r):
    """(x, y, z) of a turn, as rig.turned makes it."""
    return tuple(math.degrees(v) for v in (math.atan2(r[2, 1], r[2, 2]), -math.asin(max(-1, min(1, r[2, 0]))), math.atan2(r[1, 0], r[0, 0])))


def reach(points, most=70):
    """The few points that a shape can lean on: the furthest one each way."""
    k = np.arange(most) + .5
    a, z = k * math.pi * (1 + 5 ** .5), 1 - 2 * k / most
    ways = np.c_[np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z]
    return points[np.unique((points @ ways.T).argmax(0))]


HARDER = (1, .85, 1.15, .7, .55, .62, 1.3, .48, .4, .3)      # the pushes that are tried in turn: each shape rolls its own way


def on_its_side(made):
    """How far an animal is from lying flat on its side without having gone over its back."""
    last, over = made[-1][1][0], min(r[0][2, 2] for _, r in made)
    return max(0, .95 - abs(last[2, 1])) + max(0, -.45 - over) + max(0, abs(last[2, 0]) - .2)


LIFT = {"foot_l": .26, "hand_l": .26, "foot_r": .08, "hand_r": .08}       # metres its hooves may rise once it is down, for an animal of TALL: those on top, those below


def kicks(one, made):
    """How far the hooves of an animal rise past LIFT once it is on its side: a leg thrown up by the roll looks like a kick."""
    down = next((k for k, (_, r) in enumerate(made) if abs(r[0][2, 1]) > .7), len(made))
    much = 0.0
    for name, most in LIFT.items():
        i = one.names.index(name)
        sole = one.touch[one.touch_of == i] * one.big
        high = max((o[i][2] + (sole @ r[i][2]).min() for o, r in made[down:]), default=0)
        much += max(0, high / one.big - most)
    return much


def fallen(make, how, shots, wrong=None):
    """The first push after which it lies as it should without throwing its legs up, as (Fall, its pictures); or the nearest to that, lying well first.
    wrong: how far the pictures are from it, for what is not a four-legged animal."""
    best = None
    for k in HARDER:
        one = make()
        made = one.run(how["seconds"], shots, how["lets"], how["aims"], [(b, a, z, tuple(k * v for v in f)) for b, a, z, f in how["pushes"]])
        off = wrong(made) if wrong else 3 * on_its_side(made) + kicks(one, made)
        if best is None or off < best[0]:
            best = off, one, made
        if not off:
            break
    return best[1:]


class Fall:
    """bones: rig.Rig; skin: {bone: its points at rest}; start: a clip-like whose pose(0) is where it begins; speed: metres per second forward;
    tall: metres up to its hips. Inside, all is at the size of TALL.
    holds: for what is not a four-legged animal, its bones and, for each, how it holds: dict(names, low, high, full, limp, mass, grip)."""

    def __init__(self, bones, skin, start, weight=90.0, speed=0.0, tall=TALL, holds=None):
        self.big = tall / TALL
        self.names = holds["names"] if holds else [n for n in bones.names if n != "root"]
        n = len(self.names)
        self.kind = [m.rsplit("_", 1)[0] if m[-2:] in ("_l", "_r") else m for m in self.names]
        self.up = [self.names.index(bones.names[bones.up[bones.index(m)]]) if bones.up[bones.index(m)] else -1 for m in self.names]
        places, turns = bones.world(start, 0)
        which = [bones.index(m) for m in self.names]
        self.at = np.array([bones.at[i] for i in which]) / self.big
        self.o, self.r = places[which] / self.big, turns[which]
        self.arms = np.array([self.at[i] - self.at[p] if p >= 0 else np.zeros(3) for i, p in enumerate(self.up)])      # from the parent's place, at rest
        self.above = np.zeros((n, n))
        for i in range(n):
            j = i
            while j >= 0:
                self.above[i, j], j = 1, self.up[j]
        self.mass = weight * (holds["mass"] if holds else np.array([MASS[k] for k in self.kind]))
        self.mass *= weight / self.mass.sum()
        self.centre, self.inertia, self.touch, self.touch_of = np.zeros((n, 3)), np.zeros((n, 3)), [], []
        for i, m in enumerate(self.names):
            own = skin.get(m)
            if own is None or len(own) < 4:
                around = np.vstack([np.eye(3), -np.eye(3)]) * max(bones.girth[bones.index(m)], .03 * self.big)
                own = np.array([end + d for end in bones.segment(bones.index(m)) for d in around])
            own = own / self.big - self.at[i]
            lo, hi = own.min(0), own.max(0)
            self.centre[i] = (lo + hi) / 2
            a = np.maximum(hi - lo, .05) ** 2
            self.inertia[i] = self.mass[i] / 12 * np.array([a[1] + a[2], a[0] + a[2], a[0] + a[1]])
            points = reach(own)
            self.touch.append(points)
            self.touch_of += [i] * len(points)
        self.touch, self.touch_of = np.concatenate(self.touch), np.array(self.touch_of)
        self.grip = (holds["grip"] if holds else np.array([.95 if k in ("hand", "foot") else .62 for k in self.kind]))[self.touch_of]
        self.low, self.high = (holds["low"], holds["high"]) if holds else (np.radians([[s[e] for s in STOPS.get(k, ((0, 0),) * 3)] for k in self.kind]) for e in (0, 1))
        self.full, self.limp = (holds["full"], holds["limp"]) if holds else (np.array([t.get(k, 0) for k in self.kind], float) for t in (HOLD, LIMP))
        self.v = np.zeros(3 + 3 * n)                                # of the first bone, then how fast each joint turns, in the axes of the world
        self.v[0] = speed / math.sqrt(self.big)
        self.free = np.array([p >= 0 for p in self.up])

    def level(self):
        """Set down on the ground."""
        spots = self.o[self.touch_of] + np.einsum("nij,nj->ni", self.r[self.touch_of], self.touch)
        self.o[:, 2] -= spots[:, 2].min()

    def step(self, dt, hold, aim, damp, push):
        n = len(self.names)
        lever = np.einsum("nij,nj->ni", self.r, self.centre)
        com = self.o + lever

        def moves(points, of):                                       # how the speeds of all joints move these points: (points, 3, 3 + 3n)
            j = np.zeros((len(points), 3, 3 + 3 * n))
            j[:, :, :3] = np.eye(3)
            j[:, :, 3:] = (-skew(points[:, None] - self.o[None]) * self.above[of][:, :, None, None]).transpose(0, 2, 1, 3).reshape(len(points), 3, 3 * n)
            return j
        jv = moves(com, np.arange(n))
        jw = np.zeros((n, 3, 3 + 3 * n))
        jw[:, :, 3:] = (self.above[:, :, None, None] * np.eye(3)).transpose(0, 2, 1, 3).reshape(n, 3, 3 * n)
        inertia = np.einsum("nij,nj,nkj->nik", self.r, self.inertia, self.r)
        flat = jv.reshape(3 * n, -1)
        m = flat.T @ (np.repeat(self.mass, 3)[:, None] * flat) + jw.reshape(3 * n, -1).T @ (inertia @ jw).reshape(3 * n, -1)
        m[np.arange(3, 3 + 3 * n), np.arange(3, 3 + 3 * n)] += .004
        w = jw @ self.v
        # what turning alone does to the speeds
        carried = np.zeros((n, 3))
        for i, p in enumerate(self.up):
            if p >= 0:
                carried[i] = carried[p] + np.cross(w[p], np.cross(w[p], self.o[i] - self.o[p]))
        carried += np.cross(w, np.cross(w, lever))
        force = np.einsum("nij,ni->j", jv, self.mass[:, None] * (np.array([0, 0, -WEIGHT]) - carried)) - np.einsum("nij,ni->j", jw, np.cross(w, np.einsum("nij,nj->ni", inertia, w)))
        for bone, f in push.items():
            force += jv[self.names.index(bone)].T @ np.array(f, float)
        # muscles and stops
        up = np.array(self.up)
        parent = self.r[up]
        bent = turned_by(np.einsum("nji,njk->nik", parent, self.r))
        over = np.where(bent > self.high, bent - self.high, np.where(bent < self.low, bent - self.low, 0))
        stop = 500 * np.sqrt(np.maximum(self.mass, .5))[:, None]
        k = hold[:, None] + stop * (over != 0)
        pull = -hold[:, None] * (bent - aim) - stop * over
        d = damp[:, None] + .02 * stop * (over != 0)
        soft = d * dt + k * dt * dt
        turn = np.einsum("nij,nj,nkj->nik", parent, soft, parent)
        torque = np.einsum("nij,nj->ni", parent, pull)
        for i in np.flatnonzero(self.free):
            s = slice(3 + 3 * i, 6 + 3 * i)
            m[s, s] += turn[i]
            force[s] += torque[i]
        # the ground
        spots = self.o[self.touch_of] + np.einsum("nij,nj->ni", self.r[self.touch_of], self.touch)
        down = np.flatnonzero(spots[:, 2] < 0)
        free = m
        rhs = m @ self.v - np.concatenate([np.zeros(3), np.einsum("nij,nj->ni", turn, self.v[3:].reshape(n, 3)).ravel() * self.free.repeat(3)]) + dt * force
        if len(down):
            j = moves(spots[down], self.touch_of[down])
            depth, stiff, slow = -spots[down, 2], 150000.0, 900.0
            slip = np.einsum("nij,j->ni", j[:, :2], self.v)
            weight = np.maximum(stiff * depth - slow * (j[:, 2] @ self.v), 0)
            rub = self.grip[down] * weight / np.maximum(np.linalg.norm(slip, axis=1), .02)
            on = weight > 0
            free = m + j[:, 2].T @ ((on * (slow * dt + stiff * dt * dt))[:, None] * j[:, 2]) + sum(j[:, a].T @ ((rub * dt)[:, None] * j[:, a]) for a in (0, 1))
            rhs = rhs + dt * j[:, 2].T @ (on * stiff * depth)
        self.v = np.linalg.solve(free, rhs)
        w = jw @ self.v
        self.o[0] = self.o[0] + dt * self.v[:3]
        self.r = turning(w * dt) @ self.r
        for i, p in enumerate(self.up):
            if p >= 0:
                self.o[i] = self.o[p] + self.r[p] @ self.arms[i]

    def run(self, seconds, shots, lets, aims=(), pushes=(), damping=1.0):
        """[(places, turns)], `shots` pictures evenly over the time. lets: {kind of bone, or bone: (when its muscles start to go, when they have gone)};
        aims: [(bone, from, to, (x, y, z) degrees, Nm per radian)], a muscle that pulls for a while; pushes: [(bone, from, to, (x, y, z) newtons)].
        Over the last part time slows down to a stop: it ends still."""
        n = len(self.names)
        bent = turned_by(np.einsum("nji,njk->nik", self.r[np.array(self.up)], self.r))
        stand = np.where(self.free[:, None], bent, 0)
        self.low, self.high = np.minimum(self.low, stand), np.maximum(self.high, stand)      # a gallop may stretch a leg further: it does not snap back
        times = np.array([lets.get(m, lets.get(k, (0, .3))) for m, k in zip(self.names, self.kind)], float)
        self.level()
        out, t = [], 0.0
        for shot in range(shots):
            if shot:
                k = max(0.0, 1 - (shots - 1 - shot + .5) / (EASE * (shots - 1)))
                span = seconds / (shots - 1) * (1 - k)
                many = max(1, math.ceil(span / STEP))
                for _ in range(many):
                    self.now(t, span / many, self.full, self.limp, times, stand, aims, pushes, damping)
                    t += span / many
            out.append((self.o * self.big, self.r.copy()))
        return out

    def now(self, t, dt, full, limp, times, stand, aims, pushes, damping):
        """What the muscles do at t, and a small step."""
        left = np.clip(1 - (t - times[:, 0]) / np.maximum(times[:, 1] - times[:, 0], 1e-6), 0, 1) ** 2
        hold = limp + (full - limp) * left
        aim = stand * np.maximum(left, .35)[:, None]
        for bone, a, b, turn, nm in aims:
            if a <= t < b:
                k = math.sin(math.pi * (t - a) / (b - a)) ** 2 * nm
                for i, (m, kind) in enumerate(zip(self.names, self.kind)):
                    if bone in (m, kind):
                        aim[i] = (aim[i] * hold[i] + np.radians(turn) * k) / (hold[i] + k)
                        hold[i] += k
        damp = damping * (.035 * hold + .25 * np.sqrt(limp))
        self.step(dt, hold, aim, damp, {bone: f for bone, a, b, f in pushes if a <= t < b})

    def poses(self, made):
        """What rig.Clip wants of each picture: {bone: (degrees, metres)}."""
        out = []
        for o, r in made:
            said = {}
            for i, (name, p) in enumerate(zip(self.names, self.up)):
                said[name] = (degrees(r[i] if p < 0 else r[p].T @ r[i]), tuple(o[i] - self.at[i] * self.big) if p < 0 else (0, 0, 0))
            out.append(said)
        return out
