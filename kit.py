"""Shapes of a Forge sbox recipe (README.md): metres, x forward, y left, z up, the ground at 0.

Every shape is a closed solid. Cuts and fusions are checked on the spot: a leak stops the recipe with the names of the two pieces, instead of
turning up as a hole in game. `Kit.part` gives a solid its material and adds it to the model; `Kit.hull` adds what stops a player.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import marks


class RecipeError(Exception):
    pass


def turn(rot):
    rx, ry, rz = (math.radians(a) for a in rot)
    return Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")


class Solid:
    """A closed mesh. Operations change it and return it, so that they chain; `copy` first to keep the original."""

    def __init__(self, bm, name):
        self.name = name
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self.me = bpy.data.meshes.new(name)
        bm.to_mesh(self.me)
        bm.free()

    def bm(self):
        bm = bmesh.new()
        bm.from_mesh(self.me)
        return bm

    def _set(self, bm):
        bm.to_mesh(self.me)
        bm.free()
        return self

    def copy(self):
        s = object.__new__(Solid)
        s.name, s.me = self.name, self.me.copy()
        return s

    # ---- place
    def move(self, x=0, y=0, z=0):
        self.me.transform(Matrix.Translation((x, y, z)))
        return self

    def rot(self, x=0, y=0, z=0, about=(0, 0, 0)):
        c = Matrix.Translation(about)
        self.me.transform(c @ turn((x, y, z)) @ c.inverted())
        return self

    def scale(self, x, y=None, z=None):
        self.me.transform(Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1)))
        return self

    def mirrored(self, axis="y"):
        s = self.copy()
        s.me.transform(Matrix.Diagonal([-1 if a == axis else 1 for a in "xyz"] + [1]))
        s.me.flip_normals()
        return s

    def at(self, *places):
        """One copy per place: (x, y, z) or (x, y, z, yaw)."""
        out = []
        for p in places:
            s = self.copy()
            if len(p) > 3:
                s.rot(z=p[3])
            out.append(s.move(*p[:3]))
        return out

    # ---- shape
    def bevel(self, width, segs=2, edges="sharp"):
        """edges: sharp (over 30 degrees), x y z (those along an axis), top, bottom, or a function of an edge."""
        bm = self.bm()
        zs = [v.co.z for v in bm.verts]
        rim = {"top": max(zs), "bottom": min(zs)}

        def wanted(e):
            if callable(edges):
                return edges(e)
            if edges in rim:
                return all(abs(v.co.z - rim[edges]) < 1e-5 for v in e.verts) and e.calc_face_angle(0) > .5
            if edges in ("x", "y", "z"):
                return abs((e.verts[0].co - e.verts[1].co).normalized()["xyz".index(edges)]) > .999 and e.calc_face_angle(0) > .3
            return e.calc_face_angle(0) > math.radians(30)
        got = [e for e in bm.edges if wanted(e)]
        if not got:
            raise RecipeError(f"{self.name}: bevel( {edges} ) finds no edge")
        bmesh.ops.bevel(bm, geom=got, offset=width, segments=segs, profile=.5, affect="EDGES", clamp_overlap=True)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        return self._set(bm)

    def warp(self, fn):
        """fn( x, y, z ) -> (x, y, z) for every point: bends, dents, sag."""
        for v in self.me.vertices:
            v.co = fn(*v.co)
        return self

    def dent(self, *places):
        """Dents in sheet metal: (x, y, z, radius, depth), pushed towards the middle of the solid. Needs points to move: see `grid`."""
        mid = sum((v.co for v in self.me.vertices), Vector()) / len(self.me.vertices)
        for x, y, z, r, depth in places:
            c = Vector((x, y, z))
            push = (mid - c).normalized() * depth
            for v in self.me.vertices:
                k = 1 - (v.co - c).length / r
                if k > 0:
                    v.co += push * k * k * (3 - 2 * k)
        return self

    def grid(self, step):
        """Cuts the faces every `step` metres, so that warp and dent have points to move."""
        bm = self.bm()
        for axis in range(3):
            lo, hi = min(v.co[axis] for v in bm.verts), max(v.co[axis] for v in bm.verts)
            n = max(1, round((hi - lo) / step))
            for i in range(1, n):
                co = Vector()
                co[axis] = lo + (hi - lo) * i / n
                no = Vector()
                no[axis] = 1
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=co, plane_no=no)
        return self._set(bm)

    # ---- together
    def _boolean(self, others, op):
        for other in flat(others):
            before = volume(self.me)
            for solver in ("MANIFOLD", "EXACT"):
                a, b = link(self.me.copy(), self.name), link(other.me, other.name)
                m = a.modifiers.new("b", "BOOLEAN")
                m.operation, m.solver, m.object = op, solver, b
                me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
                bpy.data.objects.remove(a)
                bpy.data.objects.remove(b)
                bm = bmesh.new()
                bm.from_mesh(me)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
                bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
                leaks = sum(not e.is_manifold for e in bm.edges)
                bm.to_mesh(me)
                bm.free()
                if not leaks and len(me.polygons):
                    break
            else:
                raise RecipeError(f"{self.name} {'-' if op == 'DIFFERENCE' else '+'} {other.name}: the result leaks ({leaks} open edges). "
                                  "Move one of them by a millimetre: they share a face or only touch along an edge")
            if op == "DIFFERENCE" and abs(before - volume(me)) < 1e-10:
                raise RecipeError(f"{self.name}: the cut by {other.name} removes nothing, it misses")
            self.me = me
        return self

    def cut(self, *others):
        return self._boolean(others, "DIFFERENCE")

    def add(self, *others):
        return self._boolean(others, "UNION")

    def box(self):
        c = [v.co for v in self.me.vertices]
        return [min(p[i] for p in c) for i in range(3)], [max(p[i] for p in c) for i in range(3)]


def flat(items):
    for i in items:
        if isinstance(i, (list, tuple)):
            yield from flat(i)
        else:
            yield i


def volume(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    v = bm.calc_volume()
    bm.free()
    return v


def link(me, name):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def skin(rings, name, closed_ends=True):
    """A closed solid through rings of points of one count each."""
    bm = bmesh.new()
    v = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(v, v[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if closed_ends:
        bm.faces.new(v[0][::-1])
        bm.faces.new(v[-1])
    else:                                  # the last ring meets the first
        for i in range(n):
            bm.faces.new((v[-1][i], v[-1][(i + 1) % n], v[0][(i + 1) % n], v[0][i]))
    return Solid(bm, name)


def rounded(p, bend):
    """A path with its corners rounded."""
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        k = min(bend, (a - b).length * .49, (c - b).length * .49)
        u, w = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        out += [u.lerp(b, t).lerp(b.lerp(w, t), t) for t in (0, .25, .5, .75, 1)]
    return out + [p[-1]]


def sheet_of(rows, thick, name):
    """A closed solid from a grid of points: the sheet and its back, `thick` under it."""
    h, w = len(rows), len(rows[0])
    bm = bmesh.new()

    def normal(j, i):
        a = rows[j][min(i + 1, w - 1)] - rows[j][max(i - 1, 0)]
        b = rows[min(j + 1, h - 1)][i] - rows[max(j - 1, 0)][i]
        return a.cross(b).normalized()
    top = [[bm.verts.new(rows[j][i]) for i in range(w)] for j in range(h)]
    low = [[bm.verts.new(rows[j][i] - normal(j, i) * thick) for i in range(w)] for j in range(h)]
    for j in range(h - 1):
        for i in range(w - 1):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
            bm.faces.new((low[j][i], low[j + 1][i], low[j + 1][i + 1], low[j][i + 1]))
    rim = [(0, i) for i in range(w)] + [(j, w - 1) for j in range(1, h)] + [(h - 1, i) for i in range(w - 2, -1, -1)] + [(j, 0) for j in range(h - 2, 0, -1)]
    for (a, b), (c, d) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((top[a][b], low[a][b], low[c][d], top[c][d]))
    return Solid(bm, name)


def shell(rings, thick, name):
    """A closed solid from rings that start round a middle and end open, like a cloth over something: the skin and its inside."""
    n, inner = len(rings[0]), []
    for j, r in enumerate(rings):
        ring = []
        for i in range(n):
            a = r[(i + 1) % n] - r[i - 1]
            b = rings[min(j + 1, len(rings) - 1)][i] - rings[max(j - 1, 0)][i]
            ring.append(r[i] + a.cross(b).normalized() * thick)
        inner.append(ring)
    if (inner[-1][0] - rings[0][0]).length > (rings[-1][0] - rings[0][0]).length:       # the wrong side: the inside is towards the middle
        inner = [[p * 2 - q for p, q in zip(r, s)] for r, s in zip(rings, inner)]
    return skin([*rings, *inner[::-1]], name)


class Kit:
    math = math                  # for recipes: f.math.sin
    def __init__(self, seed=0, folder="."):
        self.parts, self.hulls, self.marks, self.random, self.folder = [], [], [], random.Random(seed), folder

    # ---- shapes
    def box(self, sx, sy, sz, at=(0, 0, 0), rot=(0, 0, 0), name="box"):
        """Centred in x and y, standing on at's z."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(at) @ turn(rot) @ Matrix.Translation((0, 0, sz / 2)) @ Matrix.Diagonal((sx, sy, sz, 1)))
        return Solid(bm, name)

    def cyl(self, r, h, at=(0, 0, 0), axis="z", r2=None, segs=24, name="cyl"):
        """Standing on `at` along +axis; r2: its other radius (cone)."""
        q = {"z": Matrix(), "x": turn((0, 90, 0)), "y": turn((-90, 0, 0))}[axis]
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2, depth=h,
                              matrix=Matrix.Translation(at) @ q @ Matrix.Translation((0, 0, h / 2)))
        return Solid(bm, name)

    def outline(self, points, depth, at=(0, 0, 0), plane="xz", name="outline"):
        """A flat outline given thickness, centred on it. plane xz: seen from the side, xy: from above, yz: from the front."""
        i, j = "xyz".index(plane[0]), "xyz".index(plane[1])
        k = 3 - i - j
        rings = []
        for s in (-.5, .5):
            ring = []
            for a, b in points:
                p = [0, 0, 0]
                p[i], p[j], p[k] = a, b, s * depth
                ring.append(tuple(p[n] + at[n] for n in range(3)))
            rings.append(ring)
        return skin(rings, name)

    def lathe(self, profile, segs=32, at=(0, 0, 0), name="lathe"):
        """(radius, height) from the foot up, turned about z. Radius 0 at an end closes in a point, else with a flat."""
        rings = [[(max(r, 1e-5) * math.cos(2 * math.pi * i / segs) + at[0], max(r, 1e-5) * math.sin(2 * math.pi * i / segs) + at[1], z + at[2])
                  for i in range(segs)] for r, z in profile]
        s = skin(rings, name)
        bm = s.bm()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=3e-5)
        return s._set(bm)

    def tube(self, path, r, segs=10, bend=0.0, name="tube"):
        """A round bar along points; bend: radius of its corners."""
        p = [Vector(q) for q in path]
        if bend:
            p = rounded(p, bend)
        d = [(p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized() for i in range(len(p))]
        side = d[0].orthogonal().normalized()
        rings = []
        for i, (c, n) in enumerate(zip(p, d)):
            side = (side - n * side.dot(n)).normalized()
            up = n.cross(side)
            rr = r[i] if isinstance(r, (list, tuple)) else r
            if 0 < i < len(p) - 1:         # a mitred corner keeps the bar's width
                rr /= max(.5, math.cos((p[i] - p[i - 1]).angle(p[i + 1] - p[i], 0) / 2))
            rings.append([c + (side * math.cos(2 * math.pi * k / segs) + up * math.sin(2 * math.pi * k / segs)) * rr for k in range(segs)])
        return skin(rings, name)

    def sack(self, sx, sy, sz, seed=0, name="sack"):
        """A filled bag lying down: a sewn lip at both ends, creases that run from it, a flat belly."""
        rnd = random.Random(seed)
        a = [rnd.uniform(0, 6.28) for _ in range(5)]

        def power(v, e):
            return math.copysign(abs(v) ** e, v)
        rings = []
        lip = .035 / sx                                  # the flat hem past the seam, about 2 cm long
        for u in [-1 - lip, -1] + [-.985 + 1.97 * i / 24 for i in range(25)] + [1, 1 + lip]:
            v = min(1, abs(u))
            flat = abs(u) >= 1
            w = .80 + .20 * (1 - v ** 4) ** .5
            h = .05 if flat else .10 + .90 * (1 - v ** 3.2) ** .55
            ring = []
            for k in range(28):
                t = 2 * math.pi * k / 28
                crease = 0 if flat else v ** 3 * (1 - v ** 12) * math.sin(8 * t + a[1 if u > 0 else 0])
                y = sy / 2 * w * power(math.cos(t), .7) * (1 + .03 * math.sin(5 * u + a[2]) + .03 * crease)
                z = sz / 2 * h * power(math.sin(t), .7) * (1 + .06 * math.sin(4 * u + a[3] + 2 * t) + .16 * crease)
                if flat:
                    z += sz * .05 * math.sin(3 * math.cos(t) + a[4])
                ring.append((sx / 2 * u, y, max(z, -sz * .42) + sz * .42))
            rings.append(ring)
        return skin(rings, name)

    # ---- ready-made (each returns solids to give to `part`)
    def barrel(self, r, h, belly=1.14, staves=18, thick=.018, hoops=(.05, .27, .73, .95), at=(0, 0, 0)):
        """A stave barrel standing up, r its radius at both ends: (staves, hoops, the two heads)."""
        def out(t):                                      # radius at a height from 0 to 1
            return r * (1 + (belly - 1) * (1 - (2 * t - 1) ** 2))
        planks, bands = [], []
        half, slit = math.pi / staves, .0005             # a hair between two staves: never the same plane twice
        for k in range(staves):
            mid, rings = 2 * math.pi * k / staves, []
            jut = self.random.uniform(-.0012, .0012)     # no two staves quite in line
            for i in range(9):
                t = i / 8
                a = out(t) + jut
                b, ring = a - thick, []
                for rr, turns in ((a, (-1, 0, 1)), (b, (1, -1))):
                    for s in turns:
                        w = mid + s * (half - slit / rr)
                        ring.append((rr * math.cos(w) + at[0], rr * math.sin(w) + at[1], t * h + at[2]))
                rings.append(ring)
            planks.append(skin(rings, "stave"))
        for t in hoops:
            tall = .035 * h ** .5
            t0, t1 = max(.004, t - tall / 2 / h), min(.996, t + tall / 2 / h)
            rings = [[(rr * math.cos(2 * math.pi * k / (staves * 2)) + at[0], rr * math.sin(2 * math.pi * k / (staves * 2)) + at[1], q * h + at[2])
                      for k in range(staves * 2)] for q, rr in ((t0, out(t0) - .004), (t0, out(t0) + .0035), (t1, out(t1) + .0035), (t1, out(t1) - .004))]
            bands.append(skin(rings, "hoop", closed_ends=False))
        inset = min(.03, h * .06)
        heads = [self.cyl(out(z / h) - thick * .5, .014, at=(at[0], at[1], at[2] + z - (.014 if z > h / 2 else 0)), segs=staves * 2, name="head") for z in (inset, h - inset)]
        return planks, bands, heads

    def rope(self, path, r, strands=3, twist=None, segs=6, bend=0.0, step=None):
        """A twisted rope along points, r its radius; twist: metres for one turn (default 9 r); bend: radius of its corners."""
        twist, step = twist or r * 9, step or r * 1.1
        p = [Vector(q) for q in path]
        if bend:
            p = rounded(p, bend)
        line, done = [p[0]], 0.0                         # a point every `step`, whatever the path's own points
        for a, b in zip(p, p[1:]):
            long = (b - a).length
            n = max(1, round(long / step))
            line += [a.lerp(b, i / n) for i in range(1, n + 1)]
        d = [(line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized() for i in range(len(line))]
        side, frames = d[0].orthogonal().normalized(), []
        for i, (c, n) in enumerate(zip(line, d)):
            side = (side - n * side.dot(n)).normalized()
            done += (c - line[i - 1]).length if i else 0
            frames.append((c, side.copy(), n.cross(side), done))
        thin = r / (1 + 1 / math.sin(math.pi / strands)) if strands > 1 else r
        off, thin = r - thin, thin * 1.12                # strands press into one another
        out = []
        for k in range(strands):
            w = [2 * math.pi * (k / strands + s / twist) for *_, s in frames]
            out.append(self.tube([c + (u * math.cos(a) + v * math.sin(a)) * off for (c, u, v, _), a in zip(frames, w)], thin, segs, name="strand"))
        return out

    def basket(self, r, h, flare=1.2, stakes=20, rows=None, reed=.006, at=(0, 0, 0)):
        """A round woven basket, r its radius at the foot, flare: how much wider its mouth is: (weave, stakes, rim, bottom)."""
        rows = rows or max(3, int((h - reed) / (reed * 2.05)))
        stakes += stakes % 2                             # even, so that a row closes on itself; the next one passes on the other side
        x, y, z = at

        def out(t):
            return r * (1 + (flare - 1) * t)
        weave, segs = [], stakes * 4
        for k in range(rows):
            t, rings = (k + .5) / rows, []
            for i in range(segs):
                a, u = 2 * math.pi * i / segs, reed + t * (h - reed)
                q = out(t) + reed * .75 * math.cos(math.pi * i / 4) * (1 if k % 2 else -1)
                rings.append([((q + e) * math.cos(a) + x, (q + e) * math.sin(a) + y, u + f + z)
                              for e, f in ((-.42 * reed, -.98 * reed), (.42 * reed, -.98 * reed), (.42 * reed, .98 * reed), (-.42 * reed, .98 * reed))])
            weave.append(skin(rings, "reed", closed_ends=False))
        posts = [self.tube([(out(t) * math.cos(a) + x, out(t) * math.sin(a) + y, reed * .8 + t * (h - reed * .8) + z) for t in (0, .5, 1)], reed * .62, 5, name="stake")
                 for a in (2 * math.pi * k / stakes for k in range(stakes))]
        rims = []
        for s in range(3):                               # three reeds plaited round the mouth
            pts = []
            for i in range(stakes * 3):
                a, w = 2 * math.pi * i / (stakes * 3), 2 * math.pi * (i / 6 + s / 3)
                pts.append((out(1) + reed * .8 * math.cos(w), a, h + reed * .8 * math.sin(w)))
            rings = [[((q + reed * .7 * math.cos(b)) * math.cos(a) + x, (q + reed * .7 * math.cos(b)) * math.sin(a) + y, u + reed * .7 * math.sin(b) + z)
                      for b in (2 * math.pi * j / 6 for j in range(6))] for q, a, u in pts]
            rims.append(skin(rings, "rim", closed_ends=False))
        return weave, posts, rims, [self.cyl(out(0) + reed * .3, reed * 1.6, at=(x, y, z), segs=stakes * 2, name="bottom")]

    def tarp(self, corners, sag=.15, folds=.03, step=.06, thick=.004, seed=0, name="tarp"):
        """A cloth held by its four corners, given in turn, that sags between them; folds: how deep its creases are."""
        rnd = random.Random(seed)
        a, b, c, d = (Vector(p) for p in corners)
        nu, nv = (max(4, round(max((p - q).length, (s - t).length) / step)) for p, q, s, t in ((a, b, d, c), (a, d, b, c)))
        ph = [rnd.uniform(0, 6.28) for _ in range(4)]

        def point(u, v):
            su, sv = 4 * u * (1 - u), 4 * v * (1 - v)
            p = a.lerp(b, u).lerp(d.lerp(c, u), v)
            drop = sag * (.6 * (su + sv) - .2 * su * sv)
            crease = 0
            for k, (cu, cv) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):       # creases run from each corner and die out
                x, y = abs(u - cu), abs(v - cv)
                far = math.hypot(x, y)
                crease += math.sin(9 * math.atan2(y, x + 1e-9) + ph[k]) * max(0, 1 - far / .7) ** 1.5 * min(1, far * 6)
            return p - Vector((0, 0, drop - folds * crease))
        return sheet_of([[point(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)], thick, name)

    def cover(self, sx, sy, sz, hang=.6, folds=.03, flare=.06, thick=.004, seed=0, at=(0, 0, 0), name="cover"):
        """A cloth laid over a box of that size (the box itself is not made); hang: how far down it falls, from 0 to 1."""
        rnd = random.Random(seed)
        n = max(48, 8 * round((sx + sy) / .09))
        waves = [(rnd.randint(5, 8), rnd.uniform(0, 6.28), .6), (rnd.randint(11, 15), rnd.uniform(0, 6.28), .4)]
        long = 2 * (sx + sy)

        def rim(k, grow, soft):
            """A point of the box's outline, pushed out, its corners rounded; and the way out."""
            s = (k / n * long) % long
            hx, hy = sx / 2, sy / 2
            for (x, y), (dx, dy), length, out in (((-hx, -hy), (1, 0), sx, (0, -1)), ((hx, -hy), (0, 1), sy, (1, 0)), ((hx, hy), (-1, 0), sx, (0, 1)), ((-hx, hy), (0, -1), sy, (-1, 0))):
                if s <= length:
                    break
                s -= length
            p = Vector((x + dx * s, y + dy * s))
            inner = Vector((max(-hx + soft, min(hx - soft, p.x)), max(-hy + soft, min(hy - soft, p.y))))
            way = p - inner
            way = way.normalized() if way.length > 1e-6 else Vector(out)
            return inner + way * (soft + grow), way
        soft = min(.03, sx / 4, sy / 4)
        rings = []
        for g in (.02, .35, .7, .93):                    # the top, from its middle
            rings.append([(q.x * g, q.y * g, sz + .003 + .003 * math.sin(3 * g + waves[0][1]) * g) for q in (rim(k, 0, soft)[0] for k in range(n))])
        rings.append([(*rim(k, .001, soft)[0], sz - .001) for k in range(n)])
        fall = sz * hang
        for i in range(1, 9):
            t, ring = i / 8, []
            for k in range(n):
                w = 2 * math.pi * k / n
                wave = sum(m * math.sin(f * w + p) for f, p, m in waves)
                q, _ = rim(k, .004 + flare * t ** 1.4 + folds * (t ** .8) * (1 + wave) * .5, soft)
                ring.append((q.x, q.y, sz - fall * t * (1 + .06 * wave * t)))
            rings.append(ring)
        return shell([[Vector(p) + Vector(at) for p in r] for r in rings], thick, name)

    # ---- the model
    def part(self, solids, look, colour=None, wear=.5, dirt=.5, rust=0.0, smooth=35, name=None, on=None):
        """Adds solids to the model. look: a material of looks.py; colour: "4a5238"; wear, dirt, rust: 0 to 1.
        on: the name of the part it is attached to (or several, or "ground"): checked to the millimetre."""
        on = (on,) if isinstance(on, str) else tuple(on or ())
        for s in flat([solids]):
            self.parts.append(dict(solid=s, look=look, colour=colour, wear=wear, dirt=dirt, rust=rust, smooth=smooth, name=name or s.name, on=on))

    def mark(self, text=None, at=(0, 0, 0), facing="right", height=None, width=None, image=None, colour=None, wear=.5, on=None, rot=0, stencil=True, font=None, depth=.02):
        """Paints words or a picture on the model, before the wear. at: its middle, on the surface; facing: front, back, left, right or top.
        height: of a capital, or of the picture (or its width). image, font: files of `ref/` beside the recipe. on: only these parts."""
        on = (on,) if isinstance(on, str) else tuple(on or ())
        try:
            self.marks.append(marks.make(text, image, at, facing, height, width, colour, wear, on, rot, stencil, font, depth, self.folder))
        except (ValueError, RuntimeError) as e:
            raise RecipeError(f"mark {text or image!r}: {e}") from None

    def hull(self, *solids):
        """What stops players and bullets: the convex hull of each solid, whatever is drawn. Without any, one box round the model."""
        for s in flat(solids):
            bm = bmesh.new()
            for v in s.me.vertices:
                bm.verts.new(v.co)
            r = bmesh.ops.convex_hull(bm, input=bm.verts)
            bmesh.ops.delete(bm, geom=list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(8), verts=bm.verts, edges=bm.edges)
            bmesh.ops.triangulate(bm, faces=bm.faces)
            self.hulls.append(Solid(bm, "hull"))
