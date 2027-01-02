"""Shapes of a Forge sbox recipe (README.md): metres, x forward, y left, z up, the ground at 0.

Every shape is a closed solid. Cuts and fusions are checked on the spot: a leak stops the recipe with the names of the two pieces, instead of
turning up as a hole in game. `Kit.part` gives a solid its material and adds it to the model; `Kit.hull` adds what stops a player.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import beast
import blend
import chips as broken
import creature
import drape
import flesh
import gaps
import held
import looks
import marks
import person
import photo as photo_module
import plant
import rig
import scan
import sculpt as clay
import tumble
import views
from sketch import Sketch


class RecipeError(Exception):
    pass


MANY = 200                      # solids that `drop` lets fall: each one that moves in the game is a bone


def turn(rot):
    rx, ry, rz = (math.radians(a) for a in rot)
    return Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")


class Solid:
    """A closed mesh. Operations change it and return it, so that they chain; `copy` first to keep the original."""

    colour = None                # what a loaded file says; `part` uses it when the recipe gives none
    source = None                # the full model a `scan` comes from, with its textures
    ways = None                  # how it falls, see `throw`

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
        s.name, s.me, s.colour, s.source, s.ways = self.name, self.me.copy(), self.colour, self.source, {k: v for k, v in (self.ways or {}).items() if k != "carries"}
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

    def throw(self, speed=(0, 0, 0), spin=(0, 0, 0), bounce=None, friction=None, density=None, mass=None, carries=None):
        """How this one falls in `drop`, when it is not as the others: speed in metres per second, spin in degrees per second about x, y and z, mass in kg.
        carries: solids that go with it and hit nothing, the stem of an apple, the label of a bottle."""
        self.ways = {k: v for k, v in dict(speed=speed, spin=spin, bounce=bounce, friction=friction, density=density, mass=mass, carries=carries).items() if v is not None}
        return self

    def flip(self):
        """Its faces look the other way: for a surface of `mesh` that shows its back."""
        self.me.flip_normals()
        return self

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

    def shear(self, angle, axis="z", way="x"):
        """Leans it: the higher along `axis`, the further along `way`; its foot stays in place."""
        if axis == way:
            raise RecipeError(f"{self.name}: shear along {axis} needs another way than {way}")
        a, w = "xyz".index(axis), "xyz".index(way)
        foot, k = self.box()[0][a], math.tan(math.radians(angle))
        for v in self.me.vertices:
            v.co[w] += (v.co[a] - foot) * k
        return self

    def noise(self, amount, scale=.1, seed=0, octaves=3):
        """An uneven surface, like rock or cast iron: up to `amount` metres in or out, in bumps about `scale` metres wide. Needs points: see `grid`."""
        off = Vector((seed * 17.31, seed * 5.77, seed * 11.13))
        moves = [v.normal * amount * max(-1, min(1, noise.fractal(v.co / scale + off, 1, 2, octaves))) for v in self.me.vertices]
        for v, m in zip(self.me.vertices, moves):
            v.co += m
        return self

    def decimate(self, tris):
        """Fewer triangles, `tris` at most, where they are missed least."""
        self.me.calc_loop_triangles()
        have = len(self.me.loop_triangles)
        if have > tris:
            ob = link(self.me, self.name)
            m = ob.modifiers.new("d", "DECIMATE")
            m.ratio, m.use_collapse_triangulate = tris / have, True
            self.me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(ob)
        return self

    def _flatter(self, needle):
        """Its flat faces cut again into few wide triangles, and the needles of `decimate`, thinner than `needle`, turned: they show as dark lines."""
        bm = self.bm()
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=needle / 3)
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.5), verts=bm.verts, edges=bm.edges)
        bmesh.ops.triangulate(bm, faces=bm.faces, ngon_method="BEAUTY")
        for _ in range(4):
            thin = []
            for f in bm.faces:
                e = max(f.edges, key=lambda e: e.calc_length())
                long = e.calc_length()
                if long > 6 * needle and 2 * f.calc_area() / long < needle:
                    thin.append(e)
            done = set()
            for e in thin:
                if not e.is_valid or not e.is_manifold or done & {v for f in e.link_faces for v in f.verts}:
                    continue
                f, g = sorted(e.link_faces, key=lambda f: f.calc_area())
                a, b = (next(v for v in h.verts if v not in e.verts) for h in (f, g))
                g.normal_update()
                made = [(b.co - a.co).cross(v.co - a.co) for v in e.verts]
                if min(abs(m.normalized().dot(g.normal)) for m in made) > .98 and made[0].dot(made[1]) < 0:      # only within a flat face
                    done |= {v for h in (f, g) for v in h.verts}
                    bmesh.utils.edge_rotate(e)            # refuses by itself when the edge already exists
            if not done:
                break
        return self._set(bm)

    def repair(self, weld=1e-5):
        """Tidies a loaded mesh: double points, faces without area, holes, faces turned the wrong way."""
        bm = self.bm()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=weld)
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._set(bm)

    # ---- measure
    def leaks(self):
        """Edges that do not have a face on each side: 0 for a closed solid."""
        bm = self.bm()
        n = sum(not e.is_manifold for e in bm.edges)
        bm.free()
        return n

    def size(self):
        lo, hi = self.box()
        return tuple(b - a for a, b in zip(lo, hi))

    def volume(self):
        return volume(self.me)

    # ---- together
    def _smooth(self, others, r, how, voxel, tris):
        for other in flat(others):
            size = min(max(self.size()), max(other.size())) if how == "add" else max(other.size())
            v = voxel or max(min(r / 3, size / 24), max(self.size()) / 160)
            if r <= 0 or v > r:
                raise RecipeError(f"{self.name}: a round of {r} m needs voxel= under it, and r above 0")
            for fine in (1, .93, .81):                   # two points in one cell can pinch: another grid does not
                points, faces = blend.blend(self.me, other.me, r, how, v * fine)
                if not len(faces):
                    raise RecipeError(f"{self.name}: smooth_{how} with {other.name} leaves nothing")
                me = bpy.data.meshes.new(self.name)
                me.from_pydata(points.tolist(), [], faces.tolist())
                got = self.copy()
                got.me = me
                if not got.leaks() and not got.decimate(tris).leaks():
                    break
            else:
                raise RecipeError(f"{self.name}: smooth_{how} with {other.name} leaks: try another voxel= (it was {v:.4f}) or more tris=")
            self.me = got.me
        return self

    def smooth_add(self, *others, r, voxel=None, tris=1500):
        """Joined, with a round of radius r in the corner between them. A fine mesh brought back to `tris`; what is thinner than `voxel` metres is lost,
        and two faces in one plane swell: let one of the solids stand a little further in."""
        return self._smooth(others, r, "add", voxel, tris)

    def smooth_cut(self, *others, r, voxel=None, tris=1500):
        """Cut, the rim of the hole rounded."""
        return self._smooth(others, r, "cut", voxel, tris)

    def smooth_intersect(self, *others, r, voxel=None, tris=1500):
        """Only what both have, the edge between them rounded."""
        return self._smooth(others, r, "intersect", voxel, tris)

    def chip(self, much=.5, look="concrete", size=None, tris=None, seed=0):
        """Broken edges, in the shape itself. much: 0 (nothing) to 1 (every edge). look: concrete (stone and brick too) breaks in lumps, wood in splinters along its long side.
        size: metres, about how deep the largest pieces go; the thickness of the solid decides without it. Another seed breaks elsewhere.
        For a whole part, `part(..., chips=.5)` does it."""
        if look not in broken.BREAKS:
            raise RecipeError(f"{self.name}: chips are for {' and '.join(broken.BREAKS)}, not {look}; metal and paint wear with wear=, and sheet metal with dent")
        if not 0 <= much <= 1:
            raise RecipeError(f"{self.name}: chips go from 0 to 1, not {much}")
        if not much:
            return self
        thick = broken.thickness(self.me) * 2
        size = size or min(.045, thick * .3)
        if size > thick * .5:
            raise RecipeError(f"{self.name}: chips of {size} m would eat through it, it is about {thick:.3f} m thick")
        tris = tris or broken.enough(self.me, look)
        for i, fine in enumerate((1, .93, .81, .87, .76)):
            points, faces = broken.chip(self.me, much, size, look, seed, fine)
            got = self.copy()
            got.me = bpy.data.meshes.new(self.name)
            got.me.from_pydata(points.tolist(), [], faces.tolist())
            if not len(faces) or got.leaks() or got.decimate(tris + tris * i // 8).leaks():
                continue
            corners = np.array([v.co for v in got.me.vertices])
            got.me.vertices.foreach_set("co", broken.within(corners, blend.tree(self.me)).ravel())
            neat = got.copy()._flatter(size * .15)
            self.me = got.me if neat.leaks() else neat.me
            return self
        raise RecipeError(f"{self.name}: its broken edges leak: try another seed= or size= (it was {size:.4f})")

    def sculpt(self, *strokes, mirror=None, tris=4000, detail=1.0):
        """Strokes of a brush on a closed solid, as on clay, one after the other: (brush, (x, y, z) or [points], radius or [one for each point], height).
        draw clay (flat on top) dig crease ridge inflate: height in metres, a quarter of the radius without it. pull: (dx, dy, dz), for horns, ears, a nose.
        pinch flatten fill smooth: strength, 0 to 1. Points are brought onto the surface. mirror="y": also on the other side.
        It makes its own triangles, then goes back to `tris`; detail: finer (2) or coarser (.5) work. `help sculpting`."""
        if mirror not in (None, "x", "y", "z"):
            raise RecipeError(f"{self.name}: mirror is x, y or z, not {mirror}")
        if self.leaks():
            raise RecipeError(f"{self.name}: sculpt needs a closed solid")
        if not .1 <= detail <= 4:
            raise RecipeError(f"{self.name}: detail goes from .1 to 4, not {detail}")
        try:
            points, faces = clay.sculpt(self.me, strokes, mirror and "xyz".index(mirror), detail)
        except clay.SculptError as e:
            raise RecipeError(f"{self.name}: {e}") from None
        self.me = bpy.data.meshes.new(self.name)
        self.me.from_pydata(points.tolist(), [], faces.tolist())
        self.decimate(tris)
        if self.leaks():
            raise RecipeError(f"{self.name}: once sculpted, {tris} triangles are too few to keep it closed: more tris=")
        return self

    def _at_once(self, others, op):
        """Pieces that stand apart go in one operation, many times faster; what is left is done one by one, where a mistake can be named."""
        left = []
        boxes = [np.array(o.box()) for o in others]
        rounds = []
        for i, b in enumerate(boxes):
            for one in rounds:
                if all((b[0] > boxes[j][1] + 1e-5).any() or (b[1] < boxes[j][0] - 1e-5).any() for j in one):
                    one.append(i)
                    break
            else:
                rounds.append([i])
        for one in rounds:
            if len(one) > 2:
                # each has to bite: a hair smaller, it still crosses the surface or lies inside
                body, ok = blend.tree(self.me), True
                bm = bmesh.new()
                for i in one:
                    bm.from_mesh(others[i].me)
                    if op == "DIFFERENCE":
                        small = others[i].copy()
                        small.me.transform(Matrix.Translation(c := Vector(boxes[i].mean(0))) @ Matrix.Scale(.9999, 4) @ Matrix.Translation(-c))
                        ok = ok and bool(body.overlap(blend.tree(small.me)))
                many = object.__new__(Solid)
                many.name, many.me = others[one[0]].name, bpy.data.meshes.new("many")
                bm.to_mesh(many.me)
                bm.free()
                was = self.me
                try:
                    if ok:
                        self._boolean([many], op, one_by_one=True)
                        continue
                except RecipeError:
                    self.me = was
            left += one
        return [others[i] for i in left]

    def _boolean(self, others, op, one_by_one=False):
        others = list(flat(others))
        if len(others) > 2 and not one_by_one:
            others = self._at_once(others, op)
        for other in others:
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
            if op == "DIFFERENCE" and abs(before - volume(me)) < 1e-10 and corners(me) == corners(self.me):      # a pin hole weighs as little as a miss, but it has corners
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


def corners(me):
    """Where they are, to a hundredth of a millimetre."""
    return {tuple(round(x, 5) for x in v.co) for v in me.vertices}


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
    """A closed solid from a grid of points: the sheet and its back, `thick` under it (one number, or one for each point)."""
    h, w = len(rows), len(rows[0])
    thick = np.broadcast_to(thick, (h, w)).tolist()
    bm = bmesh.new()

    def normal(j, i):
        a = rows[j][min(i + 1, w - 1)] - rows[j][max(i - 1, 0)]
        b = rows[min(j + 1, h - 1)][i] - rows[max(j - 1, 0)][i]
        return a.cross(b).normalized()
    top = [[bm.verts.new(rows[j][i]) for i in range(w)] for j in range(h)]
    low = [[bm.verts.new(rows[j][i] - normal(j, i) * thick[j][i]) for i in range(w)] for j in range(h)]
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


def pieces(me):
    """The separate shells of a mesh: (points, faces) of each."""
    root = list(range(len(me.vertices)))

    def top(i):
        while root[i] != i:
            root[i] = i = root[root[i]]
        return i
    for e in me.edges:
        a, b = e.vertices
        root[top(a)] = top(b)
    shells = {}
    for f in me.polygons:
        points, faces, index = shells.setdefault(top(f.vertices[0]), ([], [], {}))
        for i in f.vertices:
            if i not in index:
                index[i] = len(points)
                points.append(me.vertices[i].co.copy())
        faces.append([index[i] for i in f.vertices])
    return [(points, faces) for points, faces, _ in shells.values()]


def triangles(solids):
    """All the triangles of some solids, as numbers."""
    out = []
    for s in flat([solids]):
        s.me.calc_loop_triangles()
        v, t = np.empty(len(s.me.vertices) * 3), np.empty(len(s.me.loop_triangles) * 3, int)
        s.me.vertices.foreach_get("co", v)
        s.me.loop_triangles.foreach_get("vertices", t)
        out.append(v.reshape(-1, 3)[t.reshape(-1, 3)])
    return np.concatenate(out)


def slab(sketch, near, far, name):
    """A solid between two copies of a sketch; near, far: ( x, y ) -> a point in space."""
    if len(sketch.loops) == 1:
        return skin([[near(*p) for p in sketch.loops[0]], [far(*p) for p in sketch.loops[0]]], name)
    points, tris = sketch.filled()
    bm = bmesh.new()
    a, b = ([bm.verts.new(fn(*map(float, p))) for p in points] for fn in (near, far))
    count = {}
    for t in tris:
        bm.faces.new([a[i] for i in reversed(t)])
        bm.faces.new([b[i] for i in t])
        for i in range(3):
            e = int(t[i]), int(t[(i + 1) % 3])
            count[e] = count.get(e, 0) + 1
    for i, j in count:
        if (j, i) not in count:
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=.001, verts=bm.verts, edges=bm.edges)
    return Solid(bm, name)


class Kit:
    metal = True                 # does the shader of the project take a metal map?
    math = math                  # for recipes: f.math.sin
    def __init__(self, seed=0, folder=".", game=None):
        self.hairs, self.fringe, self.lights, self.leaves, self.joints = [], None, [], None, []
        self.parts, self.hulls, self.marks, self.random, self.folder = [], [], [], random.Random(seed), folder
        self.seed = seed
        self.falls = None            # the folder where `drop` keeps what it worked out
        self.rig, self.hull_bones, self.game, self.wearer, self.hand = rig.Rig(), [], game, None, None

    # ---- flat shapes, for `outline` and `sweep`; their gestures are in sketch.py
    def poly2d(self, *points):
        return Sketch(points)

    def rect2d(self, w, h, at=(0, 0), r=0):
        s = Sketch([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)])
        return (s.fillet(r) if r else s).move(*at)

    def ellipse2d(self, rx, ry, at=(0, 0), segs=32):
        return Sketch([(rx * math.cos(2 * math.pi * i / segs) + at[0], ry * math.sin(2 * math.pi * i / segs) + at[1]) for i in range(segs)])

    def circle2d(self, r, at=(0, 0), segs=32):
        return self.ellipse2d(r, r, at, segs)

    def regpoly2d(self, n, r, at=(0, 0), rot=0):
        """A regular outline of n sides, r from its middle to a corner."""
        return self.circle2d(r, segs=n).rot(rot).move(*at)

    def slot2d(self, long, wide, at=(0, 0), segs=16):
        """A long hole with round ends, `long` from end to end."""
        r, k = wide / 2, long / 2 - wide / 2
        if k <= 0:
            raise RecipeError("slot2d: longer than wide")
        half = [(k + r * math.cos(a), r * math.sin(a)) for a in (math.pi * (i / (segs // 2) - .5) for i in range(segs // 2 + 1))]
        return Sketch(half + [(-x, -y) for x, y in half]).move(*at)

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
        """A flat outline (points, or a sketch) given thickness, centred on it. plane xz: seen from the side, xy: from above, yz: from the front."""
        i, j = "xyz".index(plane[0]), "xyz".index(plane[1])
        k = 3 - i - j
        if isinstance(points, Sketch):
            def level(s):
                def place(a, b):
                    p = [0, 0, 0]
                    p[i], p[j], p[k] = a, b, s * depth
                    return tuple(p[n] + at[n] for n in range(3))
                return place
            return slab(points, level(-.5), level(.5), name)
        rings = []
        for s in (-.5, .5):
            ring = []
            for a, b in points:
                p = [0, 0, 0]
                p[i], p[j], p[k] = a, b, s * depth
                ring.append(tuple(p[n] + at[n] for n in range(3)))
            rings.append(ring)
        return skin(rings, name)

    def mesh(self, points, faces, uvs=None, both=False, name="mesh"):
        """A surface by hand: points (x, y, z), and faces, each the numbers of its points from 0, counter-clockwise seen from outside. uvs: a place (u, v) in the
        picture of `photo=` for each point, (0, 0) at its bottom left. The game draws a face from its front only: both=True shows an open surface from its two sides."""
        for q in faces:
            if len(set(q)) < 3 or len(set(q)) < len(q) or not all(0 <= i < len(points) for i in q):
                raise RecipeError(f"{name}: face {tuple(q)} needs three different points or more, numbered from 0 to {len(points) - 1}")
        if uvs is not None and len(uvs) != len(points):
            raise RecipeError(f"{name}: {len(uvs)} uvs for {len(points)} points")
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(map(float, p)) for p in points], [], [tuple(q) for q in faces])
        if uvs is not None:
            me.uv_layers.new(name=photo_module.OWN).data.foreach_set("uv", np.array([uvs[v.vertex_index] for v in me.loops], np.float32).ravel())
        s = object.__new__(Solid)                           # as they were given: `Solid` would turn them as it thinks best
        s.name, s.me = name, photo_module.twice(me) if both else me
        return s

    def sheet(self, rows, repeat=(1, 1), name="sheet"):
        """A thin surface through a grid of points, seen from both sides: a flag, a leaf, a curtain, for `photo=`. rows: from the bottom of the picture to its top, each from
        left to right; repeat: how many times the picture goes across and up. Too thin to be cut or bevelled."""
        rows = [list(r) for r in rows]
        wide = len(rows[0]) if rows else 0
        if len(rows) < 2 or wide < 2 or any(len(r) != wide for r in rows):
            raise RecipeError(f"{name}: two rows or more, of two points or more, all of one length")
        n = len(rows)
        return self.mesh([p for r in rows for p in r], [(j * wide + i, j * wide + i + 1, (j + 1) * wide + i + 1, (j + 1) * wide + i) for j in range(n - 1) for i in range(wide - 1)],
                         [(i / (wide - 1) * repeat[0], j / (n - 1) * repeat[1]) for j in range(n) for i in range(wide)], True, name)

    def plane(self, w, h, at=(0, 0, 0), facing="front", repeat=(1, 1), step=None, name="plane"):
        """A flat thin sheet, seen from both sides, for `photo=`: a fence, a poster, lace. at: its middle; facing: the side it is read from (front, back, left, right, top);
        repeat: how many times the picture goes across and up; step: metres between its points, for `warp`."""
        if facing not in marks.FACES:
            raise RecipeError(f"{name}: facing is {', '.join(marks.FACES)}, not {facing}")
        right, up = (Vector(v) for v in marks.FACES[facing])
        nu, nv = (max(1, round(v / step)) if step else 1 for v in (w, h))
        return self.sheet([[tuple(Vector(at) + right * w * (i / nu - .5) + up * h * (j / nv - .5)) for i in range(nu + 1)] for j in range(nv + 1)], repeat, name)

    def lathe(self, profile, segs=32, at=(0, 0, 0), name="lathe"):
        """(radius, height) from the foot up, turned about z. Radius 0 at an end closes in a point, else with a flat."""
        rings = [[(max(r, 1e-5) * math.cos(2 * math.pi * i / segs) + at[0], max(r, 1e-5) * math.sin(2 * math.pi * i / segs) + at[1], z + at[2])
                  for i in range(segs)] for r, z in profile]
        s = skin(rings, name)
        bm = s.bm()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=3e-5)
        return s._set(bm)

    def sweep(self, sketch, path, bend=0.0, up=(0, 0, 1), closed=False, name="sweep"):
        """A sketch without holes pulled along points: a rail, a gutter, a frame (closed: the end meets the start).
        The sketch's y starts towards `up`, its x to the right of the way; bend: radius of the corners, which are mitred without it."""
        if len(sketch.loops) != 1:
            raise RecipeError(f"{name}: sweep takes a sketch in one piece without a hole; sweep the hole too, and cut it")
        p = [Vector(q) for q in path]
        if closed and bend:
            half = (p[-1] + p[0]) / 2                    # starts in the middle of a side, so that every corner is rounded
            p = rounded([half, *p, half], bend)[:-1]
        elif bend:
            p = rounded(p, bend)
        n = len(p)
        legs = [(p[(i + 1) % n] - p[i]).normalized() for i in range(n)]
        side, frames = None, []
        for i in range(n):
            before, after = legs[i - 1] if closed or i else legs[0], legs[i] if closed or i < n - 1 else legs[n - 2]
            way = (before + after).normalized()
            if way.length < .5:
                raise RecipeError(f"{name}: the path turns back on itself at point {i}")
            if side is None:
                side = way.cross(Vector(up))
                if side.length < 1e-3:
                    raise RecipeError(f"{name}: the path starts along up={tuple(up)}: give another up")
            else:
                side = frames[-1][1].rotation_difference(way) @ side
            side = (side - way * side.dot(way)).normalized()
            corner = after - before
            frames.append((p[i], way, side.copy(), corner.normalized(), 1 / max(.2, way.dot(after)) - 1))
        twist = 0
        if closed:                                       # what the frame turned on its way round, given back little by little
            _, way, first, *_ = frames[0]
            last = frames[-1][1].rotation_difference(way) @ side
            twist = math.atan2(last.cross(first).dot(way), last.dot(first))
        rings = []
        for i, (c, way, across, corner, longer) in enumerate(frames):
            across = Matrix.Rotation(twist * i / n, 3, way) @ across
            high, ring = across.cross(way), []
            for x, y in sketch.loops[0]:
                q = across * x + high * y
                ring.append(c + q + corner * q.dot(corner) * longer)      # a mitred corner keeps the width
            rings.append(ring)
        return skin(rings, name, closed_ends=not closed)

    def flesh(self, *limbs, round=.08, voxel=.02, tris=3000, name="flesh"):
        """A soft body: limbs that melt into each other and into one skin, with a round of that radius where they meet. Each limb is a path of
        (x, y, z, half width, half height). Give the left side and the middle: the right side is their mirror."""
        for grid in (1, .97, 1.04, .93, 1.08):              # two limbs that almost touch can share a point: another grid parts them
            points, faces = flesh.surface(limbs, round, voxel * grid)
            bm = bmesh.new()
            made = [bm.verts.new(p) for p in points.tolist()]
            for q in faces.tolist():
                bm.faces.new([made[i] for i in q])
            s = Solid(bm, name).decimate(tris)
            if not s.leaks():
                return s
        raise RecipeError(f"{name}: the skin leaks where two limbs almost touch: try another voxel= (it was {voxel})")

    def limb(self, *stations, toward=(0, 0, 1), round=None, cut=False, end=None):
        """For `flesh`: a limb with a front, a back and a width of its own, running smoothly through its stations (x, y, z, half width, front, back) and, if
        wanted, how square it is (2: an oval, 3: almost a box). toward: where its front is: up for a trunk, (1, 0, 0) for a leg. cut: it is carved out;
        end: how far its ends bulge, if not round (.005: cut flat)."""
        return flesh.Limb(stations, toward, round, cut, end)

    def view(self, file, way, at, place, scale, where=None, both=True, clear=(), power=3.0):
        """A picture of `ref/` beside the recipe, laid on the skin from where it was seen: views.py. `part(..., "picture", views=[...])` wears it."""
        path = Path(file) if Path(file).is_absolute() else Path(self.folder) / file
        if not path.exists():
            raise RecipeError(f"view {file}: no such picture in {path.parent}")
        return views.View(path, way, at, place, scale, where, both, clear, power)

    def hair(self, on, count, long, lie, wide=.03, lift=.25, where=None, tone=1.0, steps=3):
        """Locks growing on a part already added: cut-out cards, of the colour of the skin under them (hair.py). count: how many; long: metres;
        lie(x, y, z) -> which way they lie, or one direction for all; where(x, y, z): how thick it grows, 0 to 1. long, lift and wide may be functions too."""
        if not any(p["name"] == on for p in self.parts):
            raise RecipeError(f"hair on {on}: no such part yet")
        if not self.rig:
            raise RecipeError(f"hair on {on}: needs a model with bones")
        self.hairs.append(dict(on=on, count=count, long=long, lie=lie, wide=wide, lift=lift, where=where, tone=tone, steps=steps))

    def _opened(self, file, what):
        """The objects of a file of `ref/`, just brought in."""
        path = Path(file) if Path(file).is_absolute() else Path(self.folder) / file
        kind = path.suffix.lower()
        how = {".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p), ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
               ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p), ".stl": lambda p: bpy.ops.wm.stl_import(filepath=p),
               ".ply": lambda p: bpy.ops.wm.ply_import(filepath=p), ".fbx": lambda p: bpy.ops.wm.fbx_import(filepath=p)}
        if kind not in how:
            raise RecipeError(f"{what} {file}: only {', '.join(sorted(how))}")
        if not path.exists():
            raise RecipeError(f"{what} {file}: no such file in {path.parent}")
        was = set(bpy.data.objects)
        try:
            how[kind](str(path))
        except RuntimeError as e:
            raise RecipeError(f"{what} {file}: {e}") from None
        new = [o for o in bpy.data.objects if o not in was]
        # the ball that the glTF importer adds to draw bones is not part of the model
        shapes = {b.custom_shape for o in new if o.type == "ARMATURE" for b in o.pose.bones if b.custom_shape}
        new = [o for o in new if o not in shapes]
        for o in shapes:
            bpy.data.objects.remove(o)
        bpy.context.view_layer.update()
        return new

    def load(self, file, part=None, scale=1, name=None):
        """The shape of a file of `ref/` beside the recipe (glb, gltf, obj, stl, ply, fbx), tidied and closed, in metres, its ends up as in the file.
        part: one object of it, by name. Its plain colour comes along, its textures do not. Often far too fine: `decimate`."""
        new = self._opened(file, "load")
        meshes = {o.name: o for o in new if o.type == "MESH"}
        if part is not None and part not in meshes:
            raise RecipeError(f"load {file}: no part {part}: {', '.join(sorted(meshes))}")
        bm, colour = bmesh.new(), None
        for o in [meshes[part]] if part is not None else meshes.values():
            me = o.data.copy()
            me.transform(o.matrix_world)
            if o.matrix_world.determinant() < 0:
                me.flip_normals()
            bm.from_mesh(me)
            for m in o.data.materials:
                shader = m and m.node_tree and next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if shader and not colour and not shader.inputs["Base Color"].links:
                    colour = "".join(f"{round(255 * max(0, min(1, 12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055))):02x}"
                                     for c in shader.inputs["Base Color"].default_value[:3])
        for o in new:
            bpy.data.objects.remove(o)
        s = Solid(bm, name or part or Path(file).stem)
        s.colour = colour
        if not len(s.me.polygons):
            raise RecipeError(f"load {file}: no surface in it")
        s.scale(scale).repair()
        if s.leaks():
            raise RecipeError(f"load {file}: {s.leaks()} edges stay open or have more than two faces, even once repaired: close it in Blender first")
        return s

    def scan(self, file, size, tris=3000, turn=0, at=(0, 0, 0), name=None, calm=0, piece=None):
        """A finished model of `ref/`, from Tripo or elsewhere, brought down to `tris` triangles. Give it to `part` with the look "scan": it keeps its own
        colours, shine and fine relief. size: its longest side in metres, or (x, y, z) to stretch it to those; turn: degrees round z, its front to +x;
        at: where its foot stands. Place it here: moved afterwards, it would lose its textures. calm: for a model whose hair, scales or bark are sculpted
        (Tripo H3.5), metres, .004 to .010: what is finer leaves the shape and stays in the relief of the texture, instead of splinters.
        piece: a part of its name, when the file holds several objects side by side and only one is wanted."""
        new = self._opened(file, "scan")
        meshes = self._pieces(new, file, piece)
        full = scan.one(meshes)
        for o in new:
            bpy.data.objects.remove(o)
        scan.placed(full, size, turn, at)
        s = object.__new__(Solid)                           # its faces already look the right way: `Solid` would guess again, wrongly on an open one
        s.name, s.me = name or Path(file).stem, bpy.data.meshes.new(name or Path(file).stem)
        s._set(scan.welded(full))
        if calm:
            s.me = scan.calmed(s.me, calm)
        s.decimate(tris)
        if scan.pierced(full) and s.leaks():                 # leaves and wire, one face thick: the game would not draw their back
            photo_module.twice(s.me)
        s.source = full
        return s

    def _pieces(self, objects, file, piece):
        """The surfaces of an opened file, those whose name holds `piece`."""
        meshes = [o for o in objects if o.type == "MESH" and len(o.data.polygons)]
        if not meshes:
            raise RecipeError(f"{file}: no surface in it")
        kept = [o for o in meshes if not piece or piece in o.name]
        if not kept:
            raise RecipeError(f"{file} has no piece {piece}: {', '.join(sorted(o.name for o in meshes))}")
        return kept

    def tube(self, path, r, segs=10, bend=0.0, name="tube", cap="flat"):
        """A round bar along points; bend: radius of its corners; cap="round": half a ball past each end."""
        p = [Vector(q) for q in path]
        if bend:
            p = rounded(p, bend)
        legs = [(b - a).normalized() for a, b in zip(p, p[1:])]
        # halfway between the two legs, whatever their lengths: the chord would lean to the long one and pinch the short one
        d = [(legs[max(i - 1, 0)] + legs[min(i, len(legs) - 1)]).normalized() for i in range(len(p))]
        side = d[0].orthogonal().normalized()
        rings = []
        for i, (c, n) in enumerate(zip(p, d)):
            side = (side - n * side.dot(n)).normalized()
            up = n.cross(side)
            rr = r[i] if isinstance(r, (list, tuple)) else r
            if 0 < i < len(p) - 1:         # a mitred corner keeps the bar's width
                rr /= max(.5, math.cos((p[i] - p[i - 1]).angle(p[i + 1] - p[i], 0) / 2))
            rings.append([c + (side * math.cos(2 * math.pi * k / segs) + up * math.sin(2 * math.pi * k / segs)) * rr for k in range(segs)])
        if cap == "round":
            for end, c, n in ((0, p[0], -d[0]), (-1, p[-1], d[-1])):
                rr, base = (r[end] if isinstance(r, (list, tuple)) else r), rings[end]
                ball = [[c + (q - c) * math.cos(a) + n * rr * math.sin(a) for q in base] for a in (math.radians(w) for w in (30, 60, 84))]
                rings = rings + ball if end else ball[::-1] + rings
        elif cap != "flat":
            raise RecipeError(f"{name}: cap is flat or round, not {cap}")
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
        corners = {round(c / long * n): c for c in (sx, sx + long / 2)}      # a point on these two as well: the others have theirs

        def rim(k, grow, soft):
            """A point of the box's outline, pushed out, its corners rounded; and the way out."""
            s = corners.get(k, k / n * long)
            soft = min(soft, 2 * grow)                   # rounder than that, the corners of the box would come through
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
        rings.append([(*rim(k, .001, soft)[0], sz + .001) for k in range(n)])      # over the edge of the box, not under it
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

    def drape(self, w, h, at, on=(), facing="top", pin=None, stiff=.3, thick=.003, step=None, floor=0.0, wind=(0, 0, 0), seconds=4.0, tris=3000, gather=1.0, name="cloth"):
        """A real cloth that falls over solids, or hangs: a tablecloth, a tarp on a pile, a curtain, a flag. w, h: its two sides in metres; at: its middle before it falls, clear of everything.
        on: the solids that it meets (they are not moved); floor: the height of the ground, None without one. facing="top": it starts lying flat; front back left right: upright.
        pin: what holds it: "top" (its upper edge), "corners" (the four, or the upper two when upright), or places [(x, y, z), ...], each the nearest point of the cloth.
        stiff: 0 silk, .3 cotton, 1 canvas; step: metres between two points, finer folds when smaller; wind: metres per second; gather: .5, a curtain drawn together to half its width, in pleats. One solid, `thick` metres thick. `help hanging`."""
        ways = {"top": ((1, 0, 0), (0, 1, 0)), "front": ((0, 1, 0), (0, 0, 1)), "back": ((0, -1, 0), (0, 0, 1)), "left": ((-1, 0, 0), (0, 0, 1)), "right": ((1, 0, 0), (0, 0, 1))}
        if facing not in ways:
            raise RecipeError(f"{name}: facing is {', '.join(ways)}, not {facing}")
        if not 0 <= stiff <= 1:
            raise RecipeError(f"{name}: stiff goes from 0 to 1, not {stiff}")
        step = step or max(w, h) / 56
        nu, nv = max(3, round(w / step)), max(3, round(h / step))
        if nu * nv > 10000:
            raise RecipeError(f"{name}: {nu} x {nv} points, 10000 at most: a larger step=")
        u, v = (np.array(x, float) for x in ways[facing])
        rows = np.array(at, float) + np.linspace(-w / 2, w / 2, nu + 1)[None, :, None] * u + np.linspace(-h / 2, h / 2, nv + 1)[:, None, None] * v
        if gather != 1:
            if not .3 <= gather < 1 or facing == "top":
                raise RecipeError(f"{name}: gather goes from .3 to 1, for a cloth that starts upright")
            # pleats as deep as it takes for the cloth to keep its length along them
            s, pleats, deep = np.linspace(0, 1, 20 * nu + 1), max(1, round(w * gather / .14)), 0.0
            for deep in np.linspace(0, w, 2000):
                line = np.stack((s * w * gather, deep * np.sin(2 * math.pi * pleats * s)), 1)
                long = np.append(0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1)))
                if long[-1] >= w:
                    break
            x, y = (np.interp(np.linspace(0, long[-1], nu + 1), long, line[:, k]) for k in range(2))
            rows = np.array(at, float) + (x - w * gather / 2)[None, :, None] * u + y[None, :, None] * np.cross(u, v) + np.linspace(-h / 2, h / 2, nv + 1)[:, None, None] * v
        held = np.zeros(rows.shape[:2], bool)
        if pin == "top" and facing != "top":
            held[-1] = True
        elif pin == "corners":
            held[[-1, -1] if facing != "top" else [0, 0, -1, -1], [0, -1] if facing != "top" else [0, -1, 0, -1]] = True
        elif isinstance(pin, (list, tuple)) and pin:
            for q in pin:
                far = np.linalg.norm(rows - np.array(q, float), axis=2)
                if far.min() > 2 * step:
                    raise RecipeError(f"{name}: pin {tuple(q)} is {far.min():.2f} m from the cloth")
                held[np.unravel_index(far.argmin(), far.shape)] = True
        elif pin is not None:
            raise RecipeError(f"{name}: pin is \"top\" (of a cloth that starts upright), \"corners\" or places, not {pin!r}")
        solids, slack = list(flat([on])), min(.004, step * .15)      # it lies a little high, so that no corner comes through when its triangles go
        if floor is None and not solids and not held.any():
            raise RecipeError(f"{name}: nothing stops it: on=, floor= or pin=")
        try:
            rows = drape.kept(self.falls, rows, held, [s.me for s in solids], thick, slack, stiff, floor, tuple(wind), seconds)
        except drape.DrapeError as e:
            raise RecipeError(f"{name}: {e}") from None
        # its back comes down that much, but for the hem, which shows how thick it is
        deep = np.minimum.outer(*(np.minimum(np.arange(n), np.arange(n)[::-1]) for n in rows.shape[:2]))
        return sheet_of([[Vector(p) for p in r] for r in rows], thick + (slack - .0004) * np.clip(deep / 3, 0, 1), name).decimate(tris)

    def hang(self, a, b, slack=.05, points=24):
        """The path of a rope, a cable or a chain that hangs between two points: for `tube`, `rope`, `sweep` or `chain`. slack: how much longer it is than the straight line (.05: 5 %)."""
        a, b = Vector(a), Vector(b)
        across, rise = math.hypot(b.x - a.x, b.y - a.y), b.z - a.z
        if slack <= 0 or across < 1e-6:
            raise RecipeError("hang: slack above 0, and two points that are not one above the other")
        long = (b - a).length * (1 + slack)
        want, lo, hi = math.sqrt(long ** 2 - rise ** 2) / across, 1e-6, 50.0      # sinh( x ) / x = want, x: half the width over the curve's size
        for _ in range(80):
            x = (lo + hi) / 2
            lo, hi = (x, hi) if math.sinh(x) / x < want else (lo, x)
        size = across / (2 * x)
        low = across / 2 - size * math.atanh(rise / long)                     # where it is lowest
        foot = a.z - size * math.cosh(low / size)
        out = []
        for i in range(points + 1):
            t = i / points
            p = a.lerp(b, t)
            out.append((p.x, p.y, foot + size * math.cosh((t * across - low) / size)))
        return out

    def chain(self, path, link=.04, wire=.004, wide=None, segs=6, name="chain"):
        """Links along a path, each turned a quarter from the last: a list of solids. link: length of one; wire: radius of its bar; wide: its width, .7 of its length.
        About 100 to 200 triangles a link: a long chain seen from afar is better as a `tube`."""
        wide = wide or link * .7
        if wide < 6.4 * wire or link < wide:
            raise RecipeError(f"{name}: links of {link} x {wide:.3f} m leave no room for a bar of radius {wire}: a tenth of their length, or less")
        p = [Vector(q) for q in path]
        ends = [0.0]
        for a, b in zip(p, p[1:]):
            ends.append(ends[-1] + (b - a).length)
        # the inside of each link rests on the bar of the next; the links stretch or shorten a little to end with the path
        n = max(1, round(ends[-1] / (link - 4 * wire)))
        gap = ends[-1] / n
        link = max(wide, gap + 4 * wire + min(.0005, .12 * wire))

        def place(s):
            i = next((i for i in range(1, len(ends)) if ends[i] >= s), len(ends) - 1)
            return p[i - 1].lerp(p[i], (s - ends[i - 1]) / max(ends[i] - ends[i - 1], 1e-12))
        r, straight = wide / 2 - wire, (link - wide) / 2
        ring = [(side * straight + r * math.cos(w), r * math.sin(w)) for side, turn_ in ((1, -90), (-1, 90)) for w in (math.radians(turn_ + 45 * k) for k in range(5))]
        out, side = [], None
        for i in range(n):
            a, b = place(i * gap), place((i + 1) * gap)
            along = (b - a).normalized()
            side = along.orthogonal().normalized() if side is None else (side - along * side.dot(along)).normalized()
            flat_ = side if i % 2 else along.cross(side)
            up, mid = along.cross(flat_), (a + b) / 2
            rings = []
            for j, (x, y) in enumerate(ring):
                before, after = ring[j - 1], ring[(j + 1) % len(ring)]
                way = Vector((after[0] - before[0], after[1] - before[1])).normalized()
                outward = along * way[1] - flat_ * way[0]
                c = mid + along * x + flat_ * y
                rings.append([c + (outward * math.cos(w) + up * math.sin(w)) * wire for w in (2 * math.pi * k / segs for k in range(segs))])
            out.append(skin(rings, name, closed_ends=False))
        return out

    # ---- spread about
    def scatter(self, solid, on, count, faces="top", seed=0, gap=0.0, size=(.8, 1.2), sink=0.0, upright=False):
        """Copies of a solid (made standing on z = 0) laid at random on the surface of another: gravel, rivets, debris.
        faces: top, sides, all, or a function of a face's way out; gap: metres between two middles at least; size: smallest and largest;
        sink: how deep they sit; upright: they stand straight even on a slope."""
        rnd = random.Random(seed)
        fits = {"top": lambda n: n[2] > .7, "sides": lambda n: abs(n[2]) < .5, "all": lambda n: True}.get(faces, faces)
        if not callable(fits):
            raise RecipeError(f"scatter: faces is top, sides, all or a function, not {faces}")
        t = triangles(on)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        area = np.linalg.norm(n, axis=1)
        n /= np.maximum(area, 1e-15)[:, None]
        good = [i for i in range(len(t)) if area[i] > 1e-12 and fits(tuple(n[i]))]
        if not good:
            raise RecipeError(f"scatter on {next(flat([on])).name}: no face there for faces={faces}")
        out, places = [], []
        for _ in range(count * 60):
            if len(out) == count:
                break
            i = rnd.choices(good, area[good])[0]
            u, v = rnd.random(), rnd.random()
            if u + v > 1:
                u, v = 1 - u, 1 - v
            p = Vector(t[i, 0] + u * (t[i, 1] - t[i, 0]) + v * (t[i, 2] - t[i, 0]))
            if any((p - q).length < gap for q in places):
                continue
            places.append(p)
            way = Vector((0, 0, 1)) if upright else Vector(n[i])
            s = solid.copy().scale(rnd.uniform(*size)).rot(z=rnd.uniform(0, 360))
            s.me.transform(Matrix.Translation(p - way * sink) @ Vector((0, 0, 1)).rotation_difference(way).to_matrix().to_4x4())
            out.append(s)
        if len(out) < count:
            raise RecipeError(f"scatter: only {len(out)} of {count} {solid.name} fit {gap} m apart")
        return out

    def drop(self, *solids, on=(), clip=None, bounce=.2, friction=.6, density=1000.0, floor=0.0, gravity=9.81, seconds=12.0, parameter=None):
        """Lets solids fall, hit, bounce, stack and roll, from where they were put (up to 200, apart from each other). on: the solids that stand still and hold them, a bowl
        or a shelf; floor: the height of the ground, None without one. bounce, friction: 0 to 1; density: kg per cubic metre; seconds: about how long it may last; `throw` on a solid makes it different.
        A solid falls as if it were wrapped tight: a hollow one is closed. They come back in the same order, lying where they ended.
        clip="fall": they stay where they are and the game plays the fall. It comes back as [(solid, bone), ...]: give each its `part` and its `hull` with that bone.
        The clip starts when the parameter b_fall turns true, and all is whole again when it turns false; parameter= gives another name."""
        solids, on = list(flat(solids)), list(flat([on]))
        carried = [list(flat([(s.ways or {}).get("carries", ())])) for s in solids]
        if len(solids) > MANY:
            raise RecipeError(f"drop: {len(solids)} solids, {MANY} at most")
        for s in [*solids, *flat(carried)]:
            if s.source is not None and not clip:
                raise RecipeError(f"drop: {s.name} is a scan, and would lose its textures by moving: give clip=, or place it by hand")
        how = dict(speed=(0, 0, 0), spin=(0, 0, 0), bounce=bounce, friction=friction, density=density, mass=None)
        try:
            made = tumble.kept(self.falls, [dict(how, **{k: v for k, v in (s.ways or {}).items() if k != "carries"}, me=s.me) for s in solids], [(s.me, friction, bounce) for s in on], floor, gravity, seconds)
        except tumble.TumbleError as e:
            raise RecipeError(f"drop: {e}") from None
        if not clip:
            for s, more, (at, places, turns) in zip(solids, carried, made):
                for one in (s, *more):
                    one.me.transform(tumble.placed(at, places[-1], turns[-1]))
            return solids
        names = [f"{clip}_{i + 1}" for i in range(len(solids))]
        for name, (at, *_) in zip(names, made):
            self.rig.bone(name, at, apart=True)
        moves, long = tumble.movement(names, made)
        self.rig.clip(clip, long, moves, ease="linear")
        self.rig.clip(f"{clip}_undo", .1, {names[0]: [(0, (0, 0, 0)), (.1, (0, 0, 0))]})
        if not self.rig.graph:
            self.toggle(parameter or f"b_{clip}", on=clip, off=f"{clip}_undo", seconds=.02)          # a longer blend would hurry its start
        return list(zip(solids, names))

    def plant(self, height, width, kind="tree", leaf=None, colour=None, tip=None, bark="5d4f40", trunk=None, size=None, count=None, droop=None, seed=1, moss=0.0, wind=1.0, at=(0, 0, 0), rind=None):
        """A whole plant, its leaves moved by the wind of the game; it adds its parts and its collision (the foot of the trunk) by itself.
        kind: tree, fir or bush; leaf: oak, elm, beech, maple, willow, fir, pine, or a picture of forge/ref (leaves side by side, stems at the bottom, on a
        transparent background); colour, tip: the darkest and the palest leaves, those of the photo without them; trunk: its radius, in metres;
        bark: its mean colour; rind: its pattern, oak (deep cracks), beech (smooth), pine (plates) or birch (pale, with dark dashes);
        size, count: how long a sprig of leaves is, and how many; droop: how much they hang;
        wind: how easily it moves, 2 twice as much, 0 still."""
        if kind not in plant.HABITS:
            raise RecipeError(f"plant: kind is {', '.join(plant.HABITS)}, not {kind}")
        leaf = leaf or ("fir" if kind == "fir" else "beech")
        leaf = plant.OLD.get(leaf, leaf)
        own = Path(leaf).suffix != ""
        if not own and leaf not in plant.LEAVES:
            raise RecipeError(f"plant: leaf is {', '.join(plant.LEAVES)}, or a .png of forge/ref, not {leaf}")
        photo, leaf = Path(self.folder) / leaf if own else Path(__file__).parent / "leaves" / f"{plant.LEAVES[leaf][0]}.png", "beech" if own else leaf
        if not photo.exists():
            raise RecipeError(f"plant: no picture {photo.name} in {photo.parent}")
        rind = rind or ("pine" if leaf in plant.NEEDLES else "oak")
        if rind not in plant.RINDS:
            raise RecipeError(f"plant: rind is {', '.join(plant.RINDS)}, not {rind}")
        if self.leaves:
            raise RecipeError("one plant per model: strew several models with the scatter of a scene")
        trunk = trunk or (.022 * height + .01 if kind != "bush" else .018 + .008 * height)
        size = size or (min(.75, .10 + .065 * height) if kind != "bush" else min(.42, .10 + .16 * height))
        count = count or max(60, min(2500, round({"bush": 3.0, "tree": 3.4, "fir": 4.6}[kind] * math.pi * width * height / size ** 2)))
        made, cards = plant.fitted(kind, height, width, trunk, dict(kind=leaf, size=size, count=count, droop=droop if droop is not None else .10 if kind == "fir" else .22), seed)
        points, faces, uv, around, tints = plant.wood(made)
        off = np.array(at, float)
        s = object.__new__(Solid)
        s.name, s.me = "wood", bpy.data.meshes.new("wood")
        s.me.from_pydata((points + off).tolist(), [], faces)
        s.me.attributes.new("wind", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", tints.astype(np.float32).ravel())
        s.me.uv_layers.new(name=photo_module.OWN).data.foreach_set("uv", around.astype(np.float32).ravel())
        s.me.attributes.new("strip", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", np.c_[uv, uv[:, 0] * 0].astype(np.float32).ravel())
        dye = tuple(np.array(plant.lin(bark)) / plant.RINDS[rind])
        self.part(s, "bark", dye, wear=0, dirt=.35, moss=moss, name="wood", on="ground", smooth=60, photo=Path(__file__).parent / "leaves" / f"bark_{rind}.jpg")
        self.parts[-1]["sways"] = True
        for k in ("points", "roots"):
            cards[k] = cards[k] + off
        im = bpy.data.images.load(str(photo), check_existing=False)
        strip = np.empty(len(im.pixels), np.float32)
        im.pixels.foreach_get(strip)
        strip = strip.reshape(im.size[1], im.size[0], -1)
        bpy.data.images.remove(im)
        try:
            maps, mean = plant.picture(leaf, strip, colour, tip, size, seed)
        except ValueError as e:
            raise RecipeError(f"plant: {photo.name}: {e}")
        self.leaves = dict(cards, maps=maps, mean=mean, height=height, wind=wind)
        self.hull(self.cyl(trunk * (1.25 if kind != "bush" else 1.6), min(height * (.45 if kind != "bush" else .30), 3.0), at=at, segs=8))
        return s

    def grown(self, file, height, piece=None, count=1, wide=0.0, tris=None, colour=None, wind=1.0, seed=1):
        """A small plant that was photographed (a fern, grass, a nettle; `fetch` brings them), with its own shape and pictures, moved by the wind of the game.
        file: in forge/ref; height: metres; piece: a part of the name of those wanted, when the file holds several side by side;
        count, wide: so many of them, turned and mixed, over a tuft so many metres wide; tris: no more than that in all; colour: what its mean colour becomes. One walks through it."""
        if self.leaves:
            raise RecipeError("one plant per model: strew several models with the scatter or the wood of a scene")
        new = self._opened(file, "grown")
        kept = self._pieces(new, file, piece)
        shader = next((b for o in kept for b in scan.shaders(o.data)), None)
        if not shader:
            raise RecipeError(f"grown {file}: it has no material")
        if len({m.name for o in kept for m in o.data.materials}) > 1:
            raise RecipeError(f"grown {file}: its pieces wear several materials; choose one with piece=: {', '.join(sorted(o.name for o in kept))}")
        total = sum(len(p.vertices) - 2 for i in range(count) for p in kept[i % len(kept)].data.polygons)
        if tris and total > tris:
            for o in kept:
                m = o.modifiers.new("less", "DECIMATE")
                m.ratio = tris / total
                o.data = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        each = [plant.surface(o.data, np.array(o.matrix_world)) for o in kept]
        ink, lean = (next(iter(scan.behind(shader.inputs[w])), None) for w in ("Base Color", "Normal"))
        shade = next((im for im in scan.behind(shader.inputs["Roughness"])), None)            # occlusion, roughness and metal share a picture in a .gltf
        if not ink:
            raise RecipeError(f"grown {file}: it has no colour picture")
        maps, mean = plant.worn(*(im and photo_module.values(im) for im in (ink, lean, shade)), colour)
        for o in new:
            bpy.data.objects.remove(o)
        cards = plant.tuft(each, height, count, wide, seed)
        foot = self.cyl(.008, .015, at=(0, 0, -.02), segs=5)                                  # a model needs a solid of its own: this one stays under the ground
        for name, tint in (("grain", 0.0), ("wind", 0.0)):
            foot.me.attributes.new(name, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.full(len(foot.me.vertices) * 3, tint, np.float32))
        self.part(foot, "bark", "5d4f40", name="foot", on="ground")
        self.parts[-1]["sways"] = True
        self.leaves = dict(cards, maps=maps, mean=mean, height=height, wind=wind, grown=True)        # its leaves may be loose: it is a photograph, `look` lets them be
        self.hull(self.cyl(.02, max(.05, min(.2, height * .3)), segs=5))
        return foot

    # ---- checks, for `assert f.clearance(lid, box) >= .002, "the lid needs room"`: the recipe stops with that message
    def clearance(self, a, b):
        """The gap between two solids (or lists of them) in metres, exact; 0 when they touch, cross, or one is inside the other."""
        return gaps.clearance(triangles(a), triangles(b))

    def connected(self, *solids):
        """Do they all hold together, 1 mm apart at most?"""
        left = [triangles(s) for s in flat(solids)]
        edge = [left.pop()]
        while edge and left:
            a = edge.pop()
            near = [gaps.clearance(a, b) <= .001 for b in left]
            edge += [b for b, n in zip(left, near) if n]
            left = [b for b, n in zip(left, near) if not n]
        return not left

    def grounded(self, *solids, z=0.0):
        """Is the lowest point at height z, to the millimetre?"""
        return abs(float(triangles(solids)[:, :, 2].min()) - z) <= .001

    def onto(self, solid, start, way):
        """Where a line from `start` first meets a solid: to put an eye on a head, hair on a back."""
        points = np.empty(len(solid.me.vertices) * 3, "f")
        solid.me.vertices.foreach_get("co", points)
        if getattr(solid, "_seen", None) != points.tobytes():    # the tree is kept for as long as the solid does not move
            solid._seen, solid._tree = points.tobytes(), blend.tree(solid.me)
        hit = solid._tree.ray_cast(Vector(start), Vector(way).normalized())[0]
        if hit is None:
            raise RecipeError(f"onto {solid.name}: nothing from {tuple(start)} towards {tuple(way)}")
        return tuple(hit)

    def swing_clear(self, a, b, origin=(0, 0, 0), axis="z", deg=90, steps=24):
        """The least gap between a and b while a turns round an axis through origin; 0 if it hits. Its start counts too."""
        t, rest, c = triangles(a), triangles(b), np.array(origin, float)
        least = np.inf
        for i in range(steps + 1):
            q = np.array(Matrix.Rotation(math.radians(deg * i / steps), 3, axis.upper()))
            least = min(least, gaps.clearance((t - c) @ q.T + c, rest))
            if not least:
                break
        return float(least)

    def slide_clear(self, a, b, way=(1, 0, 0), dist=1.0, steps=24):
        """The least gap between a and b while a moves `dist` metres along a way; 0 if it hits. Its start counts too."""
        t, rest, w = triangles(a), triangles(b), np.array(Vector(way).normalized())
        least = np.inf
        for i in range(steps + 1):
            least = min(least, gaps.clearance(t + w * dist * i / steps, rest))
            if not least:
                break
        return float(least)

    # ---- the model
    def part(self, solids, look, colour=None, wear=.5, dirt=.5, rust=0.0, smooth=35, name=None, on=None, bone="root", soft=0.0, follow=None, views=None, glow=None, moss=0.0, dust=0.0, photo=None, tile=None, chips=0.0):
        """Adds solids to the model. look: a material of looks.py; colour: "4a5238"; wear, dirt, rust: 0 to 1.
        moss, dust: 0 to 1, on what faces the sky. glow: how brightly it shines, .5 a dial, 1.5 a screen, 4 a bulb (what the look "light" has by itself).
        The looks glass and frosted are seen through: give a pane or a bottle as one closed solid, not a hollow one.
        chips: 0 to 1, edges really broken, for concrete and wood: see `chip`. Nothing by itself; it takes more triangles.
        on: the name of the part it is attached to (or several, or "ground"): checked to the millimetre.
        bone: the one that carries it, or a list, and then it bends between them, over about `soft` metres.
        follow: the name of a part added before, a skin that bends: this one moves as if it grew on it (hair, an ear).
        views: for the look "picture", what paints it: see `view`.
        photo: a png or jpg of `ref/` that gives the colour (times `colour`, if you say one); the look still says how it shines, wears and rusts. tile: metres across one
        copy, repeated on every side; "stone", "leather", "brushed" (metal) and "wood" (its grain along each board) come with Forge: `colour` is then their mean; without it, the picture goes where `plane`, `sheet` or `mesh` laid it. What is transparent in a png is a hole: fence, lace, leaves."""
        photo = photo or ("leather" if look == "leather" else None)
        worn = self._photo(photo, tile, look, colour, name) if photo else None
        if (look == "picture") != bool(views):
            raise RecipeError(f"{name or 'part'}: the look picture and views= go together")
        if follow is not None:
            grown = next((p for p in self.parts if p["name"] == follow), None)
            if not grown:
                raise RecipeError(f"{name or 'part'} follows {follow}: no such part yet")
            bone = grown["bone"]
        bone = bone if isinstance(bone, str) else tuple(bone)
        for b in (bone,) if isinstance(bone, str) else bone:
            self.rig.index(b)
        on = (on,) if isinstance(on, str) else tuple(on or ())
        shines = glow
        glow = (4.0 if look == "light" else 0.0) if glow is None else glow
        if glow and look in ("glass", "frosted"):
            raise RecipeError(f"{name or 'part'}: {look} cannot glow; put a part in the look \"light\" behind it")
        for s in flat([solids]):
            if (look == "scan") != (s.source is not None):
                raise RecipeError(f"part {name or s.name}: the look \"scan\" goes with f.scan(...), and only with it")
            if worn and not (worn["tile"] or worn.get("along")) and photo_module.OWN not in s.me.uv_layers:
                raise RecipeError(f"{name or s.name}: the photo needs tile=, the metres across one copy of it; only plane, sheet and mesh(uvs=) say where it goes by themselves")
            if chips:                                        # on a copy: the recipe may still use the whole one, for its collision
                s = s.copy().chip(chips, look, seed=[self.seed, len(self.parts)])
            holes = bool(worn and worn["holes"])
            if look == "scan":                               # its own holes and its own light
                own, holes = scan.shining(s.source), scan.pierced(s.source)
                if glow and not own:
                    raise RecipeError(f"{name or s.name}: nothing shines in this model; put a part in the look \"light\" behind it")
                glow = (min(8.0, 1.5 * own) if shines is None else shines) if own else 0.0
            self.parts.append(dict(solid=s, photo=worn, holes=holes, look=look, colour=colour or s.colour, wear=wear, dirt=dirt, rust=rust, smooth=smooth, name=name or s.name, on=on, bone=bone, soft=soft, follow=follow, views=views, glow=glow, moss=moss, dust=dust, sways=False))

    def _photo(self, file, tile, look, colour, name):
        if file in photo_module.SURFACES:                    # one of ours: dyed so that the colour asked is its mean
            dye = np.array(plant.lin(colour or looks.LOOKS[look][0])) / photo_module.EVEN
            tile, wood = tile or photo_module.SURFACES[file], file == "wood"
            worn = self._photo(Path(__file__).parent / "surfaces" / f"{file}.jpg", None if wood else tile, look, tuple(dye ** (.55 if look in looks.METALS else 1)), name)
            return dict(worn, along=tile if wood else None, even=True)
        path = Path(file) if Path(file).is_absolute() else Path(self.folder) / file
        if look in ("glass", "frosted", "scan", "picture"):
            raise RecipeError(f"{name or 'part'}: photo= does not go with the look {look}")
        if tile is not None and not tile > 0:
            raise RecipeError(f"{name or 'part'}: tile= is in metres, above 0")
        if not path.exists():
            raise RecipeError(f"photo {file}: no such picture in {path.parent}")
        try:
            return dict(photo_module.load(path, tile), tint=colour)
        except (ValueError, RuntimeError) as e:
            raise RecipeError(f"photo {file}: {e}") from None

    def mark(self, text=None, at=(0, 0, 0), facing="right", height=None, width=None, image=None, colour=None, wear=.5, on=None, rot=0, stencil=True, font=None, depth=.02):
        """Paints words or a picture on the model, before the wear. at: its middle, on the surface; facing: front, back, left, right or top.
        height: of a capital, or of the picture (or its width). image, font: files of `ref/` beside the recipe. on: only these parts."""
        on = (on,) if isinstance(on, str) else tuple(on or ())
        try:
            self.marks.append(marks.make(text, image, at, facing, height, width, colour, wear, on, rot, stencil, font, depth, self.folder))
        except (ValueError, RuntimeError) as e:
            raise RecipeError(f"mark {text or image!r}: {e}") from None

    def hull(self, *solids, bone="root"):
        """What stops players and bullets: the convex hull of each solid, whatever is drawn. Without any, one box round the model.
        bone: the one it moves with."""
        self.rig.index(bone)
        for s in flat(solids):
            bm = bmesh.new()
            for v in s.me.vertices:
                bm.verts.new(v.co)
            r = bmesh.ops.convex_hull(bm, input=bm.verts)
            bmesh.ops.delete(bm, geom=list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(8), verts=bm.verts, edges=bm.edges)
            bmesh.ops.triangulate(bm, faces=bm.faces)
            self.hulls.append(Solid(bm, "hull"))
            self.hull_bones.append(bone)

    def light(self, at, colour="ffc27a", radius=5.0, strength=1.0):
        """What the model throws on the things around it: a part that glows only looks bright. at: its place; radius: how far it reaches, in metres.
        It comes with NAME.prefab: put that in a scene, not the bare model."""
        self.lights.append(dict(at=tuple(at), colour=colour, radius=radius, strength=strength))

    def joint(self, name, at, way, wider=False):
        """Where this piece stops against another one of a kit (walls, floors): a plane through `at`, facing `way`, along the ground. The piece must reach it
        to the millimetre and not pass it, and its section there must be that of every other joint of the same name, in the recipes made before.
        wider: anything that fits inside its section may come against it, as a wall against a post."""
        if abs(way[2]) > 1e-6 or not any(way):
            raise RecipeError(f"joint {name}: way is along the ground, (1, 0, 0) for the front")
        self.joints.append(dict(name=name, at=[float(v) for v in at], way=[float(v) for v in way], wider=bool(wider)))

    # ---- what moves: rig.py
    def bone(self, name, at, parent="root", tip=None, apart=False, girth=0.0):
        """A bone turning about `at`, straight at rest. tip: its other end, for a part that bends. apart: moving it shows what it hid (a lid,
        a door, a drawer): the faces under it are kept, and textured as if it were open.
        girth: the thickness round it that is its own, for a trunk that legs must not pull along."""
        self.rig.bone(name, at, parent, tip, apart, girth)

    def clip(self, name, seconds, moves, loop=False, ease="smooth"):
        """A movement. moves: {bone: [(second, (degrees about x, y, z)), ...]}, or {bone: dict(rot=[...], move=[...])} with metres, or a function
        of the time from 0 to 1 giving {bone: degrees} or {bone: (degrees, metres)}. ease: smooth or linear between two keys."""
        self.rig.clip(name, seconds, moves, loop, ease)

    def play(self, clip):
        """The graph: this clip, all the time."""
        self._plays(clip)
        self.rig.graph = ("play", clip)

    def toggle(self, parameter, on, off, seconds=.15):
        """The graph: rests at the end of `off`; plays `on` when the parameter turns true, `off` when it turns false again. seconds: the blend from one to the other."""
        self._plays(on, off)
        self.rig.graph = ("toggle", parameter, on, off, seconds)

    def quadruped(self, hips, chest, neck, head, nose, tail, hind, front):
        """The bones of a four-legged animal, from its joints: beast.py. Its movements: idle, walk, run, gait, attack, death (after its parts:
        it falls on its skin); then `play`.
        Its skin: part(..., bone=animal.bones)."""
        def skin():
            return [(np.array([v.co for v in p["solid"].me.vertices]), p["bone"], p["soft"]) for p in self.parts if p["bone"] != "root" and p["follow"] is None]
        return beast.Beast(self.rig, hips, chest, neck, head, nose, tail, hind, front, skin)

    def person(self):
        """The human of s&box, to dress and to give gestures: person.py. The model is then a garment it wears, not an object."""
        if self.rig or self.parts:
            raise RecipeError("person() comes first, and goes with no other bone")
        self.wearer = person.Person(self.rig, person.game(self.game) / person.BODY)
        return self.wearer

    def held(self, kind, grip, trigger=None, left=None, muzzle=None, eject=None, sight=None, left_way=None, right_way=None, view=None, tilt=None, hold=None, kick=None):
        """An object for the hands, after all its parts: a weapon, a tool, a flask; held.py. Drawn as it is held: x forward (the barrel, the edge), z up (the handle).
        kind: pistol, smg, rifle, shotgun, melee, melee_two_handed or item. grip: for a gun, the hollow between thumb and index, at the top of the back of its handle;
        for the others, the middle of the handle, in the fist. trigger: the front of it, for the index. left: where the left hand is (under the fore-end, or a handle), False for none.
        muzzle, eject: where the flash and the cases come from. sight: the top of the rear sight, brought before the eye to aim. *_way: (way of the fingers, way from the
        little finger to the index). view, tilt: where the grip is before the eye, and how it is turned. Its movements: fire, reload, swing, use, action."""
        if self.hand or self.wearer:
            raise RecipeError("held() once, and not with person()")
        if not self.parts:
            raise RecipeError("held() comes after the parts: the fingers close on them")
        solids = [(p["bone"], pieces(p["solid"].me)) for p in self.parts]
        self.hand = held.Held(self.rig, kind, grip, person.game(self.game), solids, left, left_way, right_way, trigger, muzzle, eject, sight, view, tilt, hold, kick)
        return self.hand

    def cloth(self, *zones, cuts=(), gap=.008, thick=.003, smooth=3, tris=5000, loose=None, name="cloth"):
        """A garment cut on the body of `person`: the skin of some of its zones (torso, neck, head, arms, hands, legs, feet), held `gap` metres off.
        cuts: [(place, way)], what is past each of them goes: ((0, 0, .95), (0, 0, -1)) for a hem, or person.across(...) for a sleeve.
        loose: (x, y, z) -> metres more off the body. smooth: how much of the muscles is ironed out."""
        if not self.wearer:
            raise RecipeError(f"{name}: cloth needs person() first")
        unknown = set(zones) - set(person.ZONES)
        if unknown or not zones:
            raise RecipeError(f"{name}: zones are {', '.join(person.ZONES)}")
        points, faces = person.cloth(self.wearer, zones, cuts, gap, thick, smooth, tris, loose)
        bm = bmesh.new()
        made = [bm.verts.new(p) for p in points.tolist()]
        for q in faces:
            bm.faces.new([made[i] for i in q])
        s = Solid(bm, name)
        if s.leaks():
            raise RecipeError(f"{name}: {s.leaks()} edges stay open: a cut goes along the edge of a zone, move it a little")
        return s

    def creature(self, body, tip=None, machine=True):
        """A character that is not the s&box human, with any skeleton: creature.py. body: the place of its first bone, between the hips. machine: stiff
        parts that turn on each other (a robot), or, when False, a skin that bends (an alien). Then its bones: leg, arm, tail, wheel, piston, bone;
        its shape: part, hull; its movements: moves, or idle, walk, run, jump, attack, act, death, play."""
        return creature.Creature(self, body, tip, machine)

    def _plays(self, *clips):
        for c in clips:
            if c not in self.rig.clips:
                raise rig.RigError(f"no clip {c}: {', '.join(self.rig.clips) or 'none yet'}")
