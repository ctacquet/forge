"""Scenes, without Blender nor s&box."""
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

import graph  # noqa: E402
import scene  # noqa: E402
from rig import INCH, turned  # noqa: E402


def matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def place(text):
    return np.array([float(v) for v in text.split(",")]) / INCH


class Scenes(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.assets = Path(self.folder.name)
        self.project = types.SimpleNamespace(folder="models/props", prefix="", assets=self.assets, work=self.assets / ".forge", root=None)
        self.s = scene.Scene(self.project, "try")

    def tearDown(self):
        self.folder.cleanup()

    def test_turns(self):
        for yaw, pitch, roll in ((90, 0, 0), (0, 30, 0), (0, 0, 40), (35, -20, 10)):
            np.testing.assert_allclose(matrix(scene.spin(yaw, pitch, roll)), turned((roll, pitch, yaw)), atol=1e-9)

    def test_playing_as_a_creature(self):
        with self.assertRaisesRegex(scene.SceneError, "make robot first"):
            self.s.player(0, 0, body="robot")
        folder = self.assets / "models/props/robot"
        folder.mkdir(parents=True)
        source = json.loads((ROOT / "templates" / "player.json").read_text(encoding="utf-8"))
        root = graph.player(source, "robot", "models/props/robot/robot.vmdl", "models/props/robot/robot.ag", (.5, 2.0), (1.25, 3.4))
        (folder / "robot_player.prefab").write_text(graph.packed(root), encoding="utf-8")
        said = json.dumps(self.s.player(1, 2, body="robot"))
        self.assertIn("robot.vmdl", said)
        self.assertNotIn(root["__guid"], said)           # a second one in the scene is another object

    def test_in_the_hands(self):
        """A player is given what it holds by its prefab; what is not made yet is said."""
        root = self.s.player(0, 0, third=False, holds=("lamp", "axe"))
        given = next(c for c in root["Components"] if c["__type"] == "Sandbox.BaseInventoryComponent")
        self.assertEqual([i["prefab"].rsplit("/", 1)[1] for i in given["StartingItems"]], ["lamp.prefab", "axe.prefab"])
        self.assertTrue(given["UsesLoadout"])
        self.assertLessEqual({"lamp", "axe"}, set(self.s.missing) | ({"lamp", "axe"} if not self.s.project.assets else set()))

    def test_flat_places_are_level(self):
        land = scene.Ground(60, 1.5, 5, [(5, 5, 3)], 1)
        x, y = 5 + 2.9 * np.cos(np.arange(8)), 5 + 2.9 * np.sin(np.arange(8))
        self.assertLess(np.ptp(land.height(x, y)), 1e-9)
        self.assertGreater(np.ptp(scene.Ground(60, 1.5, 5, [], 1).height(x, y)), .05)

    def test_things_stand_on_the_ground(self):
        self.s.ground(size=20)
        made = self.s.put("thing", 3, -4)
        np.testing.assert_allclose(place(made["Position"]), (3, -4, self.s.height(3, -4)), atol=1e-4)
        self.assertEqual(self.s.missing, ["thing"])

    def test_the_camera_looks_at_its_place(self):
        self.s.camera(-4, 2, up=2, look=(1, 1, .5))
        seen = self.s.objects[-1]
        way = matrix([float(v) for v in seen["Rotation"].split(",")]) @ (1, 0, 0)
        to = np.array([1, 1, .5]) - (-4, 2, 2)
        np.testing.assert_allclose(way, to / np.linalg.norm(to), atol=1e-4)

    def test_a_building_from_its_plan(self):
        """Each piece is where the plan says, the outside of the walls away from the floor, on one level."""
        kit = types.SimpleNamespace(GRID=2.0, VARIANTS=dict.fromkeys(("door", "post", "floor", "roof", "rim", "cap")))
        self.project.recipe = lambda name: (None, kit)
        self.s.ground(size=40, flat=[(3, 1, 6)])
        house = self.s.build("hut", ["+-+-+", "D. ,|", "+-+ +"], x=3, y=1, turn=90)
        np.testing.assert_allclose(place(house["Position"]), (3, 1, self.s.height(3, 1)), atol=1e-4)
        made = {}
        for c in house["Children"]:
            made.setdefault(c["Name"], []).append((tuple(place(c["Position"]).round(3).tolist()), tuple((matrix([float(v) for v in c["Rotation"].split(",")]) @ (1, 0, 0)).round(3).tolist())))
        self.assertEqual({k: len(v) for k, v in made.items()}, dict(hut_post=6, hut=4, hut_door=1, hut_floor=2, hut_roof=1, hut_rim=4, hut_cap=4))
        self.assertEqual(made["hut_door"], [((0, 2, 0), (0, 1, 0))])                 # on the left, it opens to the left
        self.assertEqual(sorted(made["hut"]), [((-1, 1, 0), (-1, 0, 0)), ((0, -2, 0), (0, -1, 0)), ((1, -1, 0), (1, 0, 0)), ((1, 1, 0), (1, 0, 0))])
        self.assertIn(((0, 0, 0), (0, -1, 0)), made["hut_rim"])                      # between the roof and the open floor
        for bad in (["+-+", "|.|"], ["+-+", "|x|", "+-+"], ["+W+", "|.|", "+-+"]):
            with self.assertRaises(scene.SceneError):
                self.s.build("hut", bad)
        kit.VARIANTS["wall_b"] = None                                                 # a second wall takes turns with the first
        names = [c["Name"] for c in self.s.build("hut", ["+-+", "|.|", "+-+"], x=3, y=1)["Children"]]
        self.assertEqual((names.count("hut"), names.count("hut_wall_b")), (2, 2))
        with self.assertRaises(scene.SceneError):
            self.s.build("hut", ["+-+", "|.|", "+-+"], x=17, y=0)                    # on a slope

    def test_a_roof_with_two_slopes(self):
        """Two rows of squares under one ridge: each slope goes down outwards, each half gable is highest at the ridge."""
        kit = types.SimpleNamespace(GRID=2.0, VARIANTS=dict.fromkeys(("door", "corner", "post", "floor", "slope", "slope_b", "gable_l", "gable_r", "verge_l", "verge_r")))
        self.project.recipe = lambda name: (None, kit)
        self.s.ground(size=40, flat=[(0, 0, 6)])
        made = {}
        for c in self.s.build("hut", ["+-+D+", "|. .|", "+   +", "|. .|", "+-+-+"])["Children"]:
            turn = matrix([float(v) for v in c["Rotation"].split(",")])
            made.setdefault(c["Name"], []).append((place(c["Position"]), turn @ (1, 0, 0), turn @ (0, 1, 0)))
        self.assertEqual({k: len(v) for k, v in made.items()}, dict(hut_corner=4, hut_post=4, hut=7, hut_door=1, hut_floor=4, hut_slope=2, hut_slope_b=2, hut_gable_l=2, hut_gable_r=2, hut_verge_l=2, hut_verge_r=2))
        for at, ahead, _ in made["hut_slope"] + made["hut_slope_b"]:
            self.assertGreater(at[0] * ahead[0], .9)
        for name, high in (("hut_gable_l", 1), ("hut_gable_r", -1)):
            for at, ahead, left in made[name]:
                self.assertGreater(at[1] * ahead[1], 1.9)                            # its outside
                self.assertAlmostEqual((at + high * left)[0], 0, places=3)            # its high end, under the ridge
        for at, ahead, left in made["hut_corner"]:
            self.assertTrue(((ahead + left) * at > 0)[:2].all())                       # its logs stick out of the house
        with self.assertRaises(scene.SceneError):
            self.s.build("hut", ["+-+", "|.|", "+-+"])

    def test_a_scene_changed_by_hand_is_kept(self):
        def again():
            s = scene.Scene(self.project, "try")
            s.ground(size=20)
            s.camera(-3, 0)
            return s, s.write(self.assets)
        path = again()[1]
        self.assertIsNone(again()[0].kept)                   # as Forge wrote it: nothing to keep
        path.write_text("placed by hand", encoding="utf-8")
        s, _ = again()
        self.assertEqual(s.kept.read_text(encoding="utf-8"), "placed by hand")
        self.assertNotEqual(path.read_text(encoding="utf-8"), "placed by hand")

    def test_flat_places_side_by_side_are_level(self):
        self.s.ground(size=60, flat=[(-5, 0, 4), (5, 0, 4)])
        for x in (-5, 5):
            z = [float(self.s.height(x + 3.9 * np.cos(a), 3.9 * np.sin(a))) for a in np.linspace(0, 6.2, 24)]
            self.assertLess(max(z) - min(z), .001)

    def test_what_is_written(self):
        s = self.s
        s.ground(size=20)
        s.sky("overcast")
        s.grass(per_m2=2)
        s.rain()
        s.player(0, 0)
        s.camera(-3, 0)
        path = s.write(self.assets)
        text = path.read_text()
        said = json.loads(text)
        ids = re.findall(r'"__guid": "([^"]+)"', text)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn("Rain", [o["Name"] for o in said["GameObjects"]])        # it goes with the player
        self.assertIn("Rain", [c["Name"] for o in said["GameObjects"] if o["Name"] == "Player" for c in o["Children"]])
        out = self.assets / s.base
        for file in [*out.glob("*.vm*"), *out.glob("*.clutter")]:
            self.assertNotIn("$", file.read_text())
            for name in re.findall(rf'"({s.base}/[^"]+)"', file.read_text()):
                self.assertTrue((self.assets / name).exists(), name)

    def test_nothing_grows_where_it_is_cleared(self):
        s = self.s
        s.ground(size=20, flat=[(2, 1, 3)])
        s.put("chest", 2, 1, turn=30, clear=(.7, 1.0))
        s.grass(per_m2=2)
        s.camera(-3, 0)
        s.write(self.assets)
        lines = (self.assets / s.base / "ground_col.obj").read_text().split("\n")
        points = np.array([[float(v) for v in t.split()[1:]] for t in lines if t.startswith("v ")])[:, [2, 0, 1]]
        faces = np.array([[int(v) for v in t.split()[1:]] for t in lines if t.startswith("f ")]) - 1
        first = len(points) - 2 * (2 * round((.7 + 2 * scene.LEAN) / .04) + 1)
        a, b, c = (points[faces[faces.min(1) >= first][:, k]] for k in range(3))
        up = np.cross(b - a, c - a)
        slope = np.degrees(np.arccos(up[:, 2] / np.linalg.norm(up, axis=1)))
        most = json.loads((self.assets / s.base / "grass.clutter").read_text())["Scatterer"]["Mappings"][0]["MaxAngle"]
        self.assertEqual(len(slope), len(points) - first - 2)
        self.assertGreater(slope.min(), most)
        self.assertGreater(points[first:, 2].min(), s.height(2, 1))
        self.assertLess(points[first:, 2].max(), s.height(2, 1) + .03)

    def test_feet_wear_the_ground_round_what_is_put(self):
        s = self.s
        s.ground(size=20)
        s.put("chest", 2, 1, worn=1.5)
        near, middle, far = s.trod(np.array([2., 3.5, 5.]), np.ones(3), np.zeros(3))
        self.assertEqual((near, far), (1, 0))
        self.assertTrue(0 < middle < 1)

    def test_a_garment_brings_its_gestures(self):
        folder = self.assets / "models/props/coat"
        folder.mkdir(parents=True)
        for kind in ("clothing", "ag"):
            (folder / f"coat.{kind}").write_text("{}")
        for wears, graph in ((("coat",), {"Graph": "models/props/coat/coat.ag"}), (("shirt/tshirt/tshirt",), None)):
            body = next(c for o in self.s.player(0, 0, wears=wears)["Children"] for c in o["Components"] if c["__type"] == "Sandbox.SkinnedModelRenderer")
            self.assertEqual(body.get("Animation"), graph)

    def test_laid_on_something(self):
        """It comes down until it touches, turned and tilted as it is, and is refused where nothing is under it."""
        def cube(name, size):
            folder = self.assets / "models/props" / name
            folder.mkdir(parents=True)
            v = [(x, y, z) for x in (-size / 2, size / 2) for y in (-size / 2, size / 2) for z in (0, size)]
            faces = [(1, 3, 4, 2), (5, 6, 8, 7), (1, 2, 6, 5), (3, 7, 8, 4), (1, 5, 7, 3), (2, 4, 8, 6)]
            (folder / f"{name}.obj").write_text("".join(f"v {y} {z} {x}\n" for x, y, z in v) + "".join("f " + " ".join(map(str, f)) + "\n" for f in faces))
        cube("table", .8)
        cube("die", .1)
        height = lambda o: float(o["Position"].split(",")[2]) / scene.INCH
        self.s.put("table", 2, 1, turn=20, up=.1)
        self.assertAlmostEqual(height(self.s.put("die", 2.1, 1.1, turn=33, on="table")), .9, 3)
        self.assertAlmostEqual(height(self.s.put("die", 2.1, 1.1, on="table", up=-.02)), .88, 3)
        self.assertAlmostEqual(height(self.s.put("die", 2, 1, tilt=90, on="table")), .95, 3)          # on its side: half of it below its foot
        with self.assertRaisesRegex(scene.SceneError, "not above"):
            self.s.put("die", 4, 1, on="table")
        with self.assertRaisesRegex(scene.SceneError, "not put yet"):
            self.s.put("die", 2, 1, on="shelf")

    def test_two_of_the_same_prefab_share_nothing(self):
        folder = self.assets / "models/props/box"
        folder.mkdir(parents=True)
        root = {"__guid": "00000000-0000-0000-0000-000000000001", "Name": "box", "Components": []}
        (folder / "box.prefab").write_text(json.dumps({"RootObject": root}))
        a, b = self.s.put("box", 0, 0), self.s.put("box", 1, 0)
        self.assertNotEqual(a["__guid"], b["__guid"])

    def test_same_recipe_same_file(self):
        def text():
            s = scene.Scene(self.project, "try")
            s.camera(1, 1)
            return s.text()
        self.assertEqual(text(), text())

    def test_no_camera(self):
        with self.assertRaises(scene.SceneError):
            self.s.text()


if __name__ == "__main__":
    unittest.main()
