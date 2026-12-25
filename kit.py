"""Shapes of a Forge sbox recipe (README.md): metres, x forward, y left, z up, the ground at 0.

Every shape is a closed solid. Cuts and fusions are checked on the spot: a leak stops the recipe with the names of the two pieces, instead of
turning up as a hole in game. `Kit.part` gives a solid its material and adds it to the model; `Kit.hull` adds what stops a player.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector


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
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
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


class Kit:
    def __init__(self, seed=0):
        self.parts, self.hulls, self.random = [], [], random.Random(seed)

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
            out = [p[0]]
            for a, b, c in zip(p, p[1:], p[2:]):
                k = min(bend, (a - b).length * .49, (c - b).length * .49)
                u, w = b + (a - b).normalized() * k, b + (c - b).normalized() * k
                out += [u.lerp(b, t).lerp(b.lerp(w, t), t) for t in (0, .25, .5, .75, 1)]
            p = out + [p[-1]]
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

    # ---- the model
    def part(self, solids, look, colour=None, wear=.5, dirt=.5, rust=0.0, smooth=35, name=None):
        """Adds solids to the model. look: a material of looks.py; colour: "4a5238"; wear, dirt, rust: 0 to 1."""
        for s in flat([solids]):
            self.parts.append(dict(solid=s, look=look, colour=colour, wear=wear, dirt=dirt, rust=rust, smooth=smooth, name=name or s.name))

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
