"""Flat shapes for a recipe: drawn, rounded, cut and joined in two dimensions, then given to `outline` or `sweep` (kit.py).

A sketch is a list of closed loops, the material on the left of each: round the outside anticlockwise, round a hole clockwise.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

SAME = 1e-6          # closer than this, two points are one


class SketchError(ValueError):
    pass


def winding(points, loops):
    """How many times the loops turn round each point: 1 in the material, 0 outside or in a hole."""
    turns = np.zeros(len(points))
    for loop in loops:
        p = np.array(loop, float)
        for (ax, ay), (bx, by) in zip(p, np.roll(p, -1, 0)):
            side = (bx - ax) * (points[:, 1] - ay) - (by - ay) * (points[:, 0] - ax)
            turns += (ay <= points[:, 1]) & (by > points[:, 1]) & (side > 0)
            turns -= (by <= points[:, 1]) & (ay > points[:, 1]) & (side < 0)
    return turns


def area(loop):
    p = np.array(loop, float)
    q = np.roll(p, -1, 0)
    return float((p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]).sum() / 2)


def split(groups, keep):
    """(points, triangles) of the plane cut along every loop of the groups, where keep( the winding in each group ) holds."""
    points, edges = [], []
    for loop in (loop for loops in groups for loop in loops):
        n = len(points)
        points += [Vector(p) for p in loop]
        edges += [(n + i, n + (i + 1) % len(loop)) for i in range(len(loop))]
    if not points:
        return np.zeros((0, 2)), np.zeros((0, 3), int)
    p, _, t, *_ = delaunay_2d_cdt(points, edges, [], 0, SAME)
    p, t = np.array([tuple(v) for v in p]), np.array(t, int).reshape(-1, 3)
    middle = p[t].mean(1)
    return p, t[keep(*(winding(middle, loops) for loops in groups))]


def around(points, triangles):
    """The loops round a set of triangles, without the points that lie on a straight side."""
    edges = {(int(t[i]), int(t[(i + 1) % 3])) for t in triangles for i in range(3)}
    after = {}
    for a, b in edges:
        if (b, a) not in edges:
            if a in after:
                raise SketchError(f"two pieces only touch at the point ({points[a][0]:.4f}, {points[a][1]:.4f}): move one of them by a millimetre")
            after[a] = b
    loops = []
    while after:
        first, at = next(iter(after.items()))
        del after[first]
        loop = [first]
        while at != first:
            loop.append(at)
            at = after.pop(at)
        loops.append(tidy([tuple(map(float, points[i])) for i in loop]))
    return [loop for loop in loops if len(loop) > 2]


def tidy(loop):
    """Without double points nor points in the middle of a straight side."""
    loop = [p for p, q in zip(loop, loop[1:] + loop[:1]) if math.dist(p, q) > SAME]
    out = []
    for a, b, c in zip(loop[-1:] + loop[:-1], loop, loop[1:] + loop[:1]):
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > SAME * math.dist(a, c):
            out.append(b)
    return out


class Sketch:
    """Operations change it and return it, like those of a Solid; `copy` first to keep the original."""

    def __init__(self, loop):
        loop = tidy([(float(x), float(y)) for x, y in loop])
        if len(loop) < 3:
            raise SketchError("a sketch needs three points that are not in line")
        self.loops = [loop if area(loop) > 0 else loop[::-1]]

    def copy(self):
        s = object.__new__(Sketch)
        s.loops = [list(loop) for loop in self.loops]
        return s

    def _set(self, what, points, triangles):
        self.loops = around(points, triangles)
        if not self.loops:
            raise SketchError(f"{what} leaves nothing")
        return self

    # ---- place
    def _each(self, fn):
        self.loops = [[fn(*p) for p in loop] for loop in self.loops]
        return self

    def move(self, x=0, y=0):
        return self._each(lambda a, b: (a + x, b + y))

    def rot(self, angle, about=(0, 0)):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        (u, v) = about
        return self._each(lambda a, b: (u + (a - u) * c - (b - v) * s, v + (a - u) * s + (b - v) * c))

    def mirrored(self, axis="x"):
        s = self.copy()._each((lambda a, b: (-a, b)) if axis == "x" else (lambda a, b: (a, -b)))
        s.loops = [loop[::-1] for loop in s.loops]
        return s

    # ---- together
    def _with(self, others, what, keep):
        for o in others:
            for one in (o if isinstance(o, (list, tuple)) else (o,)):
                self._set(what, *split((self.loops, one.loops), keep))
        return self

    def add(self, *others):
        return self._with(others, "add", lambda a, b: (a > 0) | (b > 0))

    def cut(self, *others):
        return self._with(others, "cut", lambda a, b: (a > 0) & (b <= 0))

    def intersect(self, *others):
        return self._with(others, "intersect", lambda a, b: (a > 0) & (b > 0))

    # ---- corners and sides
    def _corners(self, new, over=20):
        """Replaces each corner that turns more than `over` degrees; new( corner, way back, way on, longest cut, turn ) -> points."""
        out = []
        for loop in self.loops:
            made = []
            for a, b, c in zip(loop[-1:] + loop[:-1], loop, loop[1:] + loop[:1]):
                a, b, c = map(np.array, (a, b, c))
                back, on = a - b, c - b
                m, n = np.linalg.norm(back), np.linalg.norm(on)
                back, on = back / m, on / n
                turn = math.pi - math.acos(max(-1, min(1, float(back @ on))))
                made += [tuple(b)] if turn < math.radians(over) else [tuple(map(float, p)) for p in new(b, back, on, min(m, n) * .4999, turn)]
            out.append(tidy(made))
        self.loops = out
        return self

    def fillet(self, r, segs=5):
        """Rounds every corner, inside ones too; a side that is too short gets a smaller round."""
        def new(b, back, on, most, turn):
            cut = min(r * math.tan(turn / 2), most)
            real = cut / math.tan(turn / 2)
            mid = b + (back + on) / np.linalg.norm(back + on) * real / math.cos(turn / 2)
            u, v = b + back * cut - mid, b + on * cut - mid
            return [mid + (u * math.sin(turn * (1 - i / segs)) + v * math.sin(turn * i / segs)) / math.sin(turn) for i in range(segs + 1)] if turn < 3.1 else [b]
        return self._corners(new)

    def chamfer(self, d):
        """Cuts every corner, d along each side."""
        return self._corners(lambda b, back, on, most, turn: [b + back * min(d, most), b + on * min(d, most)])

    def offset(self, d):
        """Material added all round (its holes shrink), or taken away below 0; corners stay sharp."""
        band = []                                        # a strip along each side, and what fills the corners between two of them
        for loop in self.loops:
            p = np.array(loop)
            way = np.roll(p, -1, 0) - p
            out = np.stack((way[:, 1], -way[:, 0]), 1) / np.linalg.norm(way, axis=1)[:, None] * d
            for i in range(len(p)):
                q, a, b = p[i], out[i - 1], out[i]
                band.append([q, q + b, p[(i + 1) % len(p)] + b, p[(i + 1) % len(p)]])
                if (a[0] * b[1] - a[1] * b[0]) * d > 1e-12 * d * d:
                    band.append([q, q + a, q + (a + b) / max(1 + float(a @ b) / d ** 2, .1), q + b])
        band = [q if area(q) > 0 else q[::-1] for q in band]
        keep = (lambda a, b: (a > 0) | (b > 0)) if d > 0 else (lambda a, b: (a > 0) & (b <= 0))
        return self._set(f"offset( {d} )", *split((self.loops, band), keep))

    # ---- read
    def area(self):
        return sum(area(loop) for loop in self.loops)

    def box(self):
        p = np.array([q for loop in self.loops for q in loop])
        return tuple(map(float, p.min(0))), tuple(map(float, p.max(0)))

    def filled(self):
        """(points, triangles) of the material."""
        return split((self.loops,), lambda w: w > 0)
