"""What `render` reads from the files of a model: .vmdl, .vmat, .obj, .dmx and movements, and what it refuses (no Blender needed)."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

import asset  # noqa: E402
import dmx  # noqa: E402
import render  # noqa: E402
from common import Project  # noqa: E402

VMDL = """<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:modeldoc29:version{3cec427c} -->
{ rootNode = { _class = "RootNode" children = [
  { _class = "MaterialGroupList" children = [
    { _class = "DefaultMaterialGroup" remaps = [ { from = "Box.vmat" to = "models/box/box.vmat" }, ] },
    { _class = "MaterialGroup" name = "red" remaps = [ { from = "models/box/box.vmat" to = "models/box/red.vmat" }, ] }, ] },
  { _class = "RenderMeshList" children = [
    { _class = "RenderMeshFile" name = "near" filename = "models/box/%s" import_scale = %s },
    { _class = "RenderMeshFile" name = "far" filename = "models/box/gone.obj" import_scale = 39.37 }, ] },
  { _class = "LODGroupList" children = [
    { _class = "LODGroup" switch_threshold = 40.0 meshes = [ "far" ] },
    { _class = "LODGroup" switch_threshold = 0.0 meshes = [ "near" ] }, ] },
  { _class = "AnimationList" children = [ { _class = "AnimFile" name = "open" looping = false source_filename = "models/box/open.dmx" }, ] },
] } }
"""
VMAT = '''// a box
"Layer0"
{
	"shader"		"shaders/complex.shader"
	"F_SELF_ILLUM" "1"
	"TextureColor"		"models/box/%s"
	"TextureNormal"		"[0.5 0.5 1.0 0.0]"
	"TextureRoughness"		"materials/default/default_rough.tga"
	"TextureSelfIllumMask"	"models/box/lost.png"
	"g_flSelfIllumBrightness"	"2.5"
	"g_vColorTint"		"[0.5 1.0 1.0 0.0]"
}
'''
BONES = [("root", -1, (0, 0, 0), (0, 0, 0, 1)), ("lid", 0, (0, 0, 39.37), (0, 0, 0, 1))]


class Render(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.box = self.root / "Assets" / "models" / "box"
        self.box.mkdir(parents=True)
        (self.root / "a.sbproj").write_text("{}")
        for name in ("box", "red"):
            (self.box / f"{name}.vmat").write_text(VMAT % f"{name}.png")
            (self.box / f"{name}.png").write_bytes(b"")
        (self.box / "box.obj").write_text("v 1 2 3\nv 2 2 3\nv 2 3 3\nv 1 3 3\nvt 0 0\nvt 1 0\nvt 1 1\nvn 0 0 1\nusemtl box\nf 1/1/1 2/2/1 3/3/1 -1/1/1\n")
        self.model("box.obj", 39.37)

    def model(self, mesh, scale):
        (self.box / "box.vmdl").write_text(VMDL % (mesh, scale))

    def bent(self):
        corners = np.array([[0, 1, 2]])
        who = np.array([[0, 1, 0, 0]] * 3), np.array([[.25, .75, 0, 0]] * 3, float)
        dmx.mesh(self.box / "box.dmx", "box", BONES, np.array([(0, 0, 0), (39.37, 0, 0), (0, 39.37, 0)], float), np.array([(0, 0, 1)] * 3, float), np.array([(0, 0), (1, 0), (0, 1)], float), corners, who, "box")
        self.model("box.dmx", 1.0)

    def move(self, last=(0, 0, 1, 0), many=3):
        places = np.array([[b[2] for b in BONES]] * many, float)
        turns = np.array([[(0, 0, 0, 1), (0, 0, 0, 1)]] * many, float)
        turns[-1, 1] = last
        dmx.animation(self.box / "open.dmx", "open", BONES, places, turns, 10)

    def read(self, skin=None):
        return asset.model(self.box / "box.vmdl", self.root / "Assets", skin)

    def test_nearest_version_in_metres(self):
        m = self.read()
        self.assertEqual(len(m["pieces"]), 1)
        p = m["pieces"][0]
        np.testing.assert_allclose(p["v"][0], (3, 1, 2))            # the game turns (a, b, c) into (c, a, b)
        np.testing.assert_array_equal(p["faces"], [(0, 1, 2), (0, 2, 3)])
        np.testing.assert_allclose(p["normals"][0, 0], (1, 0, 0))
        np.testing.assert_allclose(p["uv"][0], [(0, 0), (1, 0), (1, 1)])

    def test_material(self):
        m = self.read()
        paint = m["pieces"][0]["paints"][0]
        self.assertTrue(paint["maps"]["color"].endswith("box.png"))
        self.assertEqual((paint["maps"]["normal"], paint["maps"]["rough"], paint["maps"]["glow"]), ([.5, .5, 1, 0], None, None))
        self.assertEqual((paint["tint"], paint["shines"], paint["glass"], paint["cut"]), ([.5, 1, 1], 2.5, False, False))
        self.assertEqual(m["lost"], ["models/box/lost.png"])        # not those of the engine

    def test_skin(self):
        self.assertTrue(self.read("red")["pieces"][0]["paints"][0]["maps"]["color"].endswith("red.png"))
        with self.assertRaisesRegex(asset.AssetError, "no skin blue: red"):
            self.read("blue")

    def test_bones(self):
        self.bent()
        p = self.read()["pieces"][0]
        np.testing.assert_allclose(p["v"][1], (1, 0, 0), atol=1e-5)
        self.assertEqual([(b[0], b[1]) for b in p["bones"]], [("root", -1), ("lid", 0)])
        self.assertAlmostEqual(p["bones"][1][2][2], 1, 5)
        self.assertEqual(p["who"][0, :2].tolist(), [0, 1])
        self.assertAlmostEqual(p["much"][0, 1], .75)

    def test_movement_that_stops(self):
        self.bent()
        self.move()
        times, bones, loops, last = render.movement(self.read(), "box", ["open", "open"], 30, None)
        self.assertFalse(loops)
        self.assertAlmostEqual(last, .4 + 1 / 30 + render.HOLD, 3)
        self.assertEqual(len(times), len(bones["lid"]["orientation"]))
        self.assertTrue((np.diff(times) > 0).all())
        with self.assertRaisesRegex(asset.AssetError, "no movement shut: open, or turn"):
            render.movement(self.read(), "box", ["shut"], 30, None)

    def test_movement_that_loops(self):
        self.bent()
        self.move((0, 0, 0, 1))
        self.model("box.dmx", 1.0)
        text = (self.box / "box.vmdl").read_text().replace("looping = false", "looping = true")
        (self.box / "box.vmdl").write_text(text)
        times, bones, loops, last = render.movement(self.read(), "box", ["open"], 24, 1)
        self.assertTrue(loops)
        self.assertAlmostEqual(last * 24, round(last * 24))         # ends on a frame
        self.assertLess(times[0], 0)                                # and goes on, for the blur
        self.assertGreater(times[-1], last)
        self.assertEqual(len(times), len(bones["lid"]["position"]))

    def test_body_group_that_begins_with_nothing(self):
        text = (self.box / "box.vmdl").read_text()
        group = """{ _class = "BodyGroupList" children = [ { _class = "BodyGroup" name = "look" children = [
            { _class = "BodyGroupChoice" name = "off" meshes = [  ] }, { _class = "BodyGroupChoice" name = "a" meshes = [ "near", "far" ] }, { _class = "BodyGroupChoice" name = "b" meshes = [ "other" ] }, ] }, ] },
  { _class = "AnimationList" """
        (self.box / "box.vmdl").write_text(text.replace('{ _class = "AnimationList"', group))
        self.assertEqual(len(self.read()["pieces"]), 1)

    def test_files_refused(self):
        (self.box / "box.dmx").write_bytes(b"<!-- dmx encoding keyvalues2 1 format model 1 -->\n\0rest")
        self.model("box.dmx", 1.0)
        with self.assertRaisesRegex(asset.AssetError, "could not be read"):
            self.read()
        self.model("box.fbx", 1.0)
        (self.box / "box.fbx").write_bytes(b"")
        with self.assertRaisesRegex(asset.AssetError, "drawn from a .fbx"):
            self.read()
        (self.box / "box.vmdl").write_text("{ rootNode = [")
        with self.assertRaises(asset.AssetError):
            self.read()

    def test_name_or_path(self):
        project = Project(self.root)
        self.assertEqual(render.found(project, "box"), project.assets / "models" / "box" / "box.vmdl")
        self.assertEqual(render.found(project, str(self.box / "box.obj")), (self.box / "box.obj").resolve())
        with self.assertRaisesRegex(asset.AssetError, "`make jerrycan:rusty` first"):
            render.found(project, "jerrycan:rusty")

    def test_a_passage_of_a_film(self):
        for text, want in (("60:90", (60, 90)), ("60:", (60, 180)), (":5", (1, 5)), ("180:180", (180, 180))):
            self.assertEqual(render.passage(text, 180), want)

    def test_options_refused(self):
        for how, said in ((dict(size="big"), "--size"), (dict(size="9000x100"), "--size"), (dict(view="behind"), "--view"), (dict(view="0,95"), "--view"), (dict(pose="90"), "--pose"),
                          (dict(fps=0), "--fps"), (dict(film="turn", seconds=60), "frames"), (dict(only="1:5"), "--film"), (dict(film="turn", only="5"), "--frames"), (dict(film="turn", only="9:3"), "--frames"),
                          (dict(film="turn", only="170:181"), "has 180"), (dict(film="turn", only="a:"), "--frames")):
            with self.assertRaisesRegex(asset.AssetError, said):
                render.make(Project(self.root), ["box"], ["nothing"], **how)


if __name__ == "__main__":
    unittest.main()
