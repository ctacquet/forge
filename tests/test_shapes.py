"""The shapes and checks of a recipe, against sizes and volumes worked out by hand. Needs Blender: `python tests/test_shapes.py` starts it."""
import json
import math
import re
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run():
    import bpy
    import numpy as np

    import blend
    import kit as K
    import pack
    import plant
    import audit
    import lod
    from sketch import SketchError

    class Shapes(unittest.TestCase):
        def setUp(self):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            self.folder = tempfile.TemporaryDirectory()
            self.addCleanup(self.folder.cleanup)
            self.f = K.Kit(1, Path(self.folder.name))

        def closed(self, s, volume, slack=.01):
            self.assertEqual(s.leaks(), 0)
            self.assertAlmostEqual(s.volume() / volume, 1, delta=slack)

        def near(self, got, want, slack=1e-5):
            for a, b in zip(got, want, strict=True):
                self.assertAlmostEqual(a, b, delta=slack)

        # ---- sculpting, cloth, chains
        def ball(self):
            return self.f.lathe([(0, 0), *((.2 * math.sin(a), .2 - .2 * math.cos(a)) for a in np.linspace(.2, math.pi - .2, 12)), (0, .4)], 24, name="ball")

        def test_sculpt_goes_where_it_is_told(self):
            whole = self.ball()
            for brush, sign in (("draw", 1), ("clay", 1), ("inflate", 1), ("ridge", 1), ("dig", -1), ("crease", -1)):
                s = self.ball().sculpt((brush, [(.2, -.05, .2), (.2, .05, .2)], .08, .02), tris=9000)
                self.assertEqual(s.leaks(), 0, brush)
                at = np.array([v.co for v in s.me.vertices])
                front = at[at[:, 0] > 0]
                here = front[np.linalg.norm(front[:, 1:] - (0, .2), axis=1).argmin()]
                self.assertAlmostEqual(here[0] - .2, sign * .02, delta=.006, msg=brush)
                self.assertAlmostEqual(at[:, 0].min(), whole.box()[0][0], 4, brush)        # the other side has not moved
            self.assertGreater(s.sculpt(("pull", (0, 0, .4), .06, (0, 0, .15)), tris=9000).box()[1][2], .53)
            lump = self.ball().sculpt(("draw", (.2, 0, .2), .08, .03), tris=9000)
            high = lump.box()[1][0]
            self.assertLess(lump.copy().sculpt(("flatten", (.23, 0, .2), .1), tris=9000).box()[1][0], high - .005)
            self.assertLess(lump.copy().sculpt(("smooth", (.23, 0, .2), .1, 1), tris=9000).box()[1][0], high - .001)

        def test_sculpt_mirror_and_budget(self):
            s = self.ball().sculpt(("pull", (0, .12, .36), .05, (0, .08, .12)), mirror="y", tris=2000)
            self.assertLessEqual(len(s.me.polygons), 2000)
            self.assertEqual(s.leaks(), 0)
            at = np.array([v.co for v in s.me.vertices])
            for side in (1, -1):
                self.assertGreater(at[at[:, 1] * side > .05][:, 2].max(), .44)

        def test_sculpt_says_what_is_wrong(self):
            for stroke, said in ((("blob", (0, 0, 0), .1), "stroke 1 .blob.: no such brush"), (("draw", (1, 0, .2), .1), "from the surface"), (("pull", (.2, 0, .2), .1), "dx, dy, dz"),
                                 (("smooth", (.2, 0, .2), .1, 3), "0 to 1"), (("draw", (0, 0), .1), "written")):
                with self.assertRaisesRegex(K.RecipeError, said):
                    self.ball().sculpt(stroke)
            with self.assertRaisesRegex(K.RecipeError, "mirror"):
                self.ball().sculpt(mirror="left")

        def test_drape_lies_on_a_box(self):
            f = self.f
            box = f.box(.4, .4, .3).bevel(.005, 1)
            d = f.drape(.8, .8, (0, 0, .33), on=box, step=.03, thick=.003, seconds=2.5, tris=2500)
            self.assertEqual(d.leaks(), 0)
            lo, hi = d.box()
            self.assertAlmostEqual(hi[2], .307, delta=.006)
            self.assertLess(lo[2], .2)                                   # its sides came down
            self.assertGreaterEqual(lo[2], -.001)
            top = blend.tree(d.me)
            for x, y in ((0, 0), (.15, .15), (.19, 0), (-.19, .1)):      # the box never shows through
                hit = top.ray_cast((x, y, 1), (0, 0, -1))[0]
                self.assertGreater(hit.z, .3)

        def test_drape_hangs_and_is_kept(self):
            f = self.f
            f.falls = Path(self.folder.name) / "falls"
            how = dict(facing="front", pin="corners", floor=None, step=.05, seconds=1)
            a = f.drape(.6, .6, (0, 0, 1), **how)
            self.assertAlmostEqual(a.box()[1][2], 1.3, delta=.01)
            self.assertEqual(len(list(f.falls.glob("cloth_*.npz"))), 1)
            with mock.patch("drape.fall", side_effect=AssertionError("worked out again")):
                self.near(f.drape(.6, .6, (0, 0, 1), **how).box()[0], a.box()[0], 1e-4)
            for bad, said in ((dict(pin="left"), "pin"), (dict(pin=[(5, 0, 0)]), "from the cloth"), (dict(facing="up"), "facing"), (dict(stiff=2), "stiff"), (dict(floor=None), "nothing stops"), (dict(step=.001), "larger step")):
                with self.assertRaisesRegex(K.RecipeError, said):
                    f.drape(.6, .6, (0, 0, 1), **bad)

        def test_drape_gathers_and_flies(self):
            f = self.f
            how = dict(floor=None, step=.04, seconds=1)
            c = f.drape(1, .8, (0, 0, 1), facing="front", pin="top", gather=.6, **how)
            self.assertEqual(c.leaks(), 0)
            self.assertAlmostEqual(c.size()[1], .6, delta=.08)
            self.assertGreater(c.size()[0], .06)                         # pleats
            pole = [(0, 0, .6 + .04 * i) for i in range(21)]
            still, blown = (f.drape(1, .8, (.5, 0, 1), facing="right", pin=pole, wind=w, **dict(how, seconds=2.5)).box() for w in ((0, 0, 0), (8, 0, 0)))
            self.assertGreater(blown[1][0], still[1][0] + .1)            # the wind holds it out from its pole
            with self.assertRaisesRegex(K.RecipeError, "gather"):
                f.drape(1, 1, (0, 0, 1), gather=.5)

        def test_hang_and_chain(self):
            f = self.f
            path = f.hang((0, 0, 1), (1, 0, 1.3), .1, points=200)
            self.near(path[0], (0, 0, 1))
            self.near(path[-1], (1, 0, 1.3))
            self.assertAlmostEqual(sum(math.dist(a, b) for a, b in zip(path, path[1:])), 1.1 * math.hypot(1, .3), 3)
            self.assertLess(min(p[2] for p in path), 1)
            for way in (path, [(0, 0, 1), (0, 0, .5)]):
                links = f.chain(way, .04, .004)
                self.assertEqual(sum(s.leaks() for s in links), 0)
                self.assertTrue(all(s.volume() > 0 for s in links))
                self.assertGreater(min(f.clearance(a, b) for a, b in zip(links, links[1:])), 0)        # none goes through the next
                self.assertLess(max(f.clearance(a, b) for a, b in zip(links, links[1:])), .001)        # and each holds the next, for the checks
            for a, b, slack in (((0, 0, 0), (0, 0, 1), .1), ((0, 0, 0), (1, 0, 0), 0)):
                with self.assertRaisesRegex(K.RecipeError, "hang"):
                    f.hang(a, b, slack)
            with self.assertRaisesRegex(K.RecipeError, "no room"):
                f.chain(path, .02, .003)

        # ---- sketches
        def test_sketch_area(self):
            f = self.f
            plate = f.rect2d(6, 4).fillet(.5, 16).cut(f.circle2d(1, segs=64), f.rect2d(1, 1, at=(2, 0)))
            self.assertAlmostEqual(plate.area(), 24 - (4 - math.pi) * .25 - math.pi - 1, delta=.01)
            self.assertEqual(len(plate.loops), 3)
            for plane, size in (("xy", (6, 4, .5)), ("xz", (6, .5, 4)), ("yz", (.5, 6, 4))):
                s = f.outline(plate, .5, plane=plane)
                self.closed(s, plate.area() * .5, 1e-3)
                self.near(s.size(), size)

        def test_sketch_together(self):
            f = self.f
            a = f.rect2d(2, 2)
            self.assertAlmostEqual(a.copy().add(f.rect2d(2, 2, at=(1, 1))).area(), 7, 4)
            self.assertAlmostEqual(a.copy().intersect(f.rect2d(2, 2, at=(1, 1))).area(), 1, 4)
            self.assertAlmostEqual(a.copy().add(f.rect2d(2, 2, at=(2, 0))).area(), 8, 4)       # a whole side in common
            self.assertAlmostEqual(a.area(), 4, 6)
            for bad in (lambda: a.copy().cut(f.rect2d(3, 3)), lambda: a.copy().add(f.rect2d(2, 2, at=(2, 2))), lambda: f.poly2d((0, 0), (1, 0), (2, 0))):
                with self.assertRaises(SketchError):
                    bad()

        def test_sketch_offset_and_corners(self):
            f = self.f
            ring = f.rect2d(4, 4).cut(f.rect2d(2, 2))
            self.assertAlmostEqual(ring.copy().offset(.5).area(), 25 - 1, 4)
            self.assertAlmostEqual(ring.copy().offset(-.25).area(), 3.5 ** 2 - 2.5 ** 2, 4)
            self.assertAlmostEqual(ring.copy().offset(1.2).area(), 6.4 ** 2, 3)                # the hole closes
            with self.assertRaises(SketchError):
                f.rect2d(1, 1).offset(-.6)
            self.assertAlmostEqual(f.rect2d(2, 2).chamfer(.5).area(), 3.5, 5)
            corner = f.poly2d((0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)).fillet(.2, 12)   # five round out, one rounds in
            self.assertAlmostEqual(corner.area(), 3 - 4 * (1 - math.pi / 4) * .04, delta=.001)
            self.assertAlmostEqual(f.slot2d(3, 1, segs=64).area(), 2 + math.pi / 4, delta=.01)

        # ---- smooth
        def test_smooth_add(self):
            """A post on a plate: the round adds what is under a quarter circle turned about the post, and nothing elsewhere."""
            f = self.f
            plate, post = f.box(1, 1, .2), f.cyl(.15, .5, at=(0, 0, .15), segs=64)
            hard = plate.copy().add(post).volume()
            s = plate.copy().smooth_add(post, r=.1, tris=4000)
            round_ = 2 * math.pi * (.15 * .1 ** 2 * (1 - math.pi / 4) + .1 ** 3 * (5 / 6 - math.pi / 4))
            self.assertEqual(s.leaks(), 0)
            self.assertAlmostEqual(s.volume() - hard, round_, delta=round_ * .12)
            self.near(s.size(), (1, 1, .65), .003)
            self.assertAlmostEqual(plate.volume(), .2, 5)

        def test_smooth_cut_and_intersect(self):
            f = self.f
            hard = f.box(1, 1, .4).cut(f.cyl(.2, 1, at=(0, 0, -.2), segs=64)).volume()
            s = f.box(1, 1, .4).smooth_cut(f.cyl(.2, 1, at=(0, 0, -.2), segs=64), r=.08, tris=4000)
            self.assertEqual(s.leaks(), 0)
            self.assertTrue(.93 * hard < s.volume() < .995 * hard, (s.volume(), hard))
            s = f.box(1, 1, 1).smooth_intersect(f.box(1, 2, 2, at=(.5, 0, -.5)), r=.1)
            self.assertEqual(s.leaks(), 0)
            self.near(s.size(), (.5, 1, 1), .01)

        def test_smooth_refuses(self):
            with self.assertRaises(K.RecipeError):
                self.f.box(1, 1, 1).smooth_add(self.f.box(1, 1, 1), r=0)

        # ---- broken edges
        def test_chips(self):
            f = self.f
            whole = f.box(.8, .4, .5)
            for much, look in ((.3, "concrete"), (.6, "concrete"), (1, "concrete"), (.6, "wood")):
                s = whole.copy().chip(much, look)
                self.assertEqual(s.leaks(), 0)
                self.near(s.size(), whole.size(), 1e-3)                      # the flats stay where they are
                self.assertTrue(.93 < s.volume() / whole.volume() < .999, (much, look, s.volume() / whole.volume()))
                for v in s.me.vertices:                                      # and nothing sticks out
                    self.assertTrue(abs(v.co.x) < .4001 and abs(v.co.y) < .2001 and -1e-4 < v.co.z < .5001, v.co)
            little, much = (whole.copy().chip(k).volume() for k in (.2, .9))
            self.assertLess(much, little)
            one, same, other = (whole.copy().chip(.6, seed=k).volume() for k in (1, 1, 2))
            self.assertEqual(one, same)
            self.assertNotEqual(one, other)

        def test_chips_of_a_turned_board(self):
            """The same board, laid along x or turned: a plate keeps its two faces, however it lies."""
            f = self.f
            for turn in (0, 37):
                s = f.box(1.2, .12, .024).rot(0, 20, turn).chip(.7, "wood")
                self.assertEqual(s.leaks(), 0)
                s.rot(0, 0, -turn).rot(0, -20, 0)
                self.near(s.size(), (1.2, .12, .024), 1.5e-3)
                self.assertGreater(s.volume(), .9 * 1.2 * .12 * .024)

        def test_chips_only_when_asked(self):
            f = self.f
            s = f.box(.3, .3, .3)
            f.part(s, "concrete")
            self.assertIs(f.parts[-1]["solid"], s)
            f.part(s, "concrete", chips=.6)
            self.assertIsNot(f.parts[-1]["solid"], s)
            self.assertAlmostEqual(s.volume(), .027, 6)                      # the recipe's own solid is still whole
            self.assertLess(f.parts[-1]["solid"].volume(), .0269)
            self.assertIs(f.box(1, 1, 1).chip(0).__class__, K.Solid)
            for bad in (lambda: f.part(s, "steel", chips=.5), lambda: s.chip(1.5), lambda: s.chip(.5, size=.2)):
                with self.assertRaises(K.RecipeError):
                    bad()

        # ---- cuts at once
        def test_many_cuts(self):
            f = self.f
            holes = [f.box(.05, .05, .3, at=(-1.9 + .2 * i, -.9 + .24 * j, -.1)) for i in range(20) for j in range(8)]
            self.closed(f.box(4, 2, .1).cut(holes), .8 - 160 * .05 ** 2 * .1, 1e-4)
            pins = [f.box(.05, .05, .3, at=(-1.9 + .2 * i, 0, .05)) for i in range(20)]
            self.closed(f.box(4, 2, .1).add(pins), .8 + 20 * .05 ** 2 * .25, 1e-4)

        def test_a_miss_among_many_is_named(self):
            f = self.f
            holes = [f.box(.05, .05, .3, at=(x, 0, -.1), name="hole") for x in (-1, 0, 1)]
            for miss in ((0, 0, 5), (0, .6, .1), (0, .5, 0)):                                    # far, on top, and against the side
                with self.assertRaisesRegex(K.RecipeError, "cut by lost removes nothing"):
                    f.box(4, 1, .1).cut(holes, f.box(.2, .2, .1, at=miss, name="lost").move(0, .1 if miss[1] == .5 else 0))

        def test_a_fine_cut_is_not_a_miss(self):
            f = self.f
            slot = f.cyl(.002, .001).cut(f.box(.0012, .0002, .001, at=(0, 0, .00075)))              # of a small screw: .06 cubic millimetre
            self.assertAlmostEqual(f.cyl(.002, .001).volume() - slot.volume(), 6e-11, delta=5e-12)
            self.assertEqual(slot.leaks(), 0)
            with self.assertRaisesRegex(K.RecipeError, "removes nothing"):
                f.box(.03, .02, .01).cut(f.cyl(.0003, .001, at=(0, 0, .02)))

        def test_cuts_over_one_another(self):
            f = self.f
            self.closed(f.box(1, 1, 1).cut([f.box(.4, 2, .2, at=(x, 0, .9)) for x in (-.2, 0, .2)]), 1 - .8 * .1, 1e-4)

        # ---- other shapes
        def test_sweep(self):
            f = self.f
            bar = f.rect2d(.1, .2)
            self.closed(f.sweep(bar, [(0, 0, 0), (1, 0, 0), (1, 1, 0)]), .02 * 2, 1e-4)          # a mitre keeps the length of the middle
            s = f.sweep(bar, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], closed=True)
            self.closed(s, .02 * 4, 1e-4)
            self.near(s.size(), (1.1, 1.1, .2))
            s = f.sweep(bar, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], bend=.2, closed=True)
            self.closed(s, .02 * (4 - 8 * .2 + 2 * math.pi * .2), .01)
            self.near(f.sweep(f.rect2d(.1, .2, at=(0, .1)), [(0, 0, 0), (1, 0, 0)]).box()[0], (0, -.05, 0))      # y of the sketch is up
            s = f.sweep(bar, [(math.cos(a), math.sin(a), .3 * math.sin(2 * a)) for a in (math.pi * i / 16 for i in range(32))], closed=True)
            self.assertEqual(s.leaks(), 0)
            with self.assertRaises(K.RecipeError):
                f.sweep(bar, [(0, 0, 0), (0, 0, 1)])

        def test_round_ends(self):
            f = self.f
            s = f.tube([(0, 0, 0), (1, 0, 0)], .1, 32, cap="round")
            self.closed(s, math.pi * .01 + 4 / 3 * math.pi * .001, .03)
            self.near(s.size(), (1.2, .2, .2), .002)

        def test_shear_and_noise(self):
            f = self.f
            s = f.box(1, 1, 1).shear(45)
            self.closed(s, 1, 1e-4)
            self.near(s.size(), (2, 1, 1))
            a, b, c = (f.box(1, 1, 1).grid(.1).noise(.02, .3, seed=n) for n in (1, 1, 2))
            self.assertEqual((a.leaks(), a.volume()), (0, b.volume()))
            self.assertNotEqual(a.volume(), c.volume())
            self.assertTrue(1 < a.size()[0] < 1.0401 or .9599 < a.size()[0] < 1)

        def test_scatter(self):
            f = self.f
            table = f.box(1, 1, .5)
            got = f.scatter(f.box(.02, .02, .02, name="nut"), table, 40, gap=.05, seed=3)
            self.assertEqual(len(got), 40)
            for s in got:
                self.assertAlmostEqual(s.box()[0][2], .5, 5)
            self.assertTrue(all(abs(s.box()[0][2] - .5) > 1e-3 for s in f.scatter(f.box(.02, .02, .02), table, 9, faces="sides")))
            with self.assertRaisesRegex(K.RecipeError, "of 40 nut fit"):
                f.scatter(f.box(.02, .02, .02, name="nut"), table, 40, gap=.5)

        # ---- checks
        def test_clearance(self):
            f = self.f
            self.assertAlmostEqual(f.clearance(f.box(1, 1, 1), f.box(1, 1, 1, at=(1.25, 0, 0))), .25, 5)
            self.assertAlmostEqual(f.clearance(f.box(4, .1, .1), f.box(.1, 4, .1, at=(0, 0, .3))), .2, 5)      # bars that cross: no corner is near
            self.assertEqual(f.clearance(f.box(1, 1, 1), f.box(.1, .1, .1, at=(0, 0, .4))), 0)                 # inside
            self.assertEqual(f.clearance(f.box(4, .1, .1), f.box(.1, 4, .1)), 0)
            self.assertAlmostEqual(f.clearance(f.box(1, 1, 1), [f.box(1, 1, 1, at=(9, 0, 0)), f.box(1, 1, 1, at=(3, 0, 0))]), 2, 5)

        def test_holds_and_moves(self):
            f = self.f
            a, b, c = f.box(1, 1, 1), f.box(1, 1, 1, at=(1.0005, 0, 0)), f.box(1, 1, 1, at=(2.01, 0, 0))
            self.assertTrue(f.connected(a, b))
            self.assertFalse(f.connected(a, b, c))
            self.assertTrue(f.grounded(a, b) and not f.grounded(a.copy().move(z=.01)))
            hand, post = f.box(1, .1, .1, at=(.5, 0, 0)), f.box(.1, .1, 1, at=(0, .8, 0))
            self.assertEqual(f.swing_clear(hand, post, deg=90), 0)
            self.assertAlmostEqual(f.swing_clear(hand, post, deg=-90), f.clearance(hand, post), 5)
            self.assertEqual(f.slide_clear(a, f.box(.1, .1, .1, at=(2, 0, 0)), dist=2), 0)
            self.assertAlmostEqual(f.slide_clear(a, f.box(.1, .1, .1, at=(2, 0, 0)), dist=1), .45, 5)

        # ---- files
        def test_load(self):
            f, folder = self.f, Path(self.folder.name)
            m = bpy.data.materials.new("red")
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 0, 0, 1)
            for name, x in (("near", 0), ("far", 3)):
                me = f.box(1, 2, 3, at=(x, 0, 0)).me
                me.materials.append(m)
                K.link(me, name)
            bpy.ops.export_scene.gltf(filepath=str(folder / "two.glb"))
            bpy.ops.wm.stl_export(filepath=str(folder / "two.stl"))
            bpy.ops.wm.obj_export(filepath=str(folder / "two.obj"))
            for o in list(bpy.data.objects):
                bpy.data.objects.remove(o)
            for name in ("two.glb", "two.stl", "two.obj"):
                s = f.load(name)
                self.closed(s, 12, 1e-4)
                self.near(s.size(), (4, 2, 3), 1e-4)
            one = f.load("two.glb", part="far", scale=.5)
            self.near(one.box()[0], (1.25, -.5, 0), 1e-4)
            self.assertEqual((one.colour, len(bpy.data.objects)), ("ff0000", 0))
            f.part(one, "paint")
            self.assertEqual(f.parts[0]["colour"], "ff0000")
            for bad, said in ((dict(file="two.glb", part="lid"), "far, near"), (dict(file="none.glb"), "no such file"), (dict(file="two.step"), "only")):
                with self.assertRaisesRegex(K.RecipeError, said):
                    f.load(**bad)

        def test_scan(self):
            """A fine ball, half red and half green, in two objects with a crumb beside it: light, at its size, its colours at the right place."""
            import bmesh

            import pack
            f, folder = self.f, Path(self.folder.name)
            for name, rgb, way in (("red", (1, 0, 0, 1), 1), ("green", (0, 1, 0, 1), -1)):
                m = bpy.data.materials.new(name)
                m.use_nodes = True
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgb
                m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = float(way == 1)
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=64, radius=1)
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(way, 0, 0), clear_inner=True)
                if way == 1:
                    bmesh.ops.create_cube(bm, size=.01)
                me = bpy.data.meshes.new(name)
                bm.to_mesh(me)
                bm.free()
                me.materials.append(m)
                K.link(me, name)
            bpy.ops.export_scene.gltf(filepath=str(folder / "ball.glb"))
            for o in list(bpy.data.objects):
                bpy.data.objects.remove(o)
            s = f.scan("ball.glb", 3, tris=600, at=(5, 0, 1))
            self.near(s.box()[0], (3.5, -1.5, 1), .03)
            self.near(s.box()[1], (6.5, 1.5, 4), .03)
            self.assertEqual((s.leaks(), len(bpy.data.objects)), (0, 0))
            self.assertLessEqual(len(K.triangles(s)), 600)
            self.near(f.scan("ball.glb", (1, 2, 4), tris=600).size(), (1, 2, 4), .05)
            with self.assertRaisesRegex(K.RecipeError, "goes with"):
                f.part(s, "paint")
            f.part(s, "scan")
            f.part(f.box(1, 1, 1, at=(5, 0, 0)), "wood")
            ob, materials = pack.assemble(f, "ball", .01, True)
            pack.unwrap(ob, 256)
            pack.bake(ob, materials, folder, "ball", 256, ["color", "normal", "metal"])
            import numpy as np
            pixels = {w: np.array(bpy.data.images.load(str(folder / f"ball_{w}.png")).pixels).reshape(256, 256, 4) for w in ("color", "normal", "metal")}
            seen = 0
            for p in ob.data.polygons:
                if p.center.z > 1.2 and abs(p.center.x - 5) > .3:
                    u, v = sum((ob.data.uv_layers["UVMap"].data[i].uv for i in p.loop_indices), ob.data.uv_layers["UVMap"].data[0].uv * 0) / 3
                    at, front = (int(v * 256), int(u * 256)), p.center.x > 5
                    seen += 1
                    self.near(pixels["color"][at][:3], (front, not front, 0), .1)
                    self.near(pixels["metal"][at][:1], (front,), .1)
                    self.assertGreater(pixels["normal"][at][2], .8)              # close to its own surface everywhere, none turned over
            self.assertGreater(seen, 200)
            f.parts[0]["solid"].move(x=2)
            with self.assertRaisesRegex(K.RecipeError, "moved or bent"):
                pack.assemble(f, "ball", .01, False)

        def test_scan_calm(self):
            """A ball covered with fine spikes: reduced as it is it keeps them; calmed, it is one smooth closed skin of the same size."""
            import bmesh
            f, folder = self.f, Path(self.folder.name)
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=1)
            for i, v in enumerate(bm.verts):
                if i % 7 == 0:
                    v.co *= 1.06
            me = bpy.data.meshes.new("spiky")
            bm.to_mesh(me)
            bm.free()
            K.link(me, "spiky")
            bpy.ops.export_scene.gltf(filepath=str(folder / "spiky.glb"))
            for o in list(bpy.data.objects):
                bpy.data.objects.remove(o)

            def rough(s):
                c = sum((v.co for v in s.me.vertices), s.me.vertices[0].co * 0) / len(s.me.vertices)
                far = [(v.co - c).length for v in s.me.vertices]
                return max(far) - min(far)
            raw, calm = f.scan("spiky.glb", 2, tris=3000), f.scan("spiky.glb", 2, tris=3000, calm=.08)
            self.assertLess(rough(calm), rough(raw) * .6)
            self.assertLessEqual(len(K.triangles(calm)), 3000)
            self.assertEqual((calm.leaks(), len(bpy.data.objects)), (0, 0))
            self.near(calm.size(), (2, 2, 2), .12)

        def test_scan_beside_another_surface(self):
            """A green ball under a red cap that floats close above it: each keeps its own colour, and a very coarse shape has no black spot."""
            import bmesh
            import numpy as np

            import pack
            f, folder = self.f, Path(self.folder.name)
            for name, rgb, radius in (("ball", (0, 1, 0, 1), 1), ("cap", (1, 0, 0, 1), 1.03)):
                m = bpy.data.materials.new(name)
                m.use_nodes = True
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgb
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=64, radius=radius)
                if name == "cap":
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, .7), plane_no=(0, 0, 1), clear_inner=True)
                me = bpy.data.meshes.new(name)
                bm.to_mesh(me)
                bm.free()
                me.materials.append(m)
                K.link(me, name)
            bpy.ops.export_scene.gltf(filepath=str(folder / "capped.glb"))
            for tris in (4000, 400):
                for o in list(bpy.data.objects):
                    bpy.data.objects.remove(o)
                f.parts.clear()
                f.part(f.scan("capped.glb", (2, 2, 2.03), tris=tris), "scan")
                ob, materials = pack.assemble(f, "capped", .01, True)
                pack.unwrap(ob, 256)
                pack.bake(ob, materials, folder, f"capped{tris}", 256, ["color"])
                got = np.array(bpy.data.images.load(str(folder / f"capped{tris}_color.png")).pixels).reshape(256, 256, 4)
                under = 0
                for p in ob.data.polygons:
                    uv = [ob.data.uv_layers["UVMap"].data[i].uv for i in p.loop_indices]
                    red, green = got[int(sum(q[1] for q in uv) / 3 * 256), int(sum(q[0] for q in uv) / 3 * 256)][:2]
                    self.assertGreater(red + green, .8)
                    high, away = p.center.z - 1, (p.center - type(p.center)((0, 0, 1))).length
                    if tris == 4000 and high > .75 and away < 1.01:
                        under += 1
                        self.near((red, green), (0, 1), .1)
                self.assertTrue(under > 50 or tris != 4000)

        def test_a_piece_folded_on_itself_is_laid_flat(self):
            import numpy as np
            import unfold
            me = bpy.data.meshes.new("strip")            # a band of eight triangles whose second half comes back over the first
            across = [0, 1, 2, 1.2, .2]
            me.from_pydata([(i, y, 0) for i in range(5) for y in (0, 1)], [], [f for i in range(0, 8, 2) for f in ((i, i + 2, i + 1), (i + 1, i + 2, i + 3))])
            me.uv_layers.new(name="UVMap")
            for loop, d in zip(me.loops, me.uv_layers[0].data):
                d.uv = across[loop.vertex_index // 2], loop.vertex_index % 2

            def laid():
                uv = np.empty(len(me.loops) * 2)
                me.uv_layers[0].data.foreach_get("uv", uv)
                return uv.reshape(-1, 3, 2)
            self.assertGreater(len(unfold.crossing(laid())), 0)
            self.assertEqual(unfold.apart(me), 4)
            self.assertEqual(len(unfold.crossing(laid())), 0)
            self.assertEqual(unfold.apart(me), 0)

        def test_repair(self):
            import bmesh
            s = self.f.box(1, 1, 1)
            bm = s.bm()
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[0]], context="FACES")
            s._set(bm)
            self.assertGreater(s.leaks(), 0)
            self.closed(s.repair(), 1, 1e-5)

        def test_collision_of_what_moves(self):
            """One closed piece per hull, in inches and at its place in the model: s&box makes a shape of each."""
            import pack
            self.f.bone("lid", (0, 0, .5))
            self.f.hull(self.f.box(1, 2, .1), self.f.box(1, 2, .1, at=(0, 0, .2)))
            self.f.hull(self.f.box(.5, .5, .1, at=(1, 0, .5)), bone="lid")
            said = pack.solid_text(self.f, "k", "lid")
            v = [[float(x) for x in line.split()[1:]] for line in said.splitlines() if line.startswith("v ")]
            self.near([max(p[2] for p in v), min(p[1] for p in v)], (1.25 * 39.37, .5 * 39.37), 1e-3)       # written y, z, x
            self.assertEqual(pack.solid_text(self.f, "k", "root").count("\nv "), 16)
            made = pack.blocks("rigged.vmdl", key="k", folder="f", surface="wood", hair_mesh="", hair_material="", hair_shown="", lods="", each=[dict(bone="lid")])
            for words in ('"PhysicsHullFile"', '"HullPerElement"', 'import_scale = 1.0'):       # ModelPhysics leaves out a PhysicsMeshFile
                self.assertIn(words, made[made.index("PhysicsShapeList"):])

        def test_dressed(self):
            """On a stand-in for the human of s&box: its bones are read back, a garment is closed and off the skin, a hand goes where it is told."""
            sys.path.insert(0, str(ROOT / "tests"))
            import dummy
            import numpy as np
            import person
            body = Path(self.folder.name) / person.BODY
            body.parent.mkdir(parents=True)
            said = dummy.write(body)
            f = K.Kit(1, Path(self.folder.name), self.folder.name)
            him = f.person()
            for name, _, at in said:
                self.near(him.at(name), at, 1e-4)
            shirt = f.cloth("torso", "arms", "legs", cuts=[((0, 0, .9), (0, 0, -1)), ((0, 0, 1.45), (0, 0, 1)), *(him.across(f"arm_lower_{s}", f"hand_{s}", .5) for s in "LR")], gap=.01)
            self.assertEqual(shirt.leaks(), 0)
            self.near([shirt.box()[0][2], shirt.box()[1][2]], (.9, 1.45), .03)
            ring = np.flatnonzero(np.abs(him.points[:, 2] - 1.05) < .03)            # a flap under the skin, as at the waist of the real one
            on = him.faces[np.isin(him.faces, ring).all(1)][:6]
            tip = len(him.points)
            him.points = np.concatenate([him.points, him.points[on].mean(1) * (.7, .7, 1)])
            him.index, him.weight = (np.concatenate([v, v[on[:, 0]]]) for v in (him.index, him.weight))
            him.faces = np.concatenate([him.faces, np.stack([on[:, 0], on[:, 1], tip + np.arange(len(on))], 1)])
            self.assertEqual(f.cloth("torso", "arms", "legs", cuts=[((0, 0, .9), (0, 0, -1)), ((0, 0, 1.45), (0, 0, 1))], gap=.01).leaks(), 0)
            him.gesture("point", 1, [(0, {}), (.5, dict(right=(.40, -.2, 1.4))), (1, {})])
            self.near(f.rig.world(f.rig.clips["point"], .5)[0][f.rig.index("hand_R")], (.40, -.2, 1.4), .004)
            him.gesture("up", 1, [(0, {}), (.4, dict(right=(.22, -.36, 1.6), right_fingers=(0, 0, 1), right_palm=(1, 0, 0))), (1, {})])
            self.assertIsNone(f.rig.jolt(f.rig.clips["up"]))                        # from down to up, the hand does not flip over
            with self.assertRaises(Exception):
                him.gesture("far", 1, [(0, dict(right=(2, 0, 1)))])
            self.assertTrue(np.isfinite(him.points).all())

        def test_what_goes_through_what(self):
            """An arm that swings into a post is said, with the clip and the depth; not the arm and what carries it, nor two parts that touch at rest."""
            import clash
            f = self.f
            f.bone("base", (0, 0, .1))
            f.bone("arm", (0, 0, 1), parent="base", apart=True)
            f.bone("post", (.6, 0, .1), apart=True)
            f.part(f.box(.2, .2, 1, name="base"), "steel", bone="base", name="base")
            f.part(f.box(.1, .1, .8, at=(0, 0, .95), name="arm"), "steel", bone="arm", name="arm")
            f.part(f.box(.1, .3, 1.2, at=(.6, 0, 0), name="post"), "steel", bone="post", name="post")
            f.clip("far", 1, {"arm": [(0, (0, 0, 0)), (1, (0, -80, 0))]})
            self.assertEqual(clash.found(f), [])
            f.clip("into", 1, {"arm": [(0, (0, 0, 0)), (1, (0, 80, 0))]})
            said = clash.found(f)
            self.assertEqual(len(said), 1)
            self.assertRegex(said[0], r"clip into: arm \(arm\) goes [\d.]+ cm into post \(post\)")

        def test_a_piston_that_comes_apart(self):
            """Its rod leaves its tube when the lid opens too far."""
            import clash
            f = self.f
            c = f.creature((0, 0, .5))
            c.bone("lid", (0, 0, 1.0))
            c.piston("ram", ("body", (.3, 0, .5)), ("lid", (.3, 0, 1.0)))
            f.part(f.cyl(.03, .3, at=(.3, 0, .5), name="tube"), "steel", bone="ram_a", name="tube")
            f.part(f.cyl(.015, .35, at=(.3, 0, .65), name="rod"), "steel", bone="ram_b", name="rod")
            f.clip("little", 1, {"ram_b": {"move": [(0, (0, 0, 0)), (1, (0, 0, .10))]}})
            self.assertEqual(clash.apart(f.rig, clash.solids(f), f.rig.pistons), [])
            f.clip("far", 1, {"ram_b": {"move": [(0, (0, 0, 0)), (1, (0, 0, .25))]}})
            said = clash.apart(f.rig, clash.solids(f), f.rig.pistons)
            self.assertEqual(len(said), 1)
            self.assertRegex(said[0], r"clip far: the rod ram_b leaves its tube ram_a by 10.0 cm")

        def test_compiled(self):
            """The skeleton of a compiled model, packed or not; a damaged one is said so."""
            sys.path.insert(0, str(ROOT / "tests"))
            import compiled
            import dummy
            import numpy as np
            tree = {"a": [1, 2.5, "word", None, True, False], "long": "x" * 700, "b": {"c": [[.5, 1.5], []]}, "again": "x" * 700}
            for packed in (True, False):
                self.assertEqual(compiled.tree(compiled.blocks(dummy.compiled_tree(tree, packed))["DATA"]), tree)
            for raw in (b"", b"abc", bytes(range(256)) * 9, b"ab" * 500 + b"\0" * 40):
                self.assertEqual(compiled.unpacked(dummy.lz4(raw), len(raw)), raw)
            file = Path(self.folder.name) / "arms.vmdl_c"
            said, got = dummy.write_arms(file), compiled.skeleton(file)
            self.assertEqual(got["names"], [n for n, *_ in said])
            self.assertLess(np.abs(got["at"] / 39.37007874 - [a for _, _, a, _ in said]).max(), 1e-6)
            self.assertLess(np.abs(got["rest"] - [r for *_, r in said]).max(), 1e-6)
            file.write_bytes(file.read_bytes().replace(b"\x023VK", b"\x063VK"))
            with self.assertRaisesRegex(compiled.CompiledError, "arms.vmdl_c.*does not know"):
                compiled.skeleton(file)

        def test_held(self):
            """On stand-ins for the body and the arms of s&box: the fingers close on the object and not in it, the hands follow it, every file finds the others."""
            sys.path.insert(0, str(ROOT / "tests"))
            import json
            import dummy
            import held
            import numpy as np
            import pack
            import person
            root = Path(self.folder.name)
            (root / person.BODY).parent.mkdir(parents=True)
            dummy.write(root / person.BODY)
            dummy.write_arms(root / held.ARMS)

            def gun(**more):
                f = K.Kit(1, root, self.folder.name)
                f.bone("slide", (0, 0, .1), apart=True)
                f.bone("clip", (0, 0, .05), tip=(-.01, 0, 0), apart=True)
                f.part(f.box(.036, .026, .095, at=(-.012, 0, .004)), "steel", name="handle")
                f.part(f.box(.18, .024, .03, at=(.05, 0, .1)), "steel", name="slide", bone="slide")
                f.part(f.box(.030, .020, .005, at=(-.012, 0, 0)), "steel", name="foot", bone="clip")
                f.hull(f.box(.18, .026, .12, at=(.05, 0, 0)))
                return f, f.held("pistol", grip=(-.034, 0, .095), trigger=(.03, 0, .08), muzzle=(.14, 0, .115), eject=(.04, -.012, .12), sight=(-.03, 0, .135), **more)
            f, h = gun()
            h.fire(slide="slide", back=.03, trigger=None)
            h.reload("clip")
            h.action("look", 1, [(0, {}), (.5, dict(rot=(0, 0, 40))), (1, {})])
            self.assertEqual(h.problems()[0], [])
            for s in "RL":
                laid = h.hands[s].laid(*h.on[s], h.closed[s])
                far = {n: h.shape(q).min() for n, q in h.hands[s].points(laid, lambda n: "meta" not in n and "thumb" not in n and "_0_" not in n).items()}
                self.assertGreater(min(far.values()), -.004, far)
                thumb = laid[f"finger_thumb_2_{s}"][0]                  # both thumbs lie along its left side, pointing ahead
                self.assertTrue(.01 < thumb[1] < .06 and thumb[0] > h.grip[0], thumb)
            self.assertLess(min(h.shape(h.hands["R"].skin["finger_middle_2_R"] @ r.T + p).min() for p, r in [h.hands["R"].laid(*h.on["R"], h.closed["R"])["finger_middle_2_R"]]), .004)
            v = h.view
            root_, wrist, slide, lower = (v.index(n) for n in ("weapon_root", "hand_R", "slide", "arm_lower_R"))
            still = None
            for t in (0, .034 / .35, .6):                              # the hand stays on the object, the arm keeps its length, and only the slide goes back
                at, turn = v.world(v.clips["fire"], t)
                near = turn[root_].T @ (at[wrist] - at[root_])
                still = near if still is None else still
                self.assertLess(np.abs(near - still).max(), 1e-6)
                self.assertAlmostEqual(np.linalg.norm(at[wrist] - at[lower]), np.linalg.norm(np.array(v.at[wrist]) - v.at[lower]), 5)
                back = (turn[root_].T @ (at[slide] - at[root_]))[0] - (np.array(v.at[slide]) - v.at[root_])[0]
                self.assertAlmostEqual(back, -.03 if 0 < t < .2 else 0, 3)
            m = h.moment(*h.aimed())                                     # aiming: the sight is before the eye, and the barrel straight ahead
            self.assertLess(np.abs((m["at"] + m["turn"] @ h.sight)[1:]).max(), 1e-6)
            self.assertLess(np.abs(m["turn"] - np.eye(3)).max(), 1e-6)

            assets, folder = root / "Assets", "models/props/gun"
            (assets / folder).mkdir(parents=True)
            ob, _ = pack.assemble(f, "gun", 64, False)
            links = f.rig.weights(pack.points(ob), pack.points(ob, "owner"), [p["bone"] for p in f.parts])
            files = pack.in_hands(ob, f, "gun", assets, folder, links)
            self.assertNotIn("LODGroupList", files["gun_v.vmdl"])
            self.assertEqual(files["gun_v.vmdl"].count("{"), files["gun_v.vmdl"].count("}"))
            ground = pack.pushed(pack.blocks("model.vmdl", key="gun", folder=folder, surface="metal", lods=""))           # a mesh has no weight: it would float
            self.assertIn('"PhysicsHullFile"', ground)
            self.assertNotIn("qemError", ground)
            made = {f"{folder}/{n}" for n in files} | {p.relative_to(assets).as_posix() for p in assets.rglob("*.dmx")}
            for n, text in files.items():
                for said in re.findall(rf"{folder}/[\w.]+", text):
                    self.assertIn(said, made | {f"{folder}/gun.vmdl", f"{folder}/gun.vmat"}, n)
            for n in ("gun.prefab", "gun_vm.prefab", "gun_wm.prefab"):
                ids, asked = [], []

                def walk(v):
                    if isinstance(v, dict):
                        ids.extend([v["__guid"]] if "__guid" in v else [])
                        asked.extend(v[k] for k in ("go", "component_id") if k in v)
                    for one in v.values() if isinstance(v, dict) else v if isinstance(v, list) else ():
                        walk(one)
                walk(json.loads(files[n]))
                self.assertEqual(len(ids), len(set(ids)))
                self.assertLessEqual(set(asked), set(ids), n)
            for word in ("b_attack", "b_reload", "b_holster", "b_sprint", "ironsights", "b_look", "b_attack_dry"):
                self.assertIn(f'"{word}"', files["gun_v.ag"])

            f, h = gun()                                                 # the left hand goes with what it pumps
            h.fire(pump=("slide", .05), seconds=.9)
            v, wrist = h.view, h.view.index("hand_L")
            (a, turn), (b, spun) = (v.world(v.clips["fire"], t) for t in (0, .52))
            root_, slide = v.index("weapon_root"), v.index("slide")
            for i in (wrist, slide):
                self.near(spun[root_].T @ (b[i] - b[root_]) - turn[root_].T @ (a[i] - a[root_]), (-.05, 0, 0), 1e-4)

            f = K.Kit(1, root, self.folder.name)                         # a stock that slopes: the hand leans, the fingers stay out of it
            f.part(f.box(.2, .03, .06, at=(.09, 0, .07)), "steel", name="body")
            f.part(f.outline([(0, .10), (-.03, .098), (-.09, .072), (-.35, .06), (-.35, -.04), (-.09, .028), (0, .06)], .032, name="stock"), "wood")
            h = f.held("rifle", grip=(-.05, 0, .09), left=(.15, 0, .07), sight=(.02, 0, .14))
            self.assertGreater((h.on["R"][1] @ (0, 1, 0))[0], .1)
            h.fire()
            self.assertEqual(h.problems(), ([], []))

            f, h = gun(left=False)
            self.assertEqual((list(h.on), h.hold), (["R"], "pistol"))
            with self.assertRaisesRegex(Exception, "no left hand"):
                h.reload("clip")
            f = K.Kit(1, root, self.folder.name)
            f.part(f.cyl(.015, .4, name="stick"), "wood")
            h = f.held("melee", grip=(0, 0, .1))
            h.swing()
            self.assertTrue({"swing", "swing_back"} <= set(h.view.clips) and h.problems()[0] == [])
            self.assertEqual(h.weapon()["action"], "Swing")
            for wrong, word in ((dict(kind="bow"), "no kind bow"), (dict(kind="rifle"), "where the left hand")):
                f = K.Kit(1, root, self.folder.name)
                f.part(f.cyl(.015, .4, name="stick"), "wood")
                with self.assertRaisesRegex(Exception, word):
                    f.held(grip=(0, 0, .1), **wrong)

        def test_drawing(self):
            """A box in front of a smaller one: from the front the small one is all dashed; the sizes are said."""
            import drawing
            said = drawing.svg([self.f.box(.1, 1, 1, at=(1, 0, 0)).me, self.f.box(.1, .5, .5, at=(0, 0, .2)).me], "a & b")
            import xml.etree.ElementTree as ET
            paths = [p for p in ET.fromstring(said).iter() if p.tag.endswith("path")]
            dashed, plain = paths[0].get("d"), paths[1].get("d")
            self.assertEqual((dashed.count("M"), plain.count("M")), (4, 4))
            for words in ("100.0 cm", "110.0 cm", "a &amp; b"):
                self.assertIn(words, said)

        # ---- plants, glass, lamps
        def test_plant_holds_together_in_the_wind(self):
            """Its size is the one asked, and no sprig leaves its branch when the game blows on it, near or far."""
            for kind, height, width in (("tree", 5, 2.5), ("fir", 6, 2.6), ("bush", 1.2, 1.5)):
                f = K.Kit(1, Path(self.folder.name))
                wood = f.plant(height, width, kind, seed=3)
                at, wind = (np.array([getattr(d, a)[:] for d in many]) for many, a in ((wood.me.vertices, "co"), (wood.me.attributes["wind"].data, "vector")))
                out = np.array([v.normal[:] for v in wood.me.vertices])
                for leaves, slack in ((f.leaves, 1), (plant.fewer(f.leaves, 5, 2.0), 2)):                # far away its sprigs are twice as wide
                    every = np.concatenate([at, leaves["points"]])
                    if leaves is f.leaves:
                        self.near(np.ptp(every, axis=0), (width, width, height), .06 * height)
                    first = np.flatnonzero(np.diff(leaves["card"], prepend=-1))
                    feet = leaves["points"][first]
                    hold = np.array([(((at - p) ** 2).sum(1) + (wind[:, 2] - b) ** 2 * 1e3).argmin() for p, b in zip(feet, leaves["colours"][first, 2])])        # on its own branch
                    rest = feet - at[hold]
                    for time in (0, 1.3, 4.1):
                        gust = dict(wind=(1.3, .7, 0), strength=plant.sway(height))
                        w = plant.blown(at * 39.37, out, wind, time, **gust) / 39.37
                        l = plant.blown(leaves["points"] * 39.37, leaves["normals"], leaves["colours"], time, **gust) / 39.37
                        moved = np.linalg.norm(l[first] - w[hold] - rest, axis=1)
                        self.assertLess(np.percentile(moved, 95), .03 * slack, f"{kind} at {time} s")
                        self.assertLess(moved.max(), .07 * slack, f"{kind} at {time} s")
                        self.assertGreater(np.linalg.norm(w - at, axis=1).max(), .003, kind)

        def test_one_plant_and_no_glowing_glass(self):
            f = self.f
            f.plant(1, 1, "bush", count=60)
            for bad in (lambda: f.plant(1, 1, "bush"), lambda: f.part(f.box(1, 1, 1), "glass", glow=1), lambda: K.Kit(1).plant(1, 1, "palm")):
                with self.assertRaises(K.RecipeError):
                    bad()

        def test_files_of_a_plant(self):
            """Three meshes, near to far, and a wind as strong as asked in both materials."""
            f, out = self.f, Path(self.folder.name)
            f.plant(1, 1, "bush", count=60, wind=2)
            ob, _ = pack.assemble(f, "k", .01, False)
            pack.unwrap(ob, 256, f)
            (out / "p/k").mkdir(parents=True)
            pack.write(ob, f, "k", out, "p/k", "wood", ROOT / "templates" / "complex.vmat")
            self.assertTrue(all((out / "p/k" / n).exists() for n in ("k.dmx", "k1.dmx", "k2.dmx")))
            said = (out / "p/k/k.vmdl").read_text()
            self.assertGreater(float(re.findall(r"switch_threshold = ([\d.]+)", said)[1]), 40 * lod.PER_METRE)       # leaves too: whole up close
            self.assertEqual(said, lod.fitted(said, audit.Mesh(out / "p/k/k.obj").size()))                           # `check` finds the same size
            for n in ("k_wood.vmat", "k_leaves.vmat"):
                self.assertIn(f'"{plant.BRANCH * 2:.3f}"', (out / "p/k" / n).read_text())
                self.assertIn("TextureTranslucency", (out / "p/k" / n).read_text())                                   # without it, whole branches are black in the game

        def test_materials_of_a_lamp(self):
            """Glass has a material of its own, what shines can be switched off, and the light comes with the prefab."""
            f, out = self.f, Path(self.folder.name)
            f.part(f.box(1, 1, 1), "light", "ffcc88", name="bulb")
            f.part(f.box(2, 2, 2, at=(5, 0, 0)), "glass", name="pane")
            f.light((0, 0, .5), radius=3)
            ob, _ = pack.assemble(f, "k", .01, False)
            pack.unwrap(ob, 512, f)
            (out / "p/k").mkdir(parents=True)
            pack.write(ob, f, "k", out, "p/k", "glass", ROOT / "templates" / "complex.vmat")
            model, paint, dark = ((out / "p/k" / n).read_text() for n in ("k.vmdl", "k.vmat", "k_off.vmat"))
            self.assertIn('name = "off"', model)
            self.assertIn('to = "p/k/k_glass.vmat"', model)
            self.assertIn("F_SELF_ILLUM", paint)
            self.assertNotIn("F_SELF_ILLUM", dark)
            self.assertIn("usemtl k_glass", (out / "p/k/k.obj").read_text())
            self.assertIn("glass.shader", (out / "p/k/k_glass.vmat").read_text())
            root = json.loads((out / "p/k/k.prefab").read_text())["RootObject"]
            self.assertEqual(root["Children"][0]["Components"][0]["Radius"], 118)

        def test_drop(self):
            """What falls lies on what holds it, and goes no further: a box, a pile, a ball in a bowl, with what each carries."""
            f = self.f
            box, label = f.box(.2, .3, .1, at=(0, 0, 1)).rot(x=20), f.box(.02, .02, .02, at=(0, 0, 3))
            box, = f.drop(box.throw(carries=label))
            self.near((box.box()[0][2], box.size()[2]), (0, .1), .002)
            self.assertLess(label.box()[1][2], 2.3)                     # it came down too
            self.assertGreater(label.box()[0][2], 1.5)
            pile = f.drop([f.box(.1, .1, .1, at=(0, 0, .11 * i)) for i in range(4)])
            self.near([s.box()[0][2] for s in pile], (0, .1, .2, .3), .003)
            bowl = f.lathe([(0, 0), (.2, 0), (.3, .2), (.28, .2), (.18, .02), (0, .02)], 24)
            ball = f.lathe([(.05 * math.sin(math.pi * i / 8), .05 - .05 * math.cos(math.pi * i / 8)) for i in range(9)], 12, at=(.15, 0, .3))
            f.drop(ball, on=bowl)
            low, high = ball.box()
            self.assertLess(max(map(abs, (*low[:2], *high[:2]))), .24)
            self.near(low[2:], (.02,), .004)
            self.assertEqual((len(bpy.data.scenes), len(bpy.data.objects)), (1, 0))

        def test_drop_refuses(self):
            f = self.f
            with self.assertRaisesRegex(K.RecipeError, "fell past everything"):
                f.drop(f.box(.1, .1, .1), floor=None, seconds=1)
            with self.assertRaisesRegex(K.RecipeError, "200 at most"):
                f.drop([f.box(.1, .1, .1)] * 201)

        def test_drop_kept(self):
            """A fall worked out once is read again, until something in it changes; and a ball that rolls on ends by stopping."""
            import tumble
            f = self.f
            f.falls = str(Path(self.folder.name) / "falls")
            first, = f.drop(f.box(.1, .1, .1, at=(0, 0, .5)))
            with mock.patch.object(tumble, "fall", side_effect=AssertionError("worked out again")):
                again, = f.drop(f.box(.1, .1, .1, at=(0, 0, .5)))
                self.near(first.box()[0], again.box()[0], 1e-9)
                self.assertRaises(AssertionError, f.drop, f.box(.1, .1, .1, at=(0, 0, .6)))
            ball = f.lathe([(.16 * math.sin(math.pi * i / 10), .16 - .16 * math.cos(math.pi * i / 10)) for i in range(11)], 20)
            f.drop(ball.throw(speed=(6, 0, 0), mass=130), seconds=2)
            self.assertLess(ball.box()[0][2], .01)

        def test_wire_is_blended(self):
            """A picture mostly made of holes stays see-through far away: the game blends it instead of cutting it."""
            f, out = self.f, Path(self.folder.name)
            self.painted("wire", [[(1, 1, 1, 1), (1, 1, 1, 0)], [(1, 1, 1, 0), (1, 1, 1, 0)]])
            f.part(f.plane(1, 1, at=(0, 0, .5)), "steel", photo="wire.png")
            ob, _ = pack.assemble(f, "k", .01, False)
            pack.unwrap(ob, 128, f)
            (out / "p/k").mkdir(parents=True)
            pack.write(ob, f, "k", out, "p/k", "metal", ROOT / "templates" / "complex.vmat")
            text = (out / "p/k/k_cut.vmat").read_text()
            self.assertIn('"F_TRANSLUCENT"', text)
            self.assertNotIn("F_ALPHA_TEST", text)

        def test_drop_played(self):
            """The fall as a movement of the game: whole at first, and at its end where the still one lies."""
            f = self.f

            def throw():
                return f.box(.1, .1, .1, at=(0, 0, .5)).throw(speed=(1, 0, 0), spin=(0, 90, 0))
            still, = f.drop(throw())
            (moving, bone), = f.drop(throw(), clip="fall")
            self.near(moving.box()[0], (-.05, -.05, .5), 1e-4)
            f.part(moving, "wood", bone=bone)
            clip = f.rig.clips["fall"]
            low, high = still.box()
            self.near(clip.pose(0)[bone][1], (0, 0, 0), 1e-3)
            self.near(clip.pose(1)[bone][1], [(a + b) / 2 - c for a, b, c in zip(low, high, (0, 0, .55))], .002)
            self.assertGreater(low[0], .1)
            self.assertIn("fall_undo", f.rig.clips)
            self.assertIn("b_fall", json.dumps(f.rig.graph, default=str))

        def test_thin_surfaces(self):
            """No thickness, seen from both sides, facing where they are told, each corner with its place in the picture."""
            f = self.f
            for facing, way in (("front", (1, 0, 0)), ("left", (0, 1, 0)), ("top", (0, 0, 1))):
                s = f.plane(2, 1, at=(0, 0, 3), facing=facing)
                self.assertEqual(len(s.me.polygons), 2)
                self.near(s.me.polygons[0].normal, way)
                self.near(s.me.polygons[1].normal, [-v for v in way])
            s = f.plane(2, 1, at=(0, 0, 3), repeat=(4, 2))
            uv = np.array([v.uv for v in s.me.uv_layers["own"].data])
            self.near((*uv.min(0), *uv.max(0)), (0, 0, 4, 2))
            self.assertEqual(len(f.plane(1, 1, step=.25).me.polygons), 32)
            one = f.mesh([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)])
            self.near(one.me.polygons[0].normal, (0, 0, 1))
            self.near(one.flip().me.polygons[0].normal, (0, 0, -1))
            for wrong in (lambda: f.mesh([(0, 0, 0)] * 3, [(0, 1, 3)]), lambda: f.sheet([[(0, 0, 0)]]), lambda: f.plane(1, 1, facing="up"), lambda: f.mesh([(0, 0, 0)] * 3, [(0, 1, 2)], uvs=[(0, 0)])):
                self.assertRaises(K.RecipeError, wrong)

        def painted(self, name, rows):
            """A small picture in ref/. rows: from the bottom, of colours (r, g, b, a)."""
            a = np.repeat(np.repeat(np.array(rows, np.float32), 16, 0), 16, 1)
            im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
            im.alpha_mode = "CHANNEL_PACKED"
            im.pixels = a.ravel().tolist()
            im.filepath_raw, im.file_format = str(Path(self.folder.name) / f"{name}.png"), "PNG"
            im.save()
            bpy.data.images.remove(im)

        def baked(self, key, maps, pixels=128):
            f, folder = self.f, Path(self.folder.name)
            ob, materials = pack.assemble(f, key, .01, True)
            pack.unwrap(ob, pixels, f)
            pack.bake(ob, materials, folder, key, pixels, maps)
            return ob, {w: np.array(bpy.data.images.load(str(folder / f"{key}_{w}.png")).pixels).reshape(pixels, pixels, 4) for w in maps}

        def seen(self, ob, picture):
            """[(the middle of a face, its normal, its colour in the picture)]"""
            uv, n = ob.data.uv_layers["UVMap"].data, picture.shape[0]
            return [(tuple(p.center), tuple(p.normal), picture[tuple(int(sum(uv[i].uv[k] for i in p.loop_indices) / p.loop_total * n) for k in (1, 0))]) for p in ob.data.polygons]

        def test_photo_with_holes(self):
            """A picture of four squares, one of them see-through, on a sheet: the same corner on both sides, and a material of its own in the game."""
            f, out = self.f, Path(self.folder.name)
            self.painted("four", [[(1, 0, 0, 1), (0, 1, 0, 1)], [(0, 0, 1, 1), (1, 1, 1, 0)]])
            f.part(f.plane(1, 1, at=(0, 0, .5), step=.25), "cloth", photo="four.png", wear=0, dirt=0)
            f.part(f.box(.1, .1, .1, at=(1, 0, 0)), "wood")
            ob, got = self.baked("k", ["color", "mask"])
            faces = 0
            for (x, y, z), _, colour in self.seen(ob, got["color"]):
                if x < .5:
                    faces += 1
                    right, up = y > 0, z > .5                           # read from the front, the right of a picture is to +y
                    if not (right and up):
                        self.assertEqual(int(np.argmax(colour[:3])), 1 if right else 2 if up else 0)
            self.assertEqual(faces, 64)
            for (x, y, z), _, solid in self.seen(ob, got["mask"]):
                self.assertEqual(solid[0] > .5, not (x < .5 and y > 0 and z > .5))
            (out / "p/k").mkdir(parents=True)
            pack.write(ob, f, "k", out, "p/k", "default", ROOT / "templates" / "complex.vmat")
            self.assertIn("F_ALPHA_TEST", (out / "p/k/k_cut.vmat").read_text())
            self.assertIn("p/k/k_mask.png", (out / "p/k/k_cut.vmat").read_text())
            self.assertNotIn("F_ALPHA_TEST", (out / "p/k/k.vmat").read_text())
            self.assertIn("usemtl k_cut", (out / "p/k/k.obj").read_text())

        def test_photo_repeated(self):
            """Stripes 20 cm high repeated on a box: at the right height on each side, for a picture as wide as high and for a longer one."""
            f = self.f
            self.painted("square", [[(1, 0, 0, 1)] * 2, [(0, 0, 1, 1)] * 2])
            self.painted("long", [[(1, 0, 0, 1)] * 4, [(0, 0, 1, 1)] * 4])
            for name, tile in (("square", .4), ("long", .8)):
                f.parts.clear()
                f.part(f.box(.8, .8, .8).grid(.2), "cloth", photo=f"{name}.png", tile=tile, wear=0, dirt=0)
                ob, got = self.baked(name, ["color"], 256)
                sides = 0
                for (x, y, z), way, colour in self.seen(ob, got["color"]):
                    if abs(way[2]) < .1:
                        sides += 1
                        self.assertEqual(colour[0] > colour[2], z % .4 < .2, (name, x, y, z))
                self.assertGreater(sides, 60)

        def test_our_surfaces(self):
            """Those that come with Forge: as even as said, the colour asked as their mean, and the grain of wood along each board, whichever way it lies."""
            f = self.f
            for name in K.photo_module.SURFACES:
                a = K.photo_module.values(K.bpy.data.images.load(str(ROOT / "surfaces" / f"{name}.jpg")))[..., :3]
                self.assertAlmostEqual(float((a ** 2.2).mean()), K.photo_module.EVEN, delta=.03, msg=name)
            f.part([f.box(.1, 1, .03), f.box(1, .1, .03, at=(0, 2, 0))], "wood", "806040", photo="wood", wear=0, dirt=0)
            ob, got = self.baked("boards", ["color"], 256)
            mean = np.mean([c for *_, c in self.seen(ob, got["color"])], 0)[:3]
            self.assertTrue(mean[0] > mean[1] > mean[2], mean)
            uv, v = ob.data.uv_layers[K.photo_module.OWN].data, ob.data.vertices
            for face in ob.data.polygons:
                if abs(face.normal.z) > .9:
                    a, b = face.loop_indices[0], face.loop_indices[2]
                    gap = v[ob.data.loops[a].vertex_index].co - v[ob.data.loops[b].vertex_index].co
                    way = uv[a].uv - uv[b].uv
                    self.assertAlmostEqual(abs(way.y) * K.photo_module.SURFACES["wood"], abs(gap.y if face.center.y < 1 else gap.x), delta=.01)
            f.parts.clear()
            f.part(f.cyl(.1, 1, axis="x", segs=16), "wood", "e0c8a0", photo="wood", wear=0, dirt=0)           # a log: rolled in the picture, its rings on the two ends; paler than the photo, without turning green
            ob, got = self.baked("log", ["color"], 256)
            mean = np.mean([c for *_, c in self.seen(ob, got["color"])], 0)[:3]
            self.assertTrue(mean[0] > mean[1] > mean[2], mean)
            uv, heart = ob.data.uv_layers[K.photo_module.OWN].data, ob.data.attributes["heart"].data
            for face in ob.data.polygons:
                end = abs(face.normal.x) > .9
                self.assertEqual({round(heart[i].vector[2]) for i in face.loop_indices}, {int(end)})
                if not end:
                    self.assertLess(np.ptp([uv[i].uv.x for i in face.loop_indices]), .2)                   # no jump where the picture joins
            f.parts.clear()
            f.part(f.box(.2, .2, .2), "leather")
            self.assertEqual(f.parts[0]["photo"]["image"].name[:7], "leather")

        def test_photo_refuses(self):
            f = self.f
            self.painted("one", [[(1, 0, 0, 1)]])
            for how, said in ((dict(photo="none.png"), "no such picture"), (dict(photo="one.png"), "needs tile="), (dict(photo="one.png", tile=0), "above 0")):
                with self.assertRaisesRegex(K.RecipeError, said):
                    f.part(f.box(1, 1, 1), "wood", **how)
            with self.assertRaisesRegex(K.RecipeError, "does not go with"):
                f.part(f.box(1, 1, 1), "glass", photo="one.png", tile=1)

        def test_scan_with_holes_and_light(self):
            """A finished sheet whose picture has a hole, and which shines in green on one half: both are kept."""
            f, folder = self.f, Path(self.folder.name)
            self.painted("four", [[(1, 0, 0, 1), (1, 0, 0, 1)], [(1, 0, 0, 1), (1, 0, 0, 0)]])
            self.painted("lamp", [[(0, 1, 0, 1), (0, 0, 0, 1)], [(0, 1, 0, 1), (0, 0, 0, 1)]])
            m = bpy.data.materials.new("leaf")
            m.use_nodes = True
            N, L, b = m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
            for name, links in (("four", (("Color", "Base Color"), ("Alpha", "Alpha"))), ("lamp", (("Color", "Emission Color"),))):
                t = N.new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(str(folder / f"{name}.png"))
                for a, to in links:
                    L.new(t.outputs[a], b.inputs[to])
            b.inputs["Emission Strength"].default_value = 1
            me = bpy.data.meshes.new("leaf")
            n = 8
            me.from_pydata([(0, i / n, j / n) for j in range(n + 1) for i in range(n + 1)], [], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)])
            uv = me.uv_layers.new(name="UVMap")
            for k in me.loops:
                uv.data[k.index].uv = me.vertices[k.vertex_index].co[1:]
            me.materials.append(m)
            K.link(me, "leaf")
            bpy.ops.export_scene.gltf(filepath=str(folder / "leaf.glb"))
            for o in list(bpy.data.objects):
                bpy.data.objects.remove(o)
            f.part(f.scan("leaf.glb", 1, tris=500), "scan")
            self.assertTrue(f.parts[0]["holes"] and f.parts[0]["glow"] > 0)
            ob, got = self.baked("leaf", ["color", "mask", "glow", "normal"])
            ways = {round(p.normal.x) for p in ob.data.polygons}
            self.assertEqual(ways, {-1, 1})                             # seen from its two sides
            y0, z0 = (min(v.co[i] for v in ob.data.vertices) + .5 for i in (1, 2))
            for (x, y, z), _, solid in self.seen(ob, got["mask"]):
                if min(abs(y - y0), abs(z - z0)) > .07:
                    self.assertEqual(solid[0] > .5, not (y > y0 and z > z0), (y, z))
            for (x, y, z), _, light in self.seen(ob, got["glow"]):
                if abs(y - y0) > .07 and not (y > y0 and z > z0):
                    self.assertEqual(light[0] > .3, y < y0, (y, z))
            for (x, y, z), _, relief in self.seen(ob, got["normal"]):
                if not (y > y0 - .07 and z > z0 - .07):
                    self.assertGreater(relief[2], .8)                   # and its back is not lit from inside

        def test_picture_and_movement_to_show(self):
            """`render`: a red box that goes from left to right in front of nothing."""
            import shot
            corners = [(x, y, z) for x in (-.1, .1) for y in (-.1, .1) for z in (0, .2)]
            faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
            file, out = Path(self.folder.name) / "a.npz", Path(self.folder.name) / "a.png"
            turn = [(0, 0, 0, 1)] * 2
            np.savez(file, **{"0_v": np.array(corners), "0_faces": np.array(faces), "0_wears": np.zeros(12, int), "0_who": np.zeros((8, 1), int), "0_much": np.ones((8, 1)), "times": np.array([0, 1.0]),
                              "move/position/root": np.array([(0, -.5, 0), (0, .5, 0)]), "move/orientation/root": np.array(turn, float)})
            paint = shot.grey() | dict(maps={"color": [.8, .02, .02]})
            job = dict(models=[dict(name="a", pieces=[dict(paints=[paint], bones=[("root", -1, (0, 0, 0), (0, 0, 0, 1))])], arrays=str(file), moves=True, lamps=[])], wide=64, high=32, place="clear", turn=0, rise=0,
                       zoom=1, pose=[0, 0, 0], film=None, frames=10, fps=10, cpu=True, loops=False, samples=4, noise=.1, bounces=2, out=str(out), folder="")
            shot.shoot(job)
            im = bpy.data.images.load(str(out))
            seen = np.array(im.pixels[:]).reshape(32, 64, 4)
            self.assertGreater(seen[:, :20, 3].max(), .99)              # there at the start, and the whole way fits
            self.assertEqual(seen[:, 32:, 3].max(), 0)
            r, g = (seen[..., i][seen[..., 3] > .99].mean() for i in (0, 1))
            self.assertGreater(r, 2 * g)
            bpy.context.scene.frame_set(10)
            self.assertAlmostEqual(shot.cloud([o for o in bpy.data.objects if o.name == "a_pivot"])[0][:, 1].max(), 1.2, 3)      # they are lined up from 0
            self.assertAlmostEqual(shot.cloud([o for o in bpy.data.objects if o.name == "a_pivot"])[0][:, 1].min(), 1.0, 3)

    return unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(Shapes)).wasSuccessful()


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
    except ImportError:
        import subprocess

        import common
        sys.exit(subprocess.run([*common.load(ROOT / "__main__.py").blender(), __file__]).returncode)
    sys.exit(not run())
